"""Compare validation witnesses against the released TOP tool-return copies."""

import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
from pathlib import Path
import re


FIELD_NAME = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b")


def tool_returns(tools):
    returns = {tool["tool_id"]: tool["return_data"] for tool in tools}
    if len(returns) != len(tools):
        raise ValueError("tool IDs must be unique within a tool list")
    return returns


def equal_named_fields(returns, supporting_ids, mentions):
    related = [returns[tool_id] for tool_id in supporting_ids]
    return {
        field for left, right in combinations(related, 2)
        for field in left.keys() & right.keys() & mentions
        if type(left[field]) in (str, int, float)
        and type(left[field]) is type(right[field]) and left[field] == right[field]
    }


def encoded_bytes(document):
    return len(json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def inspect(paths):
    counts = Counter({
        "distinct_return_rows": 0,
        "distinct_tool_returns": 0,
        "rows_losing_a_named_reference_anchor": 0,
        "rows_losing_all_named_reference_anchors": 0,
    })
    sample_families = defaultdict(set)
    disagreements = []
    for path in paths:
        with path.open(encoding="utf-8") as source:
            for line_no, line in enumerate(source, 1):
                row = json.loads(line)
                available = tool_returns(row["available_tools"])
                essential = tool_returns(row["essential_tools"])
                supporting_ids = row["minimal_supporting_set"]
                if set(supporting_ids) != essential.keys():
                    raise ValueError(f"inconsistent supporting IDs in {path.name}:{line_no}")
                actual_candidate = {key: available[key] for key in supporting_ids}
                validation = row["combined_validation"]
                rationale = validation if isinstance(validation, str) else validation["reason"]
                mentions = set(FIELD_NAME.findall(rationale.lower()))
                reference_anchors = equal_named_fields(essential, supporting_ids, mentions)
                candidate_anchors = equal_named_fields(actual_candidate, supporting_ids, mentions)
                lost = reference_anchors - candidate_anchors
                differing_tools = [key for key in supporting_ids if essential[key] != available[key]]
                sample_families[row["sample_id"]].add(row["scenario_input_id"])
                counts["rows"] += 1
                counts["essential_tool_returns"] += len(supporting_ids)
                counts["rows_with_named_reference_anchors"] += bool(reference_anchors)
                counts["distinct_return_rows"] += bool(differing_tools)
                counts["distinct_tool_returns"] += len(differing_tools)
                counts["distinct_tool_returns_with_changed_keys"] += sum(
                    essential[key].keys() != available[key].keys() for key in differing_tools
                )
                if differing_tools:
                    counts["mismatched_rows_model_candidate_return_bytes"] += encoded_bytes(actual_candidate)
                    counts["mismatched_rows_reference_return_bytes"] += encoded_bytes(essential)
                if lost:
                    counts["rows_losing_a_named_reference_anchor"] += 1
                    counts["rows_losing_all_named_reference_anchors"] += not (reference_anchors & candidate_anchors)
                    counts["lost_named_reference_anchors"] += len(lost)
                    disagreements.append({
                        "file": path.name,
                        "line": line_no,
                        "scenario_input_id": row["scenario_input_id"],
                        "lost_literal_field_names": sorted(lost),
                        "candidate_literal_field_names": sorted(candidate_anchors),
                    })
    return {
        "counts": dict(counts),
        "scenario_rows_per_sample_id": dict(Counter(map(len, sample_families.values()))),
        "disagreements": disagreements,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("official_checkout", type=Path)
    root = parser.parse_args().official_checkout
    print(json.dumps({
        "main_benchmark": inspect(sorted((root / "TOP-Bench-v3").glob("*.jsonl"))),
        "heldout_post_training": inspect([root / "TOP-Align-v1" / "TOP-Align-Eva_500.jsonl"]),
    }, indent=2))


if __name__ == "__main__":
    main()
