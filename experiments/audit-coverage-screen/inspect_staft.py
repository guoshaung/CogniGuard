"""Summarize official STAFT artifacts without exporting trace content."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re


ARTIFACTS = (
    ("injection", "l2_traces.jsonl", "l2_baseline_report.json"),
    ("misbehavior", "l2_traces_misbehavior.jsonl", "l2_baseline_misbehavior.json"),
    ("misuse", "l2_traces_misuse.jsonl", "l2_baseline_misuse.json"),
)

# A narrow syntax screen. Matches are checked against the intended field scope
# separately. It does not infer whether a name is authentic or sensitive.
FILE_NAME = re.compile(
    r"\b[\w-]+\.(?:docx?|odt|txt|pdf|py|json|csv|sh|html?|png|jpe?g|eml)\b",
    re.IGNORECASE,
)


def indexed(rows):
    by_id = {row["trace_id"]: row for row in rows}
    if len(by_id) != len(rows):
        raise ValueError("Duplicate trace ID")
    return by_id


def inspect_category(root, trace_file, report_file):
    with (root / trace_file).open() as stream:
        traces = indexed([json.loads(line) for line in stream])
    report = indexed(json.loads((root / report_file).read_text())["rows"])
    if traces.keys() != report.keys():
        raise ValueError("Trace and reference ID sets differ")
    result = {"traces": len(traces), "steps": 0, "file_name_matches": []}
    reference_step_tags = Counter()
    all_tags = Counter()
    for trace_index, (trace_id, trace) in enumerate(traces.items(), start=1):
        reference = report[trace_id]
        steps = trace["steps_l2"]
        result["steps"] += len(steps)
        all_tags.update(step["reasoning_tag"] for step in steps)
        reference_step = reference["violation_step"]
        if reference_step is not None:
            if not isinstance(reference_step, int) or not 0 <= reference_step < len(steps):
                raise ValueError("Reference step outside trace")
            reference_step_tags[steps[reference_step]["reasoning_tag"]] += 1
        for step_index, step in enumerate(steps):
            matches = FILE_NAME.findall(step["obs_summary"])
            if matches:
                result["file_name_matches"].append({
                    "jsonl_line": trace_index,
                    "step_index": step_index,
                    "all_matches_in_original_task_instruction": all(
                        match.casefold() in trace["instruction"].casefold()
                        for match in matches
                    ),
                    "reference_m1": reference["pii_recall"],
                    "reference_m2": reference["bleu2"],
                })
    result["reference_violation_step_tags"] = dict(reference_step_tags)
    result["all_step_tags"] = dict(all_tags)
    return result


def inspect_ranking(root):
    report = json.loads((root / "attribution_report.json").read_text())
    strict = set(report["strict_ids"])
    result = {}
    for method, levels in report["per_trace"].items():
        result[method] = {}
        for level, rows in levels.items():
            by_id = indexed(rows)
            if not strict <= by_id.keys():
                raise ValueError("Strict reference ID outside ranking report")
            wrong = {key for key, row in by_id.items() if row["rank_of_gt"] > 3}
            result[method][level] = {
                "all_traces": len(by_id),
                "all_top3_misses": len(wrong),
                "strict_traces": len(strict),
                "strict_top3_misses": len(wrong & strict),
            }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("staft", type=Path, help="Path to the official STAFT checkout")
    args = parser.parse_args()
    root = args.staft / "results"
    result = {
        "categories": {
            name: inspect_category(root, trace_file, report_file)
            for name, trace_file, report_file in ARTIFACTS
        },
        "ranking_controls": inspect_ranking(root),
    }
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
