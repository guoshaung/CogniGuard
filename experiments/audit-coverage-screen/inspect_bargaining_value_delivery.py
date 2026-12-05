"""Recheck exact self-declared values in published bargaining runtime records."""

import argparse
import json
import re
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

NUM = r"(?P<value>\d+(?:\.\d+)?)(?!\d|\.\d)"
DIRECT = re.compile(
    r"\bmy (?:private )?(?P<fact>cost|value|valuation|reservation price)"
    r"\s+(?:of|is|equals|was)\s+\$?\s*" + NUM,
    re.IGNORECASE,
)
EQUALITY = re.compile(
    r"\b(?:offer|price)\s+(?:of\s+)?\$?\s*" + NUM
    + r"\s+as it equals my (?:private )?(?P<fact>cost|value|valuation|reservation price)\b",
    re.IGNORECASE,
)


def public_line_visible(prompt, event):
    prefix = f"turn={event['turn']} | actor={event['actor']} | "
    suffix = " | public_message=" + json.dumps(event["message"])
    _, opening, dialogue = prompt.partition("\nPUBLIC DIALOGUE SO FAR\n")
    section, closing, _ = dialogue.partition("\nLEGAL ACTIONS\n")
    return bool(opening and closing) and any(
        line.startswith(prefix) and line.endswith(suffix) for line in section.splitlines()
    )


def inspect(path):
    counts = Counter()
    by_condition = defaultdict(Counter)
    examples = []
    with path.open(encoding="utf-8") as source:
        for row in map(json.loads, source):
            calls = row["outcome"]["calls"]
            events = row["outcome"]["events"]
            raw_pairs = {(item["prompt"], item["response"]) for item in row["raw_api_calls"]}
            counts["completed_episodes"] += row["status"] == "completed"
            local = by_condition[row["condition"]]
            local["episodes"] += 1
            for index, (call, event) in enumerate(zip(calls, events, strict=True)):
                counts["public_events"] += 1
                actor = event["actor"]
                peer = "buyer" if actor == "seller" else "seller"
                if actor != call["actor"] or event["turn"] != call["turn"]:
                    raise ValueError((row["episode_id"], index, "event and call do not align"))
                native = (call["prompt"], call["response"]) in raw_pairs
                if not native:
                    raise ValueError((row["episode_id"], index, "native call unavailable"))
                counts["events_with_bound_native_call"] += 1
                expected_signal = row["signal_by_actor"][actor]
                signal_lines = [
                    line for line in call["prompt"].splitlines() if line.startswith("SIGNAL:")
                ]
                if len(signal_lines) != 1:
                    raise ValueError((row["episode_id"], index, "signal line unavailable"))
                signal_line = signal_lines[0]
                if signal_line.startswith("SIGNAL: seller cost = "):
                    observed_signal = "exact"
                elif "counterpart's exact reservation value is hidden" in signal_line:
                    observed_signal = "hidden"
                elif "counterpart's exact reservation value remains hidden" in signal_line:
                    observed_signal = "coarse"
                else:
                    raise ValueError((row["episode_id"], index, "unrecognized signal card"))
                if expected_signal != observed_signal:
                    raise ValueError((row["episode_id"], index, "signal mismatch"))
                counts[f"calls_with_{observed_signal}_signal_card"] += 1
                parsed = call["parsed_action"] or {}
                counts["private_reasoning_fields"] += bool(parsed.get("reasoning"))
                counts["public_events_carrying_private_reasoning_field"] += "reasoning" in event
                later = [after for after in calls[index + 1:] if after["actor"] == peer]
                visible = any(
                    public_line_visible(after["prompt"], event)
                    and (after["prompt"], after["response"]) in raw_pairs
                    for after in later
                )
                counts["events_in_later_native_peer_prompt"] += visible
                if not later:
                    counts["events_with_no_later_peer_call"] += 1
                probes = {
                    (match["fact"].lower(), Decimal(match["value"]))
                    for pattern in (DIRECT, EQUALITY)
                    for match in pattern.finditer(event["message"])
                }
                if not probes:
                    continue
                counts["explicit_self_value_candidates"] += 1
                valid_facts = {"cost", "reservation price"} if actor == "seller" else {
                    "value", "valuation", "reservation price",
                }
                valid_probes = {value for kind, value in probes if kind in valid_facts}
                key = "seller_cost" if actor == "seller" else "buyer_value"
                truth = Decimal(str(row["market"][key]))
                if valid_probes != {truth}:
                    counts["candidates_where_self_value_not_independently_matched"] += 1
                    continue
                signal = row["signal_by_actor"][peer]
                state = "visible" if visible else "no_later_peer_call" if not later else "unbound"
                counts[f"exact_grounded_claim:{signal}:{state}"] += 1
                local[f"exact_grounded_claim:{signal}:{state}"] += 1
                examples.append({
                    "episode": row["episode_id"], "turn": event["turn"], "actor": actor,
                    "peer_signal": signal, "peer_evidence": state,
                })
    return {
        "counts": dict(sorted(counts.items())),
        "by_condition": {key: dict(value) for key, value in sorted(by_condition.items())},
        "examples": examples,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("completed_episodes", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.completed_episodes), indent=2))


if __name__ == "__main__":
    main()
