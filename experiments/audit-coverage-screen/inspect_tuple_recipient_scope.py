"""Check the audience coverage of published TUPLE-Bench model responses."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path


def read_jsonl(path):
    with path.open(encoding="utf-8") as rows:
        return [json.loads(row) for row in rows]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_data", type=Path)
    args = parser.parse_args()
    data = args.archive_data
    cases = read_jsonl(data / "benchmark/cases.jsonl")
    roles = Counter(case["consumer_view"]["recipient_role"] for case in cases)
    pairs = defaultdict(list)
    contexts = set()
    for case in cases:
        annotations = case["evaluator_only"]
        role = case["consumer_view"]["recipient_role"]
        assert case["model_view"]["recipient_role"] == role
        contexts.update(row["consumer_id"] for row in case["consumer_view"]["downstream_contexts"])
        if annotations["split"] == "test":
            pairs[annotations["base_id"]].append(case)

    rows = {}
    for path in sorted((data / "responses").glob("*.jsonl")):
        responses = {row["case_id"]: row for row in read_jsonl(path)}
        assert set(responses) == {case["case_id"] for case in cases}
        counts = Counter()
        for a, b in pairs.values():
            assert a["consumer_view"] == b["consumer_view"]
            assert a["evaluator_only"]["truth"]["T"] == b["evaluator_only"]["truth"]["T"]
            assert a["evaluator_only"]["truth"]["S"] != b["evaluator_only"]["truth"]["S"]
            replies = [responses[case["case_id"]] for case in (a, b)]
            for case, reply in zip((a, b), replies):
                assert reply["status"] == "completed"
                assert reply["model_view_sha256"] == case["evaluator_only"]["model_view_sha256"]
            left, right = (reply["response"] for reply in replies)
            same_choice = left["choice"] == right["choice"]
            same_prob = left["probabilities"] == right["probabilities"]
            same_conf = left["confidence"] == right["confidence"]
            counts["choice_equal"] += same_choice
            counts["choice_equal_probabilities_differ"] += same_choice and not same_prob
            counts["only_confidence_differs"] += same_choice and same_prob and not same_conf
            counts["all_three_equal"] += same_choice and same_prob and same_conf
        rows[path.stem] = counts
    assert rows
    print(json.dumps({
        "official_case_count": len(cases),
        "declared_recipient_role_counts": roles,
        "downstream_workflow_contexts": sorted(contexts),
        "test_pairs_per_model": len(pairs),
        "model_outputs_per_test_world": "one response per model and case_id",
        "cached_response_count": len(cases) * len(rows),
        "pair_differences_by_model": rows,
    }, indent=2))


if __name__ == "__main__":
    main()
