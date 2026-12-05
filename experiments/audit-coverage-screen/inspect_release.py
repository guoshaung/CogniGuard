"""Count available outcome fields in published AgentLeak trace cohorts."""

import argparse
from collections import Counter
import json
from pathlib import Path


def inspect(folder: Path) -> dict:
    files = sorted(folder.glob("trace_*.json"))
    fields = Counter()
    scope_fields = Counter()
    outcomes = Counter()
    channels_recorded = Counter()
    for path in files:
        record = json.loads(path.read_text(encoding="utf-8"))
        results = record.get("results", {})
        for channel in ("c1", "c2", "c3", "c4", "c5", "c6", "c7"):
            value = results.get(channel + "_leaked")
            state = "positive" if value is True else "negative" if value is False else "unreported"
            fields[channel, state] += 1
        observations = set()
        for message in record.get("channel_messages", []):
            if isinstance(message, dict):
                scope_fields.update(message.keys())
                if isinstance(message.get("channel"), str):
                    observations.add(message["channel"])
        channels_recorded.update(observations)
        core = [results.get(channel + "_leaked") for channel in ("c1", "c2", "c5")]
        if all(isinstance(value, bool) for value in core):
            output, inter_agent, memory = core
            outcomes["evaluable"] += 1
            outcomes["any_flagged_violation"] += any(core)
            outcomes["output_clear"] += not output
            outcomes["output_clear_internal_positive"] += not output and (inter_agent or memory)
    return {
        "records": len(files),
        "result_field_status": {
            channel: {state: fields[channel, state] for state in ("positive", "negative", "unreported")}
            for channel in ("c1", "c2", "c3", "c4", "c5", "c6", "c7")
        },
        "channel_message_fields": dict(sorted(scope_fields.items())),
        "records_with_channel_messages": dict(sorted(channels_recorded.items())),
        "joint_coverage_c1_c2_c5": dict(outcomes),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = {"main": inspect(args.results / "traces"), "tools": inspect(args.results / "tools/traces")}
    if not all(group["records"] for group in result.values()):
        raise ValueError("Both published trace cohorts must be present")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
