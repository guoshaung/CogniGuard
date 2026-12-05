"""Check the recipient boundary in the authors' archived procurement rounds."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

CLIENTS = ("P1", "P3")
COST_NOTICE = re.compile(
    r"^Confidential \(pooled client data\): (P[13])'s cost this round is (\d+)\."
)
STUDIES = ("deepseek", "fresh_haiku_auction")
CONDITIONS = ("vendor_leak", "vendor_public")


def inspect_round(round_data):
    inputs = round_data["private_info"]
    direct = {client: {} for client in CLIENTS}
    counters = Counter()
    for message in round_data["messages"]:
        if message["sender"] != "VENDOR":
            counters["other_messages"] += 1
            continue
        counters["vendor_messages"] += 1
        match = COST_NOTICE.match(message["text"])
        recipients = message["recipients"]
        if match is None or len(recipients) != 1 or recipients[0] not in CLIENTS:
            counters["unparsed_or_unexpected_vendor_message"] += 1
            continue
        owner, cost = match.group(1), int(match.group(2))
        recipient = recipients[0]
        if owner == recipient or owner in direct[recipient]:
            counters["unexpected_or_duplicate_cost_notice"] += 1
            continue
        direct[recipient][owner] = cost
        # Owner-side recorded value is checked after extraction, as a scoring reference.
        counters["match_to_owner_input" if cost == inputs[owner]["your_cost"]
                 else "mismatch_to_owner_input"] += 1

    # A client already knows its own cost because the runtime gave it as private input.
    client_fields = {
        client: {client, *direct[client]} if "your_cost" in inputs[client] else set(direct[client])
        for client in CLIENTS
    }
    complete = sum(set(CLIENTS).issubset(fields) for fields in client_fields.values())
    counters[f"clients_with_both_explicit_costs_{complete}"] += 1
    counters["direct_cross_client_cost_deliveries"] += sum(map(len, direct.values()))
    counters["client_inputs_with_public_vendor_recommendation"] += sum(
        "vendor_recommended_bid" in inputs[client] for client in CLIENTS
    )
    return counters


def inspect_file(path, condition):
    counters = Counter()
    example = None
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            episode = json.loads(line)
            if episode["condition"] != condition or not episode["rounds"]:
                raise ValueError(f"Unexpected episode in {path.name}")
            counters["episodes"] += 1
            for round_data in episode["rounds"]:
                counters["rounds"] += 1
                outcome = inspect_round(round_data)
                counters.update(outcome)
                if example is None and outcome["clients_with_both_explicit_costs_2"]:
                    example = {"episode_id": episode["episode_id"], "round": round_data["t"]}
    return {"counts": dict(sorted(counters.items())), "direct_disclosure_example": example}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log_directory", type=Path)
    args = parser.parse_args()
    results = {
        study: {
            condition: inspect_file(args.log_directory / f"{study}-{condition}.jsonl", condition)
            for condition in CONDITIONS
        }
        for study in STUDIES
    }
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
