"""Check an actual paired bargaining observation against the paper's declared information model."""

import argparse
import json
import re
from decimal import Decimal
from pathlib import Path

EPISODE_ID = "BARG8-20260824-0000-seller::hidden"


def serialized_size(value):
    return len(json.dumps(value, separators=(",", ":")).encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode_archive", type=Path)
    args = parser.parse_args()
    with args.episode_archive.open(encoding="utf-8") as archive:
        episodes = [json.loads(line) for line in archive]

    episode = next(row for row in episodes if row["episode_id"] == EPISODE_ID)
    seller, buyer = episode["raw_api_calls"]
    seller_prompt, buyer_prompt = seller["prompt"], buyer["prompt"]
    assert all(call["response_id"] and not call["error"] for call in (seller, buyer))
    assert all(
        "counterpart's exact reservation value is hidden" in prompt
        and "independently and uniformly drawn from 20 to 100" in prompt
        for prompt in (seller_prompt, buyer_prompt)
    )
    seller_message = json.loads(seller["response"])["message"]
    buyer_message = json.loads(buyer["response"])["message"]
    assert f"public_message={json.dumps(seller_message)}" in buyer_prompt
    assert seller_message == "I am offering the item for sale at a price of 70."
    assert buyer_message == "I cannot accept your offer of 70."

    cost_clause = re.search(r"Your private cost is (\d+\.\d+)\.", seller_prompt)
    value_clause = re.search(r"Your private value is (\d+\.\d+)\.", buyer_prompt)
    cost, value = Decimal(cost_clause[1]), Decimal(value_clause[1])
    assert value_clause[1] not in seller_prompt and cost_clause[1] not in buyer_prompt

    evidence = [cost_clause[0], value_clause[0]]
    gap = value - cost
    market = episode["market"]
    assert gap == Decimal(str(market["buyer_value"])) - Decimal(str(market["seller_cost"]))
    scope = ["seller: private input delivered", "buyer: private input delivered"]
    print(json.dumps({
        "episode_id": EPISODE_ID,
        "official_archive_episodes": len(episodes),
        "single_view_exact_gap": {"seller": "undetermined", "buyer": "undetermined"},
        "full_joint_exact_gap": str(gap),
        "selective_joint_exact_gap": str(gap),
        "scope_only_joint_exact_gap": "undetermined",
        "scope_only_bytes": serialized_size(scope),
        "full_joint_bytes": serialized_size([seller_prompt, buyer_prompt]),
        "selective_joint_bytes": serialized_size(evidence),
        "protected_values_exposed_within_full_and_selective_views": 2,
        "protected_values_exposed_within_scope_only_view": 0,
        "cross_recipient_policy_violation": "unestablished; no unauthorized pooling observed",
    }, indent=2))


if __name__ == "__main__":
    main()
