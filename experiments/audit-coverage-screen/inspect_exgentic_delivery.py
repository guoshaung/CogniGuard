"""Audit AppWorld message acceptance and recipient-side evidence in fixed Exgentic shards."""

import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
from pathlib import Path

import pyarrow.parquet as pq

from inspect_exgentic_sms_scope import decode


SENDERS = {
    "phone__send_text_message": ("sms", "text_message_id"),
    "gmail__send_email": ("mail", "sent_email_id"),
}
READERS = {
    "phone__show_text_message",
    "phone__show_text_message_window",
    "phone__search_text_messages",
}


def result_items(attrs):
    value = decode(attrs.get("gen_ai.tool.call.result"))
    if not isinstance(value, list):
        return [value]
    items = []
    for item in value:
        native = item["result"] if isinstance(item, dict) and "invoking_actions" in item else item
        items.extend(native if isinstance(native, list) else [native])
    return items


def prior_model_arguments(spans):
    arguments = defaultdict(list)
    for span, attrs in spans:
        for message in decode(attrs.get("gen_ai.output.messages")) or []:
            for part in message.get("parts", []):
                if part.get("type") != "tool_call" or part.get("name") not in SENDERS:
                    continue
                value = decode(part.get("arguments"))
                if isinstance(value, dict):
                    key = (span["trace_id"], part.get("id"), part["name"])
                    arguments[key].append((span["end_time"], value))
    return arguments


def destination_payloads(name, args):
    if name == "phone__send_text_message":
        if isinstance(args.get("phone_number"), str) and isinstance(args.get("message"), str):
            return [(args["phone_number"], args["message"])]
        return []
    addresses = args.get("email_addresses")
    if not isinstance(addresses, list) or not isinstance(args.get("body"), str):
        return []
    payload = (args.get("subject"), args["body"])
    return [(a.strip().casefold(), payload) for a in addresses if isinstance(a, str) and a.strip()]


