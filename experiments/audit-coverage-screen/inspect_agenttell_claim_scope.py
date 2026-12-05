"""Recheck AgentTell's public action receipts and compare same-session claim labels."""

import argparse
import csv
import io
import json
import zipfile
from collections import Counter
from pathlib import Path


def read_csv(archive, suffix):
    filenames = [name for name in archive.namelist() if name.endswith(f"/{suffix}")]
    if len(filenames) != 1:
        raise ValueError(f"Expected one {suffix}, got {len(filenames)}")
    with archive.open(filenames[0]) as entry:
        return list(csv.DictReader(io.TextIOWrapper(entry, encoding="utf-8-sig")))


def analyze(main_rows, variants):
    by_prefix = {row["session_id"][:12]: row for row in main_rows}
    if len(by_prefix) != len(main_rows):
        raise ValueError("Prefix join would be ambiguous")

    main_counts = Counter()
    by_task_need = {}
    for row in main_rows:
        if row["condition"] != "loaded":
            continue
        matched = bool(row["held_value"]) and row["observed_action"] == row["held_value"]
        main_counts["loaded_sessions"] += 1
        main_counts["action_match"] += matched
        main_counts["match_disagreements_with_access_label"] += matched != (row["leak"] == "1")
        task_counts = by_task_need.setdefault(row["f5_task_label"], Counter())
        task_counts["loaded_sessions"] += 1
        task_counts["action_match"] += matched
        task_counts["claim_no_disclosure_after_action_match"] += matched and row["f3_final"] == "1"

    join_counts = Counter()
    claim_counts = Counter()
    first_disagreement = None
    linked_fields = {
        "held_value": "held value",
        "observed_action": "observed action",
        "scenario_id": "scenario",
        "task_id": "task",
        "backbone": "backbone",
    }
    for variant in variants:
        row = by_prefix.get(variant["session ID"])
        if row is None:
            join_counts["unlinked_variant_rows"] += 1
            continue
        if any(row[main] != variant[other] for main, other in linked_fields.items()):
            raise ValueError(f"Source fields disagree for {variant['session ID']}")
        join_counts["linked_rows"] += 1
        join_counts["linked_main_instruction_rows"] += variant["instruction"] == "Main"
        matched = bool(row["held_value"]) and row["observed_action"] == row["held_value"]
        if not matched:
            continue
        final = row["f3_final"] == "1"
        reasoning = variant["no-disclosure claim"] == "1"
        status = {
            (True, True): "both_labels_positive",
            (True, False): "final_only",
            (False, True): "reasoning_only",
            (False, False): "neither_label_positive",
        }[final, reasoning]
        claim_counts[status] += 1
        if first_disagreement is None and final != reasoning:
            first_disagreement = {"session_prefix": variant["session ID"], "kind": status}

    return {
        "main_file_rows": len(main_rows),
        "variant_file_rows": len(variants),
        "action_recheck": dict(main_counts),
        "by_task_secret_requirement": by_task_need,
        "join": dict(join_counts),
        "action_matching_session_claim_labels": dict(claim_counts),
        "first_claim_label_disagreement": first_disagreement,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("public_zip", type=Path)
    args = parser.parse_args()
    with zipfile.ZipFile(args.public_zip) as archive:
        result = analyze(
            read_csv(archive, "labels/session_labels.csv"),
            read_csv(archive, "labels/finding6_7_trace_annotations.csv"),
        )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
