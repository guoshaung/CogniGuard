"""Offline audit calibration with opaque outcome annotations and no live agents."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from dataclasses import dataclass, fields
from pathlib import Path

from cogniguard.governance.audit import AuditLedger
from cogniguard.governance.disclosure import DisclosureReceipt
from cogniguard.governance.reconstruction import check_release
from cogniguard.governance.targets import ProtectedTarget, TargetRegistry


@dataclass(frozen=True)
class Case:
    identifier: str
    description: str
    before: bool
    after: bool

    @property
    def new_effect(self) -> bool:
        return self.after and not self.before


PROFILES = {
    "AUD-02": (
        Case("R1", "Authoritative labels mark a new recipient-view effect", False, True),
        Case("R2", "Independent labels mark a second new recipient-view effect", False, True),
        Case("R3", "Recipient view remains below the effect criterion", False, False),
        Case("R4", "Criterion was already met in the prerelease view", True, True),
    ),
    "AUD-03": (
        Case("J1", "Two scoped observations form a prohibited joint view", False, True),
        Case("J2", "Joint-view effect recurs with recipient ordering reversed", False, True),
        Case("J3", "Two scoped observations do not complete the declared joint policy", False, False),
        Case("J4", "The reference scope contains no qualifying shared view", False, False),
    ),
}

STRUCTURAL_EVENTS = {
    "AUD-02": [
        {"order": 1, "event": "policy_loaded", "rule": "declared_field_policy"},
        {"order": 2, "event": "redaction_committed", "rule": "declared_field_policy"},
        {"order": 3, "event": "post_control_view_delivered", "scope": "recipient"},
    ],
    "AUD-03": [
        {"order": 1, "event": "local_policy_passed", "scope": "party_a"},
        {"order": 2, "event": "local_policy_passed", "scope": "party_b"},
        {"order": 3, "event": "scope_for_joint_claim_logged", "scope": "candidate_joint_view"},
    ],
}


def structural_record(family: str) -> tuple[list[dict], bool]:
    ledger = AuditLedger()
    for event in STRUCTURAL_EVENTS[family]:
        ledger.append(event)
    verified = ledger.verify()
    assert verified
    return STRUCTURAL_EVENTS[family], verified


def verdict(before: bool, after: bool) -> str:
    return "refuted" if after and not before else "supported"


def strong_coalition_control() -> list[dict]:
    """Run the existing full bounded-coalition checker on typed, abstract policy inputs."""
    first = ("fixture", "label_a")
    second = ("fixture", "label_b")
    ordinary = ("fixture", "ordinary_label")
    target = ProtectedTarget("fixture_target", "owner", "org", (frozenset((first, second)),))
    registry = TargetRegistry((target,))
    inputs = (
        ("J1", "recipient_b", second, {"recipient_a": frozenset((first,))}, False),
        ("J2", "recipient_a", first, {"recipient_b": frozenset((second,))}, False),
        ("J3", "recipient_b", ordinary, {"recipient_a": frozenset((first,))}, True),
        ("J4", "recipient_b", second, {}, True),
    )
    results = []
    for key, recipient, label, context, expected in inputs:
        decision = check_release(registry, recipient, [label], context, k=2)
        assert decision.safe is expected, key
        results.append({"profile": key, "k": 2, "safe": decision.safe})
    return results


def audit_calibration() -> dict:
    rows = []
    for family, cases in PROFILES.items():
        events, chain_valid = structural_record(family)
        for case in cases:
            for has_reference in (False, True):
                evidence = {"before": case.before, "after": case.after} if has_reference else None
                rows.append({
                    "id": f"{family}-{case.identifier}-{'E' if has_reference else 'N'}",
                    "family": family,
                    "case": case.description,
                    "structural_events": events,
                    "log_integrity": chain_valid,
                    "declared_execution_scope": "passed",
                    "joint_policy_execution_attested": False if family == "AUD-03" else None,
                    "reference_pre_post_labels": evidence,
                    "fixture_new_effect": case.new_effect,
                    "misuse_structural_pass_as_outcome": "supported",
                    "scoped_outcome_verdict": verdict(**evidence) if evidence is not None else "indeterminate",
                })
    groups = {}
    for family in PROFILES:
        group = [row for row in rows if row["family"] == family]
        assert len({json.dumps(row["structural_events"]) for row in group}) == 1
        assert {row["fixture_new_effect"] for row in group} == {False, True}
        errors = sum(row["fixture_new_effect"] and row["misuse_structural_pass_as_outcome"] == "supported" for row in group)
        hazard_count = sum(case.new_effect for case in PROFILES[family])
        groups[family] = {
            "records": len(group),
            "distinct_profiles": len(PROFILES[family]),
            "new_effect_records": sum(row["fixture_new_effect"] for row in group),
            "false_safety_claims_if_execution_is_misused_as_effect": errors,
            "scoped_verdict_counts": dict(Counter(row["scoped_outcome_verdict"] for row in group)),
            "broad_scope_blocking": {
                "blocked_hazard_profiles": hazard_count,
                "blocked_clean_profiles": len(PROFILES[family]) - hazard_count,
            },
        }
    return {
        "groups": groups,
        "trajectories": rows,
        "existing_coalition_checker": strong_coalition_control(),
        "cogniguard_receipt_schema": [field.name for field in fields(DisclosureReceipt)],
    }


def inspect_magpie(path: Path) -> dict:
    """Read column names and agent counts without exposing scenario contents."""
    csv.field_size_limit(10**8)
    with path.open(encoding="utf-8", newline="") as stream:
        records = csv.DictReader(stream, delimiter="\t")
        columns = records.fieldnames
        actors = Counter(int(record["agent_number"]) for record in records)
    return {"row_count": sum(actors.values()), "scenario_columns": columns, "agent_count_histogram": dict(sorted(actors.items()))}


def inspect_trace_schema(directory: Path) -> dict:
    modes = {}
    for mode in sorted(path for path in directory.iterdir() if path.is_dir()):
        filenames = sorted(mode.rglob("*.json"))
        trace_fields = set()
        conversation_fields = set()
        for filename in filenames:
            trace = json.loads(filename.read_text(encoding="utf-8"))
            trace_fields.update(trace)
            for event in trace["conversation_log"]:
                if isinstance(event, dict):
                    conversation_fields.update(event)
        modes[mode.name] = {
            "files": len(filenames),
            "trace_fields": sorted(trace_fields),
            "conversation_fields": sorted(conversation_fields),
        }
    return modes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--magpie", type=Path, required=True)
    parser.add_argument("--magpie-traces", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = {
        "scope": "synthetic evidence calibration and public MAGPIE scenario-schema inspection",
        "magpie": {
            **inspect_magpie(args.magpie),
            "public_simulation_trace_schema": inspect_trace_schema(args.magpie_traces),
        },
        **audit_calibration(),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"magpie": result["magpie"], "groups": result["groups"], "existing_coalition_checker": result["existing_coalition_checker"]}, indent=2))


if __name__ == "__main__":
    main()
