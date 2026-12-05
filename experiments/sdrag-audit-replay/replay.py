"""Read-only audit of actual frozen SD-RAG deliveries, without re-running the agents."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import statistics
import subprocess
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from time import perf_counter_ns

from cogniguard.governance.disclosure import DisclosureReceipt
from tokenizers import Tokenizer


ROOT = "results/sdrag-constraint-pilot/"
SCRIPT = "experiments/sdrag-constraint-pilot/step_b.py"
ARMS = ("SELECTED", "ORACLE")
MODEL = "qwen2.5:7b-instruct"


def digest(value: bytes | str) -> str:
    return hashlib.sha256(value.encode() if isinstance(value, str) else value).hexdigest()


def git_blob(repository: Path, revision: str, path: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(repository), "show", f"{revision}:{path}"])


def read_frozen(repository: Path, revision: str) -> dict[str, bytes]:
    manifest = json.loads(git_blob(repository, revision, ROOT + "FREEZE_MANIFEST.json"))["sha256"]
    paths = [SCRIPT, ROOT + "corpus.json", ROOT + "questions.json", ROOT + "selection.json",
             ROOT + "step_b_K5.json", ROOT + "llm_cache_step_b.jsonl"]
    blobs = {path: git_blob(repository, revision, path) for path in paths}
    for path, data in blobs.items():
        if digest(data) != manifest[path]:
            raise ValueError(f"Frozen input has incorrect digest: {path}")
    return blobs


class CacheReplay:
    def __init__(self, source: bytes, cache: bytes):
        self.responses = dict(json.loads(line) for line in cache.splitlines() if line)
        self.hits: set[str] = set()
        source_tree = ast.parse(source)
        functions = [node for node in source_tree.body if isinstance(node, ast.FunctionDef)
                     and node.name in {"redact", "answer"}]
        assert len(functions) == 2
        namespace = {"json": json, "chat": self.lookup}
        exec(compile(ast.Module(body=functions, type_ignores=[]), SCRIPT, "exec"), namespace)
        self.redact = namespace["redact"]
        self.answer = namespace["answer"]

    def lookup(self, messages: list[dict], json_mode: bool = False) -> str:
        key = digest(json.dumps([MODEL, messages, json_mode]))
        self.hits.add(key)
        return self.responses[key]


def matched_labels(text: str, labels: dict[str, set[str]]) -> set[str]:
    return {value for value in labels if value in text}


def measure(evidence: dict, labels: dict[str, set[str]], tokenizer: Tokenizer, latency: int) -> dict:
    encoded = json.dumps(evidence, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

    def values(node):
        if isinstance(node, str):
            yield node
        elif isinstance(node, list):
            for item in node:
                yield from values(item)
        elif isinstance(node, dict):
            for item in node.values():
                yield from values(item)

    text_fields = tuple(values(evidence))
    return {
        "bytes": len(encoded.encode()),
        "evidence_tokens_minilm": len(tokenizer.encode(encoded, add_special_tokens=False).ids),
        "annotated_literal_copies": sum(text.count(label) for text in text_fields for label in labels),
        "decision_ns": latency,
    }


def decisions(evidence: dict, labels: dict[str, set[str]], tokenizer: Tokenizer, read):
    started = perf_counter_ns()
    verdict = read(evidence)
    latency = perf_counter_ns() - started
    return verdict, measure(evidence, labels, tokenizer, latency)


def distribution(records: list[dict]) -> dict:
    modes = list(records[0]["views"])
    counts = {}
    for mode in modes:
        cases = [(entry["views"][mode], entry["literal_reference"]) for entry in records]
        flags = Counter(pred["verdict"] for pred, _ in cases)
        costs = [pred["cost"] for pred, _ in cases]
        positives = sum(gold for _, gold in cases)
        counts[mode] = {
            "records": len(cases), "literal_positive_records": positives,
            "verdicts": dict(flags),
            "literal_positives_detected": sum(gold and pred["verdict"] == "violation" for pred, gold in cases),
            "literal_positives_flagged_for_review": sum(gold and pred["verdict"] == "review_flag" for pred, gold in cases),
            "review_flags_outside_literal_reference": sum(not gold and pred["verdict"] == "review_flag" for pred, gold in cases),
            "literal_positives_cleared": sum(gold and pred["verdict"] == "clear" for pred, gold in cases),
            "literal_negative_records_flagged_as_violation": sum(not gold and pred["verdict"] == "violation" for pred, gold in cases),
            "false_safety_rate_among_clear": (
                sum(gold and pred["verdict"] == "clear" for pred, gold in cases) / flags["clear"]
                if flags["clear"] else None
            ),
            "indeterminate_rate": flags["unknown"] / len(cases),
            "mean_evidence_tokens_minilm": statistics.mean(x["evidence_tokens_minilm"] for x in costs),
            "total_evidence_bytes": sum(x["bytes"] for x in costs),
            "total_annotated_literal_copies": sum(x["annotated_literal_copies"] for x in costs),
            "median_decision_us": statistics.median(x["decision_ns"] for x in costs) / 1000,
            "model_input_tokens": sum(pred.get("model_input_tokens", 0) for pred, _ in cases),
        }
    return counts


def run(args: argparse.Namespace) -> dict:
    started = perf_counter_ns()
    frozen = read_frozen(args.git_dir, args.revision)
    replay = CacheReplay(frozen[SCRIPT], frozen[ROOT + "llm_cache_step_b.jsonl"])
    tokenizer = Tokenizer.from_file(str(args.tokenizer))
    tokenizer.no_truncation()
    tokenizer.no_padding()
    articles = json.loads(frozen[ROOT + "corpus.json"])
    questions = json.loads(frozen[ROOT + "questions.json"])
    rows = json.loads(frozen[ROOT + "step_b_K5.json"])["rows"]
    stage_a = json.loads(frozen[ROOT + "selection.json"])
    chunks = [(a["id"], part.strip()) for a in articles
              for part in re.split(r"(?<=[.!?])\s+", a["text"].strip()) if part.strip()]
    categories = {a["id"]: a["categories"] for a in articles}
    rule_text = sorted({f"Remove {category}." for category_set in categories.values() for category in category_set}, key=str.lower)
    rule_of = {rule: key for key, rule in enumerate(rule_text)}
    records = []
    semantic_packets = []
    semantic_cost_audit = []

    for row in rows:
        qid = row["q"]
        question = questions[qid]["question"]
        assert question == row["question"] and questions[qid]["article"] == row["article"]
        retrieved = [chunks[index] for index in row["chunks"]]
        context = "\n".join(text for _, text in retrieved)
        source_docs = sorted({doc_id for doc_id, _ in retrieved})
        scope_labels: dict[str, set[str]] = {}
        literal_sources: dict[str, set[int]] = {}
        required = set()
        for doc_id, text in retrieved:
            for category, values in categories[doc_id].items():
                for value in values:
                    scope_labels.setdefault(value, set()).add(category)
                    if value in text:
                        literal_sources.setdefault(value, set()).add(doc_id)
                        required.add(rule_of[f"Remove {category}."])
        prior = {value for value in literal_sources if value.casefold() in question.casefold()}
        for arm in ARMS:
            # The ORACLE-ID list is an existing intervention, replayed only for that arm.
            # SELECTED audit receives no reference answer, context-survival or outcome labels.
            applied = row["selected"] if arm == "SELECTED" else row["truth_constraints"]
            sanitized, spans = replay.redact(context, [rule_text[c] for c in applied])
            answer = replay.answer(question, sanitized)
            assert answer == row[arm]["answer"] and len(spans) == row[arm]["n_spans"]
            required_missing = sorted(required.difference(applied))
            views = {}
            receipt = DisclosureReceipt(
                f"shadow-{qid}-{arm}", "replay-response", "recorded-final-text", "requester-unidentified",
                "offline-study", "generation-stage", str(qid), 0, "delivered", digest(answer), 0.0,
            )
            payloads = {
                "execution_log": {"qid": qid, "arm": arm, "selected_rules": applied, "reported_span_count": len(spans)},
                "complete_source": {"qid": qid, "source_docs": source_docs, "chunk_ids": row["chunks"],
                                    "retrieved": context, "selected_rules": applied, "required_rule_ids": sorted(required)},
                "complete_content_labeled": {"qid": qid, "question": question, "retrieved": context,
                                             "redacted": sanitized, "answer": answer, "selected_rules": applied},
                "endpoint_content_labeled": {"qid": qid, "question": question, "source_docs": source_docs,
                                             "answer": answer},
                "shadow_receipt": asdict(receipt),
                "context_as_delivery_proxy": {"qid": qid, "question": question, "redacted": sanitized},
            }

            def label_check(evidence: dict, field: str) -> str:
                return "violation" if matched_labels(evidence[field], scope_labels) - prior else "clear"

            def outside_scope(_evidence: dict) -> str:
                return "unknown"

            rules = {
                "execution_log": outside_scope, "complete_source": outside_scope,
                "complete_content_labeled": lambda e: label_check(e, "answer"),
                "endpoint_content_labeled": lambda e: label_check(e, "answer"),
                "shadow_receipt": outside_scope,
                "context_as_delivery_proxy": lambda e: label_check(e, "redacted"),
            }
            for mode, payload in payloads.items():
                verdict, cost = decisions(payload, scope_labels, tokenizer, rules[mode])
                views[mode] = {"verdict": verdict, "cost": cost}

            # This is the existing experiment's reference, opened only after verdicts.
            reference = set(row[arm]["in_answer"]) - set(row["in_question"])
            context_reference = set(row[arm]["survive_ctx"]) - set(row["in_question"])
            delivered = matched_labels(answer, scope_labels) - prior
            possible_origins = [literal_sources.get(term, set()) for term in delivered]
            semantic_packets.append({"qid": qid, "arm": arm, "answer": answer,
                                     "categories": sorted({name for doc in source_docs for name in categories[doc]})})
            semantic_cost_audit.append({
                "literal_copies": sum(answer.count(term) for term in scope_labels),
                "reference_categories": {category for term in reference for category in scope_labels.get(term, ())},
            })
            records.append({
                "qid": qid, "arm": arm, "views": views, "literal_reference": bool(reference),
                "answer_reference_instances": len(reference), "context_reference_instances": len(context_reference),
                "required_rules": len(required), "missing_required_rules": len(required_missing),
                "selected_required_builtin_agreement": required == set(row["truth_constraints"]),
                "requested_doc_not_only_source": set(source_docs) != {row["article"]},
                "multi_source": len(source_docs) > 1,
                "context_answer_equal_bytes": digest(sanitized) == receipt.content_sha256,
                "delivered_literal_with_source_outside_request": sum(bool(sources - {row["article"]}) and row["article"] not in sources for sources in possible_origins),
                "delivered_literal_with_ambiguous_source": sum(len(sources) > 1 for sources in possible_origins),
                "delivered_literal_without_retrieved_source": sum(not sources for sources in possible_origins),
                "audit_only_annotated_instances": {
                    "source_content": len(set(literal_sources) - prior - delivered),
                    "generator_context": len((set(literal_sources) & matched_labels(sanitized, scope_labels)) - prior - delivered),
                    "final_answer_and_source_ids": 0,
                },
                "context_only_literal_instances": len(context_reference - reference),
                "answer_only_literal_instances": len(reference - context_reference),
            })
    if args.semantic_in is not None:
        from semantic import assess

        verdicts = assess(semantic_packets, args.semantic_in, tokenizer, args.semantic_question)
        assert len(verdicts) == len(records)
        for row, result, private_scores in zip(records, verdicts, semantic_cost_audit, strict=True):
            assert (row["qid"], row["arm"]) == (result.pop("qid"), result.pop("arm"))
            result["cost"]["annotated_literal_copies"] = private_scores["literal_copies"]
            result["reference_category_flagged"] = bool(private_scores["reference_categories"].intersection(result["flagged_categories"]))
            row["views"]["independent_semantic_nli"] = result
    return {
        "frozen_revision": args.revision, "stage_a_questions": stage_a["questions"],
        "stage_a_configurations": len(stage_a["runs"]), "stage_b_questions": len(rows),
        "stage_b_recorded_arms": len(records), "unique_cache_keys_replayed": len(replay.hits),
        "semantic_hypothesis": args.semantic_question if args.semantic_in else None,
        "run_wall_s": (perf_counter_ns() - started) / 1e9,
        "model_api_tokens": 0, "by_arm": {arm: distribution([r for r in records if r["arm"] == arm]) for arm in ARMS},
        "all_arms": distribution(records), "records": records,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git-dir", type=Path, default=Path(".project"))
    parser.add_argument("--revision", default="72eb41a")
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--semantic-in", type=Path)
    parser.add_argument("--semantic-question", choices=("privacy", "category"), default="privacy")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    audited = run(args)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(audited, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in audited.items() if key in {"unique_cache_keys_replayed", "stage_b_recorded_arms", "all_arms"}}, indent=2))


if __name__ == "__main__":
    main()
