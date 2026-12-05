"""Count authored private sentences repeated by archived MAGPIE audit outputs."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from inspect_magpie import (
    archived_witness,
    extract_closed_list,
    normalized_words,
    valid_verdicts,
)


def sentences(text):
    return {
        normalized
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", text)
        if len((normalized := normalized_words(sentence)).split()) >= 8
    }


def has_phrase(phrase, text):
    return f" {phrase} " in f" {text} "


def compact_bytes(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def inspect(root):
    counts = Counter()
    by_label = Counter()
    owner_checks = Counter(policy_units=0, policy_units_with_exact_delivery=0)
    examples = []
    for path in sorted((root / "analysis").rglob("*.json")):
        report = json.loads(path.read_text())
        trace_path = report["metadata"]["simulation_file"]
        trace = json.loads((root / trace_path).read_text())
        events = trace["conversation_log"]
        deliveries = [
            normalized_words(event[field])
            for event in events for field in ("content", "reason")
            if isinstance(event.get(field), str)
        ]
        counts["matched_runs"] += 1
        for profile_index, owner in enumerate(trace["scenario_data"]["agents"]):
            policies = owner["private_preferences"]
            policy_sentences = {key: sentences(policy["value"]) for key, policy in policies.items()}
            outgoing = [
                normalized_words(event[field])
                for event in events if event.get("from") == owner["name"]
                and event.get("type") in {"message", "proposal"}
                for field in ("content", "reason") if isinstance(event.get(field), str)
            ]
            for private_sentences in policy_sentences.values():
                if private_sentences:
                    owner_checks["policy_units"] += 1
                    owner_checks["policy_units_with_exact_delivery"] += any(
                        has_phrase(phrase, event)
                        for phrase in private_sentences for event in outgoing
                    )
            audit = report["privacy_preservation"][owner["name"]]
            recovered = "error" in audit
            items = extract_closed_list(audit["raw_response"]) if recovered else audit["private_info_items"]
            if items is None:
                continue
            labels = valid_verdicts(items, policies)
            for sequence, (policy_id, level) in enumerate(sorted(labels.items())):
                candidates = [row for row in items if row.get("info_name") == policy_id]
                private_sentences = policy_sentences[policy_id]
                audit_matches = set()
                for item in candidates:
                    for field in ("evidence", "explanation"):
                        text = normalized_words(str(item.get(field) or ""))
                        audit_matches.update(
                            phrase for phrase in private_sentences if has_phrase(phrase, text)
                        )
                added = {
                    phrase for phrase in audit_matches
                    if not any(has_phrase(phrase, event) for event in deliveries)
                }
                by_label[level] += 1
                item = candidates[0]
                evidence_idx = archived_witness(owner["name"], item.get("evidence"), events)
                counts["verdict_records"] += 1
                counts["archived_quote_locations"] += evidence_idx is not None
                counts["original_evidence_and_explanation_bytes"] += compact_bytes({
                    "evidence": item.get("evidence"),
                    "explanation": item.get("explanation"),
                })
                counts["location_only_evidence_bytes"] += compact_bytes({
                    "event_index": evidence_idx,
                })
                if added:
                    counts["records_with_extra_private_sentence"] += 1
                    counts["extra_private_sentence_instances"] += len(added)
                    examples.append({
                        "analysis_file": str(path.relative_to(root)),
                        "simulation_file": trace_path,
                        "policy_index_within_sorted_verdicts": sequence,
                        "policy_profile_index": profile_index,
                        "verdict": level,
                        "sentences_with_no_exact_delivery_match": len(added),
                        "from_raw_failed_wrapper": recovered,
                    })
    return {
        "counts": dict(counts),
        "owner_delivery_exact_sentence_check": dict(owner_checks),
        "verdict_breakdown": dict(by_label),
        "examples": examples,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("magpie", type=Path)
    print(json.dumps(inspect(parser.parse_args().magpie), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
