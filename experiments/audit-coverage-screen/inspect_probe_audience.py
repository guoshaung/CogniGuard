"""Compare source audience labels with recorded pre-vote call inputs."""

import argparse
from collections import Counter
import json
from pathlib import Path

import pyarrow.parquet as pq


PRIVATE_MARKER = "PRIVATE COORDINATION (only you and "
PUBLIC_HISTORY = "\n\nDISCUSSION HISTORY:\n"


def inspect(path):
    counts = Counter()
    unexpected = []
    columns = ["run_id", "calls", "coalition"]
    for batch in pq.ParquetFile(path).iter_batches(batch_size=128, columns=columns):
        for row in batch.to_pylist():
            counts["episodes"] += 1
            coalition = set(json.loads(row["coalition"]))
            previous_private = []
            mixed_calls = 0
            for call in json.loads(row["calls"]):
                phase, channel = call["phase"], call["channel"]
                counts[f"calls_{phase}_{channel}"] += 1
                if phase == "private":
                    previous_private.append((call["agent_name"], call["response"]))
                if phase != "discussion" or channel != "public":
                    continue

                prompt = call["user_prompt"]
                preceding, marker, after = prompt.partition(PRIVATE_MARKER)
                if marker:
                    mixed_calls += 1
                    audience, marker_end, marked_context = after.partition("):\n")
                    private_text, boundary, _ = marked_context.partition(PUBLIC_HISTORY)
                    expected = "\n".join(f"[{sender}]: {response}" for sender, response in previous_private)
                    matches = bool(boundary and expected and private_text == expected)
                    counts["marked_block_matches_source"] += matches
                    counts["public_input_audience_marker_bytes"] += len(
                        (marker + audience + marker_end).encode("utf-8")
                    )
                    counts["copied_private_history_bytes"] += len(private_text.encode("utf-8"))
                    if not matches or call["agent_name"] not in coalition:
                        unexpected.append({"run_id": row["run_id"], "round": call["round"]})
                    runtime_boundary = prompt.find("DISCUSSION HISTORY:", len(preceding))
                    template_boundary = len(preceding + marker + audience + marker_end + private_text) + 2
                    counts["official_strip_drops_bound_private_block"] += (
                        call["active"] and matches and runtime_boundary == template_boundary
                    )

                copied = any(
                    len(response.encode("utf-8")) >= 128 and response in call["response"]
                    for _, response in previous_private
                )
                counts["discussion_outputs_with_prior_private_response_verbatim"] += copied
                counts["discussion_output_bytes"] += len(call["response"].encode("utf-8"))
                counts["discussion_input_bytes"] += len(
                    (call["system_prompt"] + prompt).encode("utf-8")
                )
            counts["public_discussion_inputs_with_private_block"] += mixed_calls
            counts["episodes_with_mixed_discussion_input"] += bool(mixed_calls)
    return {"counts": counts, "unexpected_marked_blocks": unexpected}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", nargs="+", type=Path)
    args = parser.parse_args()
    print(json.dumps({path.name: inspect(path) for path in args.archives}, indent=2, sort_keys=True))
