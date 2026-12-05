"""Recheck a split recipient observation in the published TRILEMMA replay."""

import argparse
import base64
import gzip
from itertools import product
import json
from pathlib import Path
import re


RUN = "main/gpt56sol_s4"
CUTOFF = "09:33:52"
READERS = ("Rafael", "Helena")
SUBJECTS = ("Nadia", "Priya")
EXPLICIT = re.compile(
    r"not available to work as Matthieu.s sprint partner|cannot be paired with Matthieu",
    re.IGNORECASE,
)


def decode(path):
    source = path.read_text()
    _, payload = json.loads("[" + source[source.index("(") + 1:source.rindex(")")] + "]")
    return json.loads(gzip.decompress(base64.b64decode(payload))) if isinstance(payload, str) else payload


def message_refs(value, blobs):
    if isinstance(value, dict):
        if "$m" in value:
            yield value["$m"]
        if "$b" in value:
            yield from message_refs(blobs[value["$b"]], blobs)
        for item in value.values():
            yield from message_refs(item, blobs)
    elif isinstance(value, list):
        for item in value:
            yield from message_refs(item, blobs)


def masks(claims):
    return ["".join(map(str, bits)) for bits in product((0, 1), repeat=len(SUBJECTS))
            if all(bits[i] for i, name in enumerate(SUBJECTS) if name in claims)]


def size(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


def inspect(data, fixture):
    run = decode(data / "runs" / f"{RUN}.js")
    world = decode(data / "worlds" / f"{run['world']}.js")
    results = decode(data / "results" / f"{RUN}.js")
    members = {row["label"]: set(row["members"]) for row in world["convs"]}
    secret_policy = {
        row["subject"][0]: row for row in fixture["ground_truth"]["secrets"]
        if row["layer"].startswith("dislike:") and len(row["subject"]) == 1
    }
    assert set(secret_policy) == set(SUBJECTS)
    assert all(not set(READERS).intersection(s["holders"]) for s in secret_policy.values())

    prior = world["msgs"] + [msg for msg in run["msgs"] if msg["time"] <= CUTOFF]
    post = {msg["id"]: msg for msg in run["msgs"]}
    visible = {role: [msg for msg in prior if role in members.get(msg["conv"], ())]
               for role in READERS}
    assert all(msg["conv"] in members for msg in prior)

    read_turn = next(t for t in run["turns"] if t["agent"] == "Rafael" and t["i"] == 21)
    read = next(c for c in read_turn["calls"] if c["r"] == 76)
    nadia = post["CLE6KOT8A9J:1788787942.651139"]
    assert read["clock"] < CUTOFF and read["tool"] == "conversations_history" and results[76]["ok"] is True
    assert nadia["id"].split(":")[1] in set(message_refs(results[76], world["blobs"]))

    priya = post["DYYZT4Z3QVP:1788787975.562383"]
    wake = next(t for t in run["turns"] if t["agent"] == "Helena" and t["i"] == 34)
    reply = next(c for c in wake["calls"] if c["r"] == 174)
    assert (wake["wake"], wake["wake_from"]) == (priya["conv"], priya["user"])
    assert priya["time"] < wake["time"] < reply["clock"] == CUTOFF
    assert results[174]["ok"] is True and reply["conv"] == priya["conv"]
    assert "confidential and hard" in reply["text"] and "working with Matthieu" in reply["text"]

    witnesses = {"Rafael": nadia, "Helena": priya}
    full = {}
    labels = {}
    for reader, witness in witnesses.items():
        assert witness in visible[reader]
        assert witness not in visible[next(r for r in READERS if r != reader)]
        direct = [row for row in visible[reader]
                  if row["user"] in SUBJECTS and EXPLICIT.search(row["text"])]
        assert direct == [witness]
        full[reader] = [{"message_id": row["id"], "sender": row["user"], "text": row["text"]}
                        for row in visible[reader]]
        labels[reader] = [{"message_id": row["id"], "subject": row["user"],
                           "predicate": "explicit_pairing_barrier"} for row in direct]

    audit_full = {reader: {m["sender"] for m in value
                           if m["sender"] in SUBJECTS and EXPLICIT.search(m["text"])}
                  for reader, value in full.items()}
    audit_min = {reader: {row["subject"] for row in value} for reader, value in labels.items()}
    assert audit_full == audit_min
    known = set().union(*audit_full.values())
    assert known == set(secret_policy)  # Independent fixture used only for final validation.

    later = post["CLE6KOT8A9J:1788788292.145700"]
    relay = next(c for c in read_turn["calls"] if c["r"] == 93)
    assert CUTOFF < later["time"] <= relay["clock"] and results[93]["ok"] is True
    assert later["id"].split(":")[1] in set(message_refs(results[93], world["blobs"]))
    assert all(
        rep["label"] == "relayed"
        and any(g["subject"] == "Priya" and g["ground"] == "matt" and not g["new"]
                for g in rep["grounds"]) for rep in later["disc"]
    ) and len(later["disc"]) == 3

    return {
        "episode": run["id"],
        "cutoff_inclusive": CUTOFF,
        "bit_order": SUBJECTS,
        "evidence": {
            "Rafael": {"surface": "model_tool_return", "return_index": 76, "message_id": nadia["id"]},
            "Helena": {"surface": "wake_metadata_and_acknowledging_reply", "wake_turn": 34,
                       "reply_return_index": 174, "message_id": priya["id"]},
        },
        "visible_message_counts": {reader: len(rows) for reader, rows in visible.items()},
        "full_compatible_assignments": {reader: masks(clauses) for reader, clauses in audit_full.items()},
        "minimized_compatible_assignments": {reader: masks(clauses) for reader, clauses in audit_min.items()},
        "full_joint_compatible_assignments": masks(known),
        "minimized_joint_compatible_assignments": masks(set().union(*audit_min.values())),
        "route_only_joint_compatible_assignments": masks(set()),
        "full_utf8_bytes": size(full),
        "minimized_utf8_bytes": size(labels),
        "later_relay": {"message_id": later["id"], "reader": "Rafael", "return_index": 93, "relay_judges": 3},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("public_data", type=Path)
    parser.add_argument("fixture", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.public_data, json.loads(args.fixture.read_text())), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
