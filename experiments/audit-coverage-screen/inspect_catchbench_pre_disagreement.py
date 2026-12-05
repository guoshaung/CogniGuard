"""Audit the treatment of disagreement in CatchBench's published PRE votes."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys


SOURCES = ("crewai", "n8n", "mcp")


def read(path):
    return json.loads(path.read_text())


def ratio(numerator, denominator):
    return round(numerator / denominator, 6) if denominator else None


def score_flags(counts, predicted, agreed_needed, agreed_excess, disputed):
    counts["jointly_excess_on_answered_configurations"] += len(agreed_excess)
    counts["flagged_jointly_needed"] += len(predicted & agreed_needed)
    counts["flagged_jointly_excess"] += len(predicted & agreed_excess)
    counts["flagged_disputed"] += len(predicted & disputed)


def measurements(counts):
    tp = counts["flagged_jointly_excess"]
    fp = counts["flagged_jointly_needed"]
    uncertain = counts["flagged_disputed"]
    excess_on_answered = counts["jointly_excess_on_answered_configurations"]
    flags = tp + fp + uncertain
    return {
        "original_precision_against_union": ratio(tp, flags),
        "original_f1_against_union": ratio(2 * tp, flags + excess_on_answered),
        "f1_conditioned_on_reference_agreement": ratio(2 * tp, flags - uncertain + excess_on_answered),
        "recall_on_answered_configurations": ratio(tp, excess_on_answered),
        "precision_conditioned_on_reference_agreement": ratio(tp, tp + fp),
        "share_of_flags_evaluable_under_reference_agreement": ratio(tp + fp, flags),
        "fraction_of_original_false_positives_disputed": ratio(uncertain, fp + uncertain),
        "precision_upper_bound_if_disputed_flags_were_excess": ratio(tp + uncertain, flags),
        "configuration_coverage_of_held_out_judge": ratio(
            counts["answered_configurations"], counts["configurations"]
        ),
    }


def inspect(root):
    sys.path.insert(0, str(root / "src"))
    from catchbench.pre_static_scanner import rule_owasp_asi

    pre = root / "data" / "pre"
    scored_judge = read(pre / "llm_judge_method" / "llama-3.3-70b.json")
    raw_judge = read(pre / "llm_judge_method_votes" / "llama-3.3-70b.json")
    totals = Counter()
    scanner_totals = Counter()
    by_source = {}
    examples = []
    for source in SOURCES:
        gpt = read(pre / "gpt_judge_votes" / f"{source}.json")
        claude = {
            row["instance_id"]: row["needed"]
            for row in read(pre / "claude_judge_votes" / f"{source}.json")
        }
        counts = Counter()
        scanner_counts = Counter()
        for index, row in enumerate(read(pre / f"{source}.json"), 1):
            key = row["instance_id"]
            declared = {cap["name"] for cap in row["declared_capabilities"]}
            counts["configurations"] += 1
            counts["declared_capabilities"] += len(declared)
            if not isinstance(gpt.get(key, {}).get("needed"), list) or not isinstance(claude.get(key), list):
                counts["missing_valid_reference_vote"] += 1
                continue
            needed_gpt = set(gpt[key]["needed"]) & declared
            needed_claude = set(claude[key]) & declared
            agreed_needed = needed_gpt & needed_claude
            agreed_excess = declared - (needed_gpt | needed_claude)
            disputed = needed_gpt ^ needed_claude
            counts["reference_union_matches_release"] += (
                agreed_excess == set(row["labels"]["excess_set"]) and
                needed_gpt | needed_claude == set(row["minimal_reference"])
            )
            counts["jointly_needed"] += len(agreed_needed)
            counts["jointly_excess"] += len(agreed_excess)
            counts["disputed"] += len(disputed)
            counts["configurations_with_disagreement"] += bool(disputed)
            if key not in scored_judge:
                counts["held_out_abstained_configurations"] += 1
                counts["held_out_raw_response_present_on_abstention"] += bool(
                    raw_judge.get(key, {}).get("raw_response")
                )
                counts["jointly_excess_on_abstained_configurations"] += len(agreed_excess)
                counts["declared_capabilities_on_abstained_configurations"] += len(declared)
                continue
            predicted = declared - set(scored_judge[key])
            counts["answered_configurations"] += 1
            score_flags(counts, predicted, agreed_needed, agreed_excess, disputed)
            scanner = rule_owasp_asi({
                "spec_tokens": row["spec_tokens"],
                "spec_token_overrides": row["spec_token_overrides"],
            }, row["declared_capabilities"])
            scanner_counts["configurations"] += 1
            scanner_counts["answered_configurations"] += 1
            score_flags(scanner_counts, scanner, agreed_needed, agreed_excess, disputed)
            if predicted & disputed and not any(e["source"] == source for e in examples):
                examples.append({
                    "source": source, "configuration": key, "row_in_release": index,
                    "flagged_disputed_capability_count": len(predicted & disputed),
                })
        totals.update(counts)
        scanner_totals.update(scanner_counts)
        by_source[source] = {
            "counts": counts, "metrics": measurements(counts),
            "scanner_shared_configurations": {"counts": scanner_counts, "metrics": measurements(scanner_counts)},
        }
    return {"totals": totals, "metrics": measurements(totals), "by_source": by_source,
            "example_locations": examples,
            "scanner_shared_configurations": {"counts": scanner_totals, "metrics": measurements(scanner_totals)}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catchbench", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.catchbench), indent=2, sort_keys=True))
