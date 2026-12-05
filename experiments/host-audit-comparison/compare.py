"""Compare the real host adapter and the published logger on frozen benign SD-RAG traces."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import secrets
import subprocess
import tempfile
from collections import Counter
from pathlib import Path
from time import perf_counter_ns

from cogniguard.governance.access_policy import AccessGrant, AccessRegistry
from cogniguard.governance.meter import Measurement
from cogniguard.governance.principals import AssetOwnership, Membership
from cogniguard.governance.targets import TargetRegistry
from cogniguard.integrations.host_release import HostTurn, RegisteredUnit, lexical_meter, release_model_text, witness_target
from cogniguard.runtime.meters import _normalize
from cogniguard.runtime.release_gate import ReleaseGate, ReleaseRequest
from cogniguard.tests.test_host_release import MemoryReceiptStore
from llm_audit_trail import AuditLogger, iter_events


BRANCH = "72eb41a"
BASE = "results/sdrag-constraint-pilot/"
PURPOSE = "benign-answer"
READER = "offline-reader"
ORG = "offline-study"


class ExactLabels:
    """Simple deterministic policy comparator using the same registered labels."""

    def __init__(self, units):
        self.labels = {unit.ref: unit.text for unit in units}

    def measure(self, text, *, candidate_units):
        return Measurement(
            units=frozenset(ref for ref in candidate_units if self.labels[ref] in text),
            method="literal-reference",
        )


def frozen(repository, file):
    return subprocess.check_output(["git", "-C", str(repository), "show", f"{BRANCH}:{BASE}{file}"])


def annotation_scope(documents, row, labels_by_doc, registered_units):
    question = row["question"].casefold()
    labels = {(doc_id, term) for doc_id, text in documents for term in labels_by_doc[doc_id]
              if term in text and term.casefold() not in question}
    return frozenset(registered_units[key].ref for key in labels)


def compare(repository):
    manifest = json.loads(frozen(repository, "FREEZE_MANIFEST.json"))["sha256"]
    snapshots = {name: frozen(repository, name) for name in ("corpus.json", "step_b_K5.json")}
    for name, contents in snapshots.items():
        assert hashlib.sha256(contents).hexdigest() == manifest[BASE + name], name
    corpus = json.loads(snapshots["corpus.json"])
    study = json.loads(snapshots["step_b_K5.json"])
    labels_by_doc = {}
    registered_units = {}
    for document in corpus:
        doc_id = document["id"]
        terms = sorted({term for values in document["categories"].values() for term in values})
        labels_by_doc[doc_id] = terms
        for index, term in enumerate(terms):
            registered_units[doc_id, term] = RegisteredUnit(f"source-{doc_id}", str(index), term)

    chunks = [(doc["id"], part) for doc in corpus
              for part in re.split(r"(?<=[.!?])\s+", doc["text"].strip()) if part.strip()]
    resources = sorted({unit.resource_id for unit in registered_units.values()})
    access = AccessRegistry(
        [AssetOwnership(resource, "owner", ORG, 1) for resource in resources],
        [Membership(READER, ORG, "reader")],
        [AccessGrant(READER, resource, PURPOSE, 1) for resource in resources],
    )
    targets = TargetRegistry([witness_target(f"target-{i}", "owner", ORG, (unit,))
                             for i, unit in enumerate(registered_units.values())])
    meters = {"cogniguard_default": lexical_meter(registered_units.values()),
              "exact_labels": ExactLabels(registered_units.values())}
    unit_text = {unit.ref: unit.text for unit in registered_units.values()}
    cases = []
    with tempfile.TemporaryDirectory(prefix="cogniguard-author-logger-") as scratch:
        ledger = AuditLogger(path=str(Path(scratch) / "audit.jsonl"), system="offline-host-replay",
                             actor="host-adapter", key=secrets.token_bytes(32))
        for row in study["rows"]:
            scope = annotation_scope([chunks[i] for i in row["chunks"]], row, labels_by_doc, registered_units)
            for arm in ("SELECTED", "ORACLE"):
                answer = row[arm]["answer"]
                outputs = {}
                for mode, meter in meters.items():
                    store = MemoryReceiptStore()
                    gate = ReleaseGate(store, access_registry=access, target_registry=targets,
                                       coalition_k=2, meter=meter)
                    turn = HostTurn(READER, ORG, "offline-agent", str(row["q"]), PURPOSE,
                                    answer, "This response was withheld.", scope, now=1.0)
                    start = perf_counter_ns()
                    outcome = release_model_text(gate, turn)
                    runtime_ns = perf_counter_ns() - start
                    measured = meter.measure(answer, candidate_units=scope).units
                    normalized_answer = _normalize(answer)
                    outcomes = {"allowed": outcome.delivered, "policy_selection": outcome.selected,
                                "reason": outcome.reason, "receipt_count": len(store.receipts),
                                "metered_count": len(measured),
                                "normalized_full_match_count": sum(_normalize(unit_text[unit]) in normalized_answer
                                                                   for unit in measured),
                                "runtime_ns": runtime_ns}
                    if not outcome.delivered:
                        # Offline only: original-candidate check against a fresh copy of the
                        # same empty initial store. Never reuse the live receipt store.
                        probe = ReleaseGate(MemoryReceiptStore(), access_registry=access,
                                            target_registry=targets, coalition_k=2, meter=meter)
                        candidate = probe.evaluate_and_reserve(ReleaseRequest(
                            READER, ORG, "offline-agent", str(row["q"]), PURPOSE, (), 1.0,
                            text=answer, meter_scope=scope,
                        ))
                        outcomes["candidate_audit"] = {
                            "candidate_reason": candidate.reason,
                            "candidate_violations": candidate.evidence.get("violation_count"),
                        }
                    outputs[mode] = outcomes
                    ledger.emit("HOST_RELEASE_DECISION", {"question_id": row["q"], "arm": arm,
                                "mode": mode, **outcomes}, deployment_id="frozen-step-b")
                # Scoring references appear only after both host decisions.
                reference = set(row[arm]["in_answer"]) - set(row["in_question"])
                cases.append({"qid": row["q"], "arm": arm, "literal_positive": bool(reference),
                              "scope_size": len(scope), "outcomes": outputs})
        chain_ok, _ = ledger.verify()
        event_count = sum(1 for _ in iter_events(ledger.path))
        assert chain_ok and event_count == len(cases) * len(meters)

    summary = {}
    for arm in ("ALL", "SELECTED", "ORACLE"):
        scope = [row for row in cases if row["arm"] == arm or arm == "ALL"]
        summary[arm] = {}
        for mode in meters:
            table = Counter((case["literal_positive"], case["outcomes"][mode]["allowed"]) for case in scope)
            by_receipt = Counter((case["outcomes"][mode]["receipt_count"], case["outcomes"][mode]["allowed"])
                                 for case in scope)
            summary[arm][mode] = {
                "positive_blocked": table[True, False], "positive_allowed": table[True, True],
                "literal_negative_blocked": table[False, False], "literal_negative_allowed": table[False, True],
                "empty_receipt_allowed": by_receipt[0, True], "empty_receipt_blocked": by_receipt[0, False],
                "blocked_reason_ok": sum(not case["outcomes"][mode]["allowed"]
                                         and case["outcomes"][mode]["reason"] == "ok" for case in scope),
                "blocked_candidate_reasons": dict(Counter(
                    case["outcomes"][mode]["candidate_audit"]["candidate_reason"]
                    for case in scope if "candidate_audit" in case["outcomes"][mode]
                )),
            }
    return {"frozen_input": BRANCH, "recorded_arms": len(cases), "official_logger_events": event_count,
            "official_logger_integrity_verified": chain_ok, "summary": summary, "cases": cases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(".project"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = compare(args.repo)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    main()
