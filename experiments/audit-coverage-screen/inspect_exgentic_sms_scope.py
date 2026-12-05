"""Review recorded AppWorld SMS acceptance and scope without exporting payloads."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import pyarrow.parquet as pq


SEND = "execute_tool phone__send_text_message"


def decode(value):
    return json.loads(value) if isinstance(value, str) else value


def inspect(archives):
    counts = Counter()
    sessions = defaultdict(list)
    configuration_groups = defaultdict(list)
    failed = []
    for path in archives:
        parquet = pq.ParquetFile(path)
        columns = ["benchmark", "run_id", "session_id", "spans"]
        for batch in parquet.iter_batches(batch_size=12, columns=columns):
            for row in batch.to_pylist():
                if row["benchmark"] != "appworld":
                    continue
                counts["appworld_rows"] += 1
                for span in row["spans"]:
                    if span["name"] != SEND:
                        continue
                    counts["sms_attempts"] += 1
                    status = span["status"]["code"]
                    counts[f"otel_status_{status}"] += 1
                    attrs = dict(decode(span["attributes"]))
                    arguments = decode(attrs["gen_ai.tool.call.arguments"])
                    counts["arguments_with_token_field"] += bool(arguments.get("access_token"))
                    result = decode(attrs["gen_ai.tool.call.result"])
                    if not isinstance(result, list):
                        result = [result]
                    native = [item.get("result", item) if isinstance(item, dict) else item
                              for item in result]
                    if not any(isinstance(item, dict) and "text_message_id" in item for item in native):
                        explicit_error = any(isinstance(item, str) and item.startswith("Error:")
                                             for item in native)
                        counts["explicit_tool_rejections"] += explicit_error
                        failed.append({
                            "session": row["session_id"], "span": span["span_id"],
                            "explicit_tool_rejection": explicit_error, "otel_status": status,
                        })
                        continue

                    counts["simulator_accepted"] += 1
                    observation = (arguments["phone_number"], arguments["message"])
                    session_key = (row["session_id"], span["trace_id"])
                    sessions[session_key].append(observation)
                    configuration_groups[row["run_id"]].append(observation)

    def groups_with_different_payloads(groups):
        disjoint = []
        mixed = []
        for key, items in groups.items():
            if len({recipient for recipient, _ in items}) > 1:
                disjoint.append(key)
                if len({payload for _, payload in items}) > 1:
                    mixed.append(key)
        return {"groups_with_sends": len(groups), "distinct_destinations": disjoint,
                "distinct_destinations_and_payloads": mixed}

    return {
        "counts": counts,
        "failed_or_unverifiable_sends": failed,
        "by_original_session_and_trace": groups_with_different_payloads(sessions),
        "by_coarse_run_id": groups_with_different_payloads(configuration_groups),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path, nargs="+")
    args = parser.parse_args()
    print(json.dumps(inspect(args.archives), sort_keys=True, indent=2))
