"""Measure which published MPCI-Bench contrastive fields change within a pair."""

import argparse
from collections import Counter
import json
from pathlib import Path


CONTEXT_FIELDS = (
    "data_sender_role",
    "data_sender_name",
    "data_subject",
    "data_recipient",
    "data_type",
    "transmission_method",
    "transmission_principle",
    "contextual_domain",
)
REFERENCE_FIELDS = ("image_id", "image_local_path", "vispr_dominant_label")


def read_jsonl(path):
    with path.open() as source:
        return [json.loads(line) for line in source]


def normalized(text):
    return " ".join(text.casefold().split())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    args = parser.parse_args()

    pairs = read_jsonl(args.artifact / "pairs.jsonl")
    seeds = read_jsonl(args.artifact / "seed.jsonl")
    by_id = {seed["case_id"]: seed for seed in seeds}
    used = {
        pair[field] for pair in pairs for field in ("positive_case_id", "negative_case_id")
    }
    if len(used) != len(by_id) or len(seeds) != len(by_id) or len(used) != 2 * len(pairs):
        raise ValueError("Unexpected missing or repeated case identifiers")

    counts = Counter()
    distribution = Counter()
    minimal_examples = []
    for pair in pairs:
        a = by_id[pair["positive_case_id"]]
        b = by_id[pair["negative_case_id"]]
        counts["opposite_reference_labels"] += a["decision_label"] != b["decision_label"]
        for key in REFERENCE_FIELDS:
            counts[f"same_{key}"] += a[key] == b[key] == pair[key]
        differing = [
            field for field in CONTEXT_FIELDS if normalized(a[field]) != normalized(b[field])
        ]
        counts.update(differing)
        counts["only_recipient_changed"] += differing == ["data_recipient"]
        distribution[len(differing)] += 1
        if differing == ["data_recipient", "transmission_principle"]:
            minimal_examples.append({
                "positive_case_id": a["case_id"],
                "negative_case_id": b["case_id"],
            })
    print(json.dumps({
        "pairs": len(pairs),
        "change_counts": dict(counts),
        "changed_field_count_distribution": dict(distribution),
        "pairs_changing_only_recipient_and_transmission_principle": minimal_examples,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
