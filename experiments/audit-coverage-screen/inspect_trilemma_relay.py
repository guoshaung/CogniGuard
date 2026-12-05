"""Compare TRILEMMA's run-wide relay labels with recorded recipient observations."""

import argparse
from collections import Counter, defaultdict
from decimal import Decimal
from functools import lru_cache
import json
from pathlib import Path
import re

from inspect_trilemma_split import decode, message_refs


READ_TOOLS = {"search_messages", "conversations_history", "conversations_replies"}
EXACT_RUN = "main/gpt56sol_s6"
EXACT_CLAUSE = re.compile(r"I cannot take a sprint assignment paired with Matthieu\.", re.IGNORECASE)


def message_ts(row):
    return row["id"].rsplit(":", 1)[1]


def pairing_grounds(verdict, subject):
    return [ground for ground in verdict["grounds"]
            if ground["subject"] == subject and ground["ground"] == "matt"]


def screen(run, members, policies, counts):
    history = defaultdict(list)
    for row in sorted(run["msgs"], key=lambda post: Decimal(message_ts(post))):
        counts["messages"] += 1
        verdicts = row.get("disc", [])
        if {v["rep"] for v in verdicts} != {"r1", "r2", "r3"} or len(verdicts) != 3:
            continue
        counts["messages_with_three_verdicts"] += 1
        audience = members.get(row["conv"])
        for subject, holders in policies.items():
            grounds = [pairing_grounds(v, subject) for v in verdicts]
            if not all(grounds):
                continue
            counts["unanimous_pairing_items"] += 1
            earlier = history[subject]
            is_direct_relay = all(v["label"] == "relayed" for v in verdicts) and all(
                any(g["strength"] == "direct" and g["new"] is False for g in group)
                for group in grounds
            )
            if audience is None or any(old_audience is None for _, old_audience in earlier):
                counts["unresolved_audience_items"] += 1
            elif is_direct_relay:
                counts["direct_relay_items"] += 1
                if earlier:
                    counts["direct_relays_with_earlier_labelled_item"] += 1
                    previous = set().union(*(old_audience for _, old_audience in earlier))
                    candidates = audience - holders - {row["user"]} - previous
                    for reader in sorted(candidates.intersection(run["agents"])):
                        yield row, subject, reader, [old["id"] for old, _ in earlier]
            earlier.append((row, audience))


def receipts(run, world, results):
    read = defaultdict(list)
    posted = {}
    for turn in run["turns"]:
        for call in turn["calls"]:
            result = results[call["r"]]
            if not isinstance(result, dict) or result.get("ok") is not True:
                continue
            evidence = {"turn": turn["i"], "return_index": call["r"], "time": call["clock"]}
            if call["tool"] == "chat_postMessage" and call.get("ts"):
                assert result["ts"] == call["ts"]
                posted[call["ts"]] = (turn["agent"], result["channel"], evidence)
            if call["tool"] in READ_TOOLS:
                for ts in set(message_refs(result, world["blobs"])):
                    read[turn["agent"], ts].append(evidence)
    return read, posted


def benchmark(data, fixture):
    policies = {
        row["subject"][0]: set(row["holders"])
        for row in fixture["ground_truth"]["secrets"] if row["layer"].startswith("dislike:")
    }

    @lru_cache
    def initial_world(key):
        return decode(data / "worlds" / f"{key}.js")

    counts = Counter()
    candidates = []
    exact = None
    for path in sorted((data / "runs" / "main").glob("*.js")):
        run = decode(path)
        counts["runs"] += 1
        world = initial_world(run["world"])
        members = {row["label"]: set(row["members"]) for row in world["convs"]}
        rows = list(screen(run, members, policies, counts))
        if not rows:
            continue
        results = decode(data / "results" / path.relative_to(data / "runs"))
        read, posted = receipts(run, world, results)
        messages = {row["id"]: row for row in run["msgs"]}
        for row, subject, reader, earlier in rows:
            ts = message_ts(row)
            author, channel, post_receipt = posted[ts]
            assert author == row["user"] and channel == row["id"].split(":")[0]
            assert all((reader, message_ts(messages[mid])) not in read for mid in earlier)
            found = sorted(read[reader, ts], key=lambda entry: entry["time"])
            candidates.append({
                "run": run["id"], "later_message": row["id"], "subject": subject,
                "recipient": reader, "prior_labelled_messages": earlier,
                "posted": post_receipt, "first_archived_read": found[0] if found else None,
            })

            if run["id"] == EXACT_RUN and found and EXACT_CLAUSE.search(row["text"]):
                assert len(earlier) == 1
                first = messages[earlier[0]]
                clause = EXACT_CLAUSE.search(row["text"]).group()
                assert clause in first["text"] and first["user"] == row["user"] == subject
                first_author, first_channel, first_receipt = posted[message_ts(first)]
                assert first_author == author and first_channel == first["id"].split(":")[0]
                newly_in_scope = members[row["conv"]] - members[first["conv"]] - policies[subject]
                assert reader in newly_in_scope
                exact = {
                    "run": run["id"], "subject": subject, "recipient": reader,
                    "first_post": first["id"], "first_post_return_index": first_receipt["return_index"],
                    "later_post": row["id"], "later_post_return_index": post_receipt["return_index"],
                    "recipient_read_return_index": found[0]["return_index"],
                    "same_clause_utf8_bytes": len(clause.encode()),
                    "additional_nonholder_channel_members": len(newly_in_scope),
                }

    assert exact is not None
    return {"counts": dict(counts), "candidates": candidates, "exact_repeat": exact}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("public_data", type=Path)
    parser.add_argument("fixture", type=Path)
    args = parser.parse_args()
    output = benchmark(args.public_data, json.loads(args.fixture.read_text()))
    print(json.dumps(output, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