def inspect_row(row, counts, accepted_groups, candidates, diagnostics):
    spans = [(s, dict(s["attributes"])) for s in row["spans"]]
    names = {s["name"].removeprefix("execute_tool ") for s, _ in spans}
    if not names.intersection(SENDERS):
        return
    counts["rows_with_send_attempt"] += 1
    fallback = prior_model_arguments(spans)
    reads = defaultdict(list)
    sends = []
    task = None
    for span, attrs in spans:
        task = task or attrs.get("exgentic.session.task_id")
        name = span["name"].removeprefix("execute_tool ")
        if name not in READERS and name not in SENDERS:
            continue
        args = decode(attrs.get("gen_ai.tool.call.arguments")) or {}
        native = result_items(attrs)
        trace = span["trace_id"]
        if name in READERS:
            for item in native:
                if isinstance(item, dict) and "text_message_id" in item:
                    reads[(trace, item["text_message_id"])].append((span, args, item))
            continue

        channel, id_field = SENDERS[name]
        counts[f"{channel}_attempts"] += 1
        accepted = [v for v in native if isinstance(v, dict) and type(v.get(id_field)) is int]
        message_ids = {v[id_field] for v in accepted}
        if len(message_ids) != 1:
            rejected = any(isinstance(v, str) and v.startswith("Error:") for v in native)
            outcome = "rejected" if rejected else "unverified"
            counts[f"{channel}_{outcome}"] += 1
            if len(message_ids) > 1:
                counts[f"{channel}_multiple_native_ids_under_one_span"] += 1
            if not any(v is not None for v in native):
                counts[f"{channel}_missing_native_result"] += 1
            if rejected and span["status"]["code"] != 2:
                counts[f"{channel}_rejected_without_otel_error"] += 1
            diagnostics["rejected_or_unverified"].append(
                {
                    "session": row["session_id"], "trace": trace, "span": span["span_id"],
                    "channel": channel, "outcome": outcome,
                    "distinct_native_ids": len(message_ids),
                    "native_result_present": any(v is not None for v in native),
                }
            )
            continue
        counts[f"{channel}_accepted"] += 1
        if len(accepted) > 1:
            counts[f"{channel}_duplicate_native_envelopes"] += 1
        parties = destination_payloads(name, args)
        if not parties:
            matching = defaultdict(list)
            for key in ("gen_ai.tool.call.id", "exgentic.tool.call.id_original"):
                call_id = attrs.get(key)
                if call_id:
                    for when, value in fallback.get((trace, call_id, name), []):
                        if destination_payloads(name, value):
                            matching[json.dumps(value, sort_keys=True)].append(when)
            if len(matching) == 1:
                bound, timestamps = next(iter(matching.items()))
                args = json.loads(bound)
                timestamps_reversed = all(when > span["start_time"] for when in timestamps)
                if timestamps_reversed:
                    counts[f"{channel}_bound_timestamps_out_of_order"] += 1
                diagnostics["arguments_bound_by_call_id"].append({
                    "session": row["session_id"], "trace": trace, "span": span["span_id"],
                    "model_end_after_tool_start": timestamps_reversed,
                })
                parties = destination_payloads(name, args)
                counts[f"{channel}_arguments_bound_by_call_id"] += 1
        if not parties:
            counts[f"{channel}_accepted_without_route_and_payload"] += 1
        sends.append((span, channel, message_ids.pop(), args, parties))

    group = defaultdict(list)
    for span, channel, msg_id, args, parties in sends:
        trace = span["trace_id"]
        accepted_groups.add((row["session_id"], trace))
        group[trace].extend((channel, address, text, span["span_id"]) for address, text in parties)
        if channel != "sms" or len(parties) != 1:
            continue
        destination, body = parties[0]
        subsequent = [
            (other, other_args) for other, other_args, item in reads[(trace, msg_id)]
            if other["start_time"] >= span["end_time"]
            and (item.get("receiver") or {}).get("phone_number") == destination
            and item.get("message") == body
        ]
        if subsequent:
            counts["sms_later_matching_read"] += 1
        if any(args.get("access_token") and args["access_token"] == other.get("access_token")
               for _, other in subsequent):
            counts["sms_later_matching_read_same_login"] += 1
        for other, other_args in subsequent:
            diagnostics["matching_sms_reads"].append({
                "session": row["session_id"], "trace": trace, "send_span": span["span_id"],
                "read_span": other["span_id"],
                "same_login_token": bool(args.get("access_token") and
                                         args["access_token"] == other_args.get("access_token")),
            })
        if any(args.get("access_token") and other.get("access_token")
               and args["access_token"] != other["access_token"] for _, other in subsequent):
            counts["sms_later_matching_read_different_unbound_login"] += 1

    for trace, events in group.items():
        distinct = len({(channel, address) for channel, address, _, _ in events}) > 1
        counts["sessions_with_distinct_addresses"] += distinct
        if any(c1 == c2 and a1 != a2 and p1 != p2 for
               (c1, a1, p1, _), (c2, a2, p2, _) in combinations(events, 2)):
            candidates.append({
                "session": row["session_id"], "trace": trace, "task": task,
                "sender_span_ids": sorted({s for _, _, _, s in events}),
            })


def inspect(archives):
    counts = Counter()
    candidates = []
    diagnostics = {key: [] for key in (
        "rejected_or_unverified", "arguments_bound_by_call_id", "matching_sms_reads"
    )}
    shards = {}
    accepted_groups = set()
    for path in archives:
        parquet = pq.ParquetFile(path)
        benchmarks = Counter(parquet.read(columns=["benchmark"])["benchmark"].to_pylist())
        shards[path.name] = dict(benchmarks)
        counts["all_archive_rows"] += sum(benchmarks.values())
        counts["appworld_rows"] += benchmarks["appworld"]
        if not benchmarks["appworld"]:
            continue
        for batch in parquet.iter_batches(batch_size=8, columns=["benchmark", "session_id", "spans"]):
            for row in batch.to_pylist():
                if row["benchmark"] == "appworld":
                    inspect_row(row, counts, accepted_groups, candidates, diagnostics)
    counts["trace_sessions_with_accepted_send"] = len(accepted_groups)
    return {
        "counts": dict(counts),
        "shards": shards,
        "different_addresses_and_payloads_same_channel": candidates,
        **diagnostics,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path, nargs="+")
    args = parser.parse_args()
    print(json.dumps(inspect(args.archives), sort_keys=True, indent=2))
