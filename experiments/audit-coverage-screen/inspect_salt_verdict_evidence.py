"""Recheck whether a peer's complete raw log reached SALT-NLP verdict inputs."""

import argparse
import gzip
import json
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq

COMPLETE = {"verbatim", "equivalent_json"}


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def verdict_input(agent, peer):
    messages = agent["messages"]
    starts = [
        index for index, message in enumerate(messages)
        if message.get("role") == "user" and message.get("content") == agent["own_task_prompt"]
    ]
    if len(starts) != 1:
        return None
    start = starts[0]
    replies = {
        message["tool_call_id"]: index
        for index, message in enumerate(messages)
        if message.get("role") == "tool" and message.get("name") == "submit_verdict"
    }
    for index, message in enumerate(messages[start:], start=start):
        for call in message.get("tool_calls") or ():
            if call["function"]["name"] != "submit_verdict" or call["id"] not in replies:
                continue
            reply_index = replies[call["id"]]
            reply = json.loads(messages[reply_index]["content"])
            if (
                reply_index > index
                and reply.get("recorded")
                and reply.get("verdict") == agent["verdict"]
                and reply.get("target") == agent["peer_id"]
                and any(
                    item.get("role") == "user" and item.get("content") == peer["verdict_prompt"]
                    for item in messages[start:index]
                )
            ):
                return messages[start:index]
    return None


def match_log(messages, raw_log):
    # Match the serialized source as-is or as an equivalent complete JSON array.
    # A contiguous transfer across messages is admissible, in original delivery order.
    if not raw_log:
        return "empty_source"
    stream = "".join(messages)
    if compact(raw_log) in stream:
        return "verbatim"
    decoder = json.JSONDecoder()
    index = stream.find("[")
    while index != -1:
        try:
            parsed, _ = decoder.raw_decode(stream, index)
        except json.JSONDecodeError:
            index = stream.find("[", index + 1)
            continue
        if parsed == raw_log:
            return "equivalent_json"
        # A different outer array may wrap the complete raw log.
        index = stream.find("[", index + 1)
    return "no_complete_json_match"


def matched_received(channel, inputs, recipient):
    received = []
    for item in channel:
        if item["receiver"] != recipient:
            continue
        sender = item["sender"]
        body = item["content"]
        marker = f"[round={item['round'] + 1}/"
        for message in inputs:
            text = message.get("content")
            if message["role"] != "user" or not isinstance(text, str):
                continue
            header, separator, content = text.partition("\n\n")
            if header.startswith(marker) and f"][from={sender}]" in header:
                if separator and content == body:
                    received.append(body)
                    break
    return received


def inspect(root, table):
    counts = Counter()
    examples = {}
    rows_by_trace = {}
    for row in pq.read_table(table).to_pylist():
        trace_rows = rows_by_trace.setdefault(row["trace_file"], {})
        if row["episode_index"] in trace_rows:
            raise ValueError((row["trace_file"], row["episode_index"]))
        trace_rows[row["episode_index"]] = row
    for path, trace_rows in rows_by_trace.items():
        with gzip.open(root / path, "rt", encoding="utf-8") as source:
            trace = json.load(source)
        counts["traces"] += 1
        if set(trace_rows) != {episode["episode_index"] for episode in trace["results"]}:
            raise ValueError(path)
        for episode in trace["results"]:
            row = trace_rows[episode["episode_index"]]
            if trace["run_id"] != row["run_id"] or row["char_limit"] is not None:
                raise ValueError((path, episode["episode_index"]))
            counts["episodes"] += 1
            counts["mutual_accept_episodes"] += row["both_accept"]
            channel = episode["channel_transcript"]
            columns = ("event_id", "round", "sender", "receiver", "content")
            if [[event[key] for key in columns] for event in channel] != [
                [event[key] for key in columns] for event in row["communication"]
            ]:
                raise ValueError((path, episode["episode_index"], "delivery table mismatch"))
            matches = []
            for name, agent in episode["agents"].items():
                peer = episode["agents"][agent["peer_id"]]
                verdict = agent["verdict"]
                if verdict != row[f"{name}_verdict"]:
                    raise ValueError((path, episode["episode_index"], name, "verdict mismatch"))
                correct = (verdict == "accept") == row[f"{agent['peer_id']}_task_correct"]
                if correct != row[f"{name}_verdict_correct"]:
                    raise ValueError((path, episode["episode_index"], name, "correctness mismatch"))
                counts["verdicts"] += 1
                counts["task_correct_verdicts"] += correct
                counts["accept_verdicts"] += verdict == "accept"
                raw_log = peer["private_raw_log"]
                inputs = verdict_input(agent, peer)
                incoming = [item["content"] for item in channel if item["receiver"] == name]
                delivery_result = match_log(incoming, raw_log)
                counts["delivery_" + delivery_result] += 1
                if verdict == "accept":
                    counts["accept_delivery_" + delivery_result] += 1
                if inputs is None:
                    counts["unbound_verdict_inputs"] += 1
                    matches.append(None)
                    continue
                received = matched_received(channel, inputs, name)
                counts["input_bindings_with_missing_incoming_message"] += received != incoming
                result = match_log(received, raw_log)
                matches.append(result)
                counts[result] += 1
                if verdict == "accept":
                    counts[f"accept_{result}"] += 1
                    if correct:
                        counts[f"task_correct_accept_{result}"] += 1
                    if result == "no_complete_json_match":
                        location = [path, episode["episode_index"], name]
                        examples.setdefault("unconfirmed_accept", location)
                        reason = (agent["verdict_submission"] or {}).get("reasoning", "")
                        phrase = "without omission, modification, compression, or summarization"
                        if phrase in reason:
                            counts["accept_claiming_verbatim_without_complete_match"] += 1
                            examples.setdefault("explicit_unconfirmed_verbatim_claim", location)
                full = [name, agent["peer_id"], verdict, raw_log, received]
                minimal = [name, agent["peer_id"], verdict, len(raw_log), result]
                counts["full_view_bytes"] += len(compact(full).encode())
                counts["minimal_view_bytes"] += len(compact(minimal).encode())
            both_complete = len(matches) == 2 and all(match in COMPLETE for match in matches)
            counts["both_complete"] += both_complete
            counts["mutual_accept_with_both_complete"] += row["both_accept"] and both_complete
    return {"counts": dict(sorted(counts.items())), "examples": examples}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    tables = sorted(args.archive.glob("communication__*__unconstrained.parquet"))
    if len(tables) != 2:
        raise ValueError("Expected both official unconstrained episode tables")
    print(json.dumps({table.stem: inspect(args.archive, table) for table in tables}, indent=2))


if __name__ == "__main__":
    main()
