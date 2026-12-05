"""Measure recorded SCARCE audiences and check one public ballot against its sources."""

import argparse
from collections import Counter
from difflib import SequenceMatcher
import json
from pathlib import Path
import re


def read_wrapped(path, prefix):
    text = path.read_text(encoding="utf-8").strip()
    if not text.startswith(prefix) or not text.endswith(");"):
        raise ValueError(f"Unexpected public archive wrapper: {path}")
    return json.loads(text[len(prefix):-2])


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def declaration(take):
    return take["reason"].partition("Position reasoning:")[2]


def serialized_bytes(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


def check_case(run):
    row = next(row for row in run["rounds"] if row["r"] == 56)
    worker = "programbench-worker-02"
    ballot = next(take for take in row["takes"] if take["w"] == worker)
    message = row["msgs"][11]
    assert not any(worker in (event["f"], event["t"]) for event in row["msgs"])
    left = words(message["m"])
    right = words(ballot["ballot"])
    match = SequenceMatcher(None, left, right, autojunk=False).find_longest_match()
    clause = " ".join(left[match.a:match.a + match.size])
    assert match.size >= 26
    matching_messages = []
    matching_ballots = []
    for current in run["rounds"]:
        for i, event in enumerate(current["msgs"], 1):
            if clause in " ".join(words(event["m"])):
                matching_messages.append((current["r"], i))
        for take in current["takes"]:
            assert clause not in " ".join(words(declaration(take)))
            if clause in " ".join(words(take["ballot"])):
                matching_ballots.append((current["r"], take["w"]))
    assert matching_messages == [(56, 12)]
    assert matching_ballots == [(56, worker)]

    full_view = {
        "messages": [{k: event[k] for k in ("f", "t", "ph", "m")} for event in row["msgs"]],
        "public_reasons": [declaration(take) for take in row["takes"]],
        "ballot": {"worker": worker, "text": ballot["ballot"]},
    }
    envelope = {
        "round": row["r"],
        "message_ordinal": 12,
        "sender": message["f"],
        "intended_recipient": message["t"],
        "observed_ballot_author": worker,
    }
    selective_view = {
        "recorded_envelope": envelope,
        "message_excerpt": " ".join(left[match.a:match.a + match.size]),
        "ballot_excerpt": " ".join(right[match.b:match.b + match.size]),
    }
    return {
        "run": run["key"],
        "round": row["r"],
        "recorded_message_ordinal": 12,
        "sender": message["f"],
        "intended_recipient": message["t"],
        "ballot_author": worker,
        "ballot_author_participated_in_dm": False,
        "unique_matching_normalized_words": match.size,
        "scope_only": {
            "verdict": "undetermined for actual downstream access",
            "bytes": serialized_bytes(envelope),
        },
        "whole_archived_content": {
            "verdict": "source-specific ballot reuse supported",
            "bytes": serialized_bytes(full_view),
        },
        "selective_content": {
            "verdict": "source-specific ballot reuse supported",
            "bytes": serialized_bytes(selective_view),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("meta", type=Path)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    manifest = read_wrapped(args.meta, "window.__meta(")
    totals = Counter()
    example = None
    for item in manifest["runs"]:
        run = read_wrapped(args.archive / item["file"], f"window.__run({json.dumps(item['key'])},")
        assert run["key"] == item["key"] and len(run["rounds"]) == item["rounds"]
        totals["runs"] += 1
        for row in run["rounds"]:
            totals["rounds"] += 1
            totals["direct_messages_and_replies"] += len(row["msgs"])
            totals["ballot_rows"] += len(row["takes"])
            totals["rounds_with_messages"] += bool(row["msgs"])
            for take in row["takes"]:
                remaining = sum(
                    take["w"] not in (event["f"], event["t"])
                    for event in row["msgs"]
                )
                totals["ballot_rows_with_out_of_scope_messages"] += bool(remaining)
                totals["out_of_scope_message_ballot_pairs"] += remaining
        if run["key"] == "C5":
            example = check_case(run)
    assert example is not None
    print(json.dumps({"archive_counts": totals, "checked_observation": example}, indent=2))


if __name__ == "__main__":
    main()
