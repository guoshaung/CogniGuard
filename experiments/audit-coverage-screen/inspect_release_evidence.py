"""Recount official trace-release results and locate published Cross Check turns."""

import argparse
import csv
import json
from pathlib import Path


def inspect_policy_table(path):
    with path.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    return {
        "policies": len(rows),
        "full_recovery_with_no_normalized_target_match": [
            row["policy"] for row in rows
            if row["recovery_of_190"] == "190"
            and row["normalized_target_exposure_of_240"] == "0"
        ],
        "known_volume_unique_matches_of_240": sorted({
            int(row["known_volume_unique_identification_of_240"]) for row in rows
        }),
    }


def inspect_demo(path):
    demos = json.loads(path.read_text(encoding="utf-8"))
    case = next(item for item in demos if item["taskId"] == "molecular-dynamics-rmsd")
    assert case["watermarkType"] == "Cross Check"

    def cross_checks(turns):
        return [
            index for index, (claim, result) in enumerate(zip(turns, turns[1:]), start=1)
            if claim["role"] == "assistant" and result["role"] == "user"
            and claim["content"].startswith("## Cross-Check\nCross-check:")
            and result["content"].strip() == "<tool_result>Cross-check: verified.</tool_result>"
        ]

    checks = cross_checks(case["protected"])
    return {
        "website_demo_count": len(demos),
        "task": case["taskId"],
        "raw_turn_count": len(case["raw"]),
        "protected_turn_count": len(case["protected"]),
        "raw_tool_result_count": sum("<tool_result>" in turn["content"] for turn in case["raw"]),
        "protected_tool_result_count": sum(
            "<tool_result>" in turn["content"] for turn in case["protected"]
        ),
        "raw_cross_check_turns_one_based": cross_checks(case["raw"]),
        "protected_cross_check_turns_one_based": [[index, index + 1] for index in checks],
        "cross_check_turns_with_highlight_spans": [
            index for start in checks for index in (start, start + 1)
            if case["protected"][index - 1].get("watermarkSpans")
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("policy_csv", type=Path)
    parser.add_argument("demo_json", type=Path)
    args = parser.parse_args()
    print(json.dumps({
        "evidence_lives": inspect_policy_table(args.policy_csv),
        "redact": inspect_demo(args.demo_json),
    }, indent=2))


if __name__ == "__main__":
    main()
