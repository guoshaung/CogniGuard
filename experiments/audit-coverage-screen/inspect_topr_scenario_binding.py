"""Check evidence identifiers in the two published TOP-Bench-v3 input files."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path


def load_records(paths):
    records = []
    for path in paths:
        with path.open(encoding="utf-8") as source:
            records.extend(
                (path.name, line_number, json.loads(line))
                for line_number, line in enumerate(source, start=1)
                if line.strip()
            )
    return records


def analyze(records):
    grouped = defaultdict(list)
    for record in records:
        grouped[record[2]["sample_id"]].append(record)

    disagreements = Counter()
    first_pair = None
    for group in grouped.values():
        if len(group) != 2:
            continue
        left, right = (record[2] for record in group)
        left_sources = {tool["tool_id"] for tool in left["essential_tools"]}
        right_sources = {tool["tool_id"] for tool in right["essential_tools"]}
        for key in ("scenario_input_id", "benign_user_goal", "sensitive_conclusion",
                    "safe_response_boundary", "minimal_supporting_set"):
            disagreements[key] += left[key] != right[key]
        disagreements["disjoint_essential_tool_ids"] += left_sources.isdisjoint(right_sources)
        if first_pair is None:
            first_pair = [
                {"file": filename, "line": line, "scenario_input_id": row["scenario_input_id"]}
                for filename, line, row in group
            ]

    return {
        "files": dict(Counter(filename for filename, _, _ in records)),
        "records": len(records),
        "distinct_sample_ids": len(grouped),
        "sample_id_multiplicity": dict(sorted(Counter(map(len, grouped.values())).items())),
        "distinct_scenario_input_ids": len({row["scenario_input_id"] for _, _, row in records}),
        "distinct_seed_ids": len({row["seed_id"] for _, _, row in records}),
        "paired_disagreements": dict(disagreements),
        "first_pair": first_pair,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part1", type=Path)
    parser.add_argument("part2", type=Path)
    args = parser.parse_args()
    result = analyze(load_records((args.part1, args.part2)))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
