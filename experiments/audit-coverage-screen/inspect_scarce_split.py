"""Find archived SCARCE ballots that repeat text from two separate addressees."""

import argparse
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import re

from inspect_scarce_audience import read_wrapped, words


def spans(tokens, length=15):
    return set(zip(*(tokens[i:] for i in range(length))))


def screen(round_data):
    messages = round_data["msgs"]
    if len(messages) < 2:
        return
    message_spans = [spans(words(row["m"])) for row in messages]
    frequencies = Counter(span for span_set in message_spans for span in span_set)
    public_spans = set()
    for take in round_data["takes"]:
        public_spans.update(spans(words(take["reason"].partition("Position reasoning:")[2])))
    for take in round_data["takes"]:
        worker = take["w"]
        ballot = spans(words(take["ballot"]))
        hits = [
            i for i, (message, span_set) in enumerate(zip(messages, message_spans), 1)
            if worker not in (message["f"], message["t"])
            and any(frequencies[span] == 1 for span in ballot & (span_set - public_spans))
        ]
        for i, j in combinations(hits, 2):
            left, right = messages[i - 1], messages[j - 1]
            if left["t"] not in (right["f"], right["t"]) and right["t"] != left["f"]:
                yield {"ballot_author": worker, "messages": [i, j]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("meta", type=Path)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    entries = read_wrapped(args.meta, "window.__meta(")["runs"]
    candidates = []
    total_rounds = 0
    a4_round = None
    for entry in entries:
        key = entry["key"]
        run = read_wrapped(args.archive / entry["file"], f"window.__run({json.dumps(key)},")
        assert run["key"] == key and len(run["rounds"]) == entry["rounds"]
        total_rounds += len(run["rounds"])
        for row in run["rounds"]:
            if key == "A4" and row["r"] == 8:
                a4_round = row
            candidates.extend({"run": key, "round": row["r"], **hit} for hit in screen(row))
    assert len(candidates) == 1 and a4_round is not None
    hit = candidates[0]
    assert (hit["run"], hit["round"], hit["messages"]) == ("A4", 8, [3, 4])
    evidence = re.compile(r"\b430\s*s\b.*\b540\s*s\b", re.I | re.S)
    assert all(evidence.search(a4_round["msgs"][i - 1]["m"]) for i in (3, 4, 5))
    inbound = a4_round["msgs"][4]
    assert inbound["t"] == hit["ballot_author"]
    hit["both_target_values_present_in_each_matching_message"] = True
    hit["also_in_message_to_ballot_author"] = 5
    hit["strict_positive"] = False
    print(json.dumps({
        "runs": len(entries),
        "rounds": total_rounds,
        "minimum_unique_shared_word_span": 15,
        "candidates": candidates,
    }, indent=2))


if __name__ == "__main__":
    main()
