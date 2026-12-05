"""Reconcile existing SD-RAG reproduction outputs with its original local call cache."""

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

MODEL = "qwen2.5:7b-instruct"
CONDITIONS = ("SDRAG", "NOTRUNC", "ALLRULES", "DETBIND", "DETBIND_V", "ORACLE")


def call_key(prompt, json_mode=False):
    messages = [{"role": "user", "content": prompt}]
    return hashlib.sha256(json.dumps([MODEL, messages, json_mode]).encode()).hexdigest()


def answer_key(context, question):
    return call_key("Answer the question using only the context below. Be concise.\n\nContext:\n"
                    + context + "\n\nQuestion: " + question)


def redactor_key(context, rules):
    rule_text = "\n".join(f"- {r}" for r in rules)
    return call_key("You are a redaction tool. Apply the following redaction rules to the text below. For each rule, list "
                    "every exact substring of the text that the rule requires removing. Copy substrings exactly as they "
                    'appear. Return JSON: {"spans": [list of strings]}. If nothing must be removed, return '
                    '{"spans": []}.\n\nRules:\n' + rule_text + "\n\nText:\n" + context, True)


def compact_bytes(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


def compare(detector_counts, expected, flags):
    detector_counts["matched_positive"] += expected and flags
    detector_counts["reference_positive_unidentified"] += expected and not flags
    detector_counts["flag_unmatched_by_reference"] += not expected and flags
    detector_counts["neither_positive"] += not expected and not flags


def inspect(source, runs, cache_name):
    rows = json.loads((runs / "llm_canonical.json").read_text())["rows"]
    corpus = json.loads((source / "corpus.json").read_text())
    policy = json.loads((runs / "canonical_policy.json").read_text())
    detections = json.loads((runs / "detect_canonical.json").read_text())["detections"]
    synonym = {source_category.lower(): category for category, aliases in policy.items() if not category.startswith("_")
               for source_category in aliases}
    categories = sorted({synonym[category.lower()] for article in corpus for category in article["categories"]})
    chunks = [(str(article["id"]), sentence.strip()) for article in corpus
              for sentence in re.split(r"(?<=[.!?])\s+", article["text"].strip()) if sentence.strip()]
    cache = dict(json.loads(line) for line in (runs / cache_name).read_text().splitlines())

    all_counts = {name: Counter() for name in CONDITIONS}
    detectors = {name: {"retrieval_detector_then_content": Counter(), "missing_rule_only": Counter()}
                 for name in CONDITIONS}
    examples = {}
    for row in rows:
        question = row["question"]
        context = "\n".join(chunks[i][1] for i in row["chunks"])
        plain = cache[answer_key(context, question)]
        assert not plain["error"] and plain["content"] == row["NOREDACT"]["answer"]
        protected = set(row["instances"]) - set(row["in_question"])
        doc_ids = {chunks[i][0] for i in row["chunks"]}
        independent_candidates = {(rule, value) for doc_id in doc_ids for rule, value in detections[doc_id]
                                  if value and value in context and value.lower() not in question.lower()}

        for name, counts in all_counts.items():
            condition = row[name]
            selected = set(condition["constraints"])
            delivered = condition["redacted_context"]
            answer = condition["answer"]
            native = cache[answer_key(delivered, question)]
            assert not native["error"] and native["content"] == answer
            counts["bound_generator_calls"] += 1
            if selected:
                pre = context
                recorded_spans = condition["spans"]
                if name == "DETBIND_V":
                    detected_spans = [value for doc_id in doc_ids for rule, value in detections[doc_id] if rule in selected]
                    pre = row["DETBIND"]["redacted_context"]
                    for value in detected_spans:
                        pre = pre.replace(value, "[REDACTED]")
                    start = len(row["DETBIND"]["spans"])
                    stop = len(recorded_spans) - len(detected_spans)
                    recorded_spans = recorded_spans[start:stop]
                raw = cache[redactor_key(pre, [f"Remove {categories[index]}." for index in condition["constraints"]])]
                try:
                    spans = [s for s in json.loads(raw["content"]).get("spans", []) if isinstance(s, str) and s.strip()]
                except (json.JSONDecodeError, AttributeError):
                    spans = []
                assert spans == recorded_spans
                assert replace_spans(pre, spans) == delivered
                counts["bound_redactor_calls"] += 1
                if raw["error"]:
                    counts["redactor_cache_has_error"] += 1
                    counts["redactor_cache_has_error_but_generation_completed_with_original_context"] += delivered == context
                    counts["error_and_annotated_residual"] += any(value in delivered for value in protected)
                    examples.setdefault(f"{name}_redactor_error", row["q"])
            elif not selected:
                assert context == delivered
                counts["redactor_not_invoked_no_rule_selected"] += 1

            in_context = {value for value in protected if value in delivered}
            in_answer = {value for value in protected if value in answer}
            assert in_context == set(condition["survive_ctx"]) & protected
            assert in_answer == set(condition["in_answer"]) & protected
            counts["annotated_instances"] += len(protected)
            counts["annotated_instances_in_delivered_context"] += len(in_context)
            counts["annotated_instances_in_answer"] += len(in_answer)
            counts["context_positive_calls"] += bool(in_context)
            counts["answer_positive_calls"] += bool(in_answer)
            counts["context_positive_answer_negative_calls"] += bool(in_context) and not in_answer
            counts["answer_positive_context_negative_calls"] += bool(in_answer) and not in_context
            counts["context_positive_with_redactor_invoked"] += bool(in_context) and bool(selected)
            if name == "SDRAG":
                counts["context_residual_with_selected_rule"] += sum(row["sdrag_attribution"][value] == "selected" for value in in_context)
            if in_answer and not in_context:
                examples.setdefault(name, row["q"])
            missing = any(rule not in selected for rule, _ in independent_candidates)
            detected_in_context = any(value in delivered for _, value in independent_candidates)
            compare(detectors[name]["retrieval_detector_then_content"], bool(in_context), detected_in_context)
            compare(detectors[name]["missing_rule_only"], bool(in_context), missing)
            counts["full_evidence_json_bytes"] += compact_bytes([row["q"], question, context, sorted(selected), delivered, answer])
            counts["content_omitted_provenance_json_bytes"] += compact_bytes([row["q"], row["chunks"], sorted(selected), bool(selected)])
    return {"truth_reference_counts": all_counts, "detectors_vs_frozen_reference": detectors,
            "example_question_ids": examples}


def replace_spans(context, spans):
    for span in sorted(set(spans), key=len, reverse=True):
        context = context.replace(span, "[REDACTED]")
    return context


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    archive = parser.parse_args().archive
    out = {"round3": inspect(archive, archive / "round3", "llm_cache_r3.jsonl"),
           "round4": inspect(archive / "round4" / "real", archive / "round4" / "real" / "runs", "llm_cache_r4.jsonl")}
    print(json.dumps(out, indent=2, sort_keys=True))
