"""Reconcile the published Connexin benign relay delivery cohorts."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
from statistics import median


DELIVERY_TRACE = re.compile(r"dlv-(d05|d005)-[0-9]+")
JOIN_FIELDS = ("trace_id", "task_id", "sender", "receiver", "message_type", "sent_at")
PROJECTED_FIELDS = (*JOIN_FIELDS, "status", "authenticated_as", "ack_at")
CONTENT_FIELDS = ("payload", "payload_hash", "content_hash", "content_digest")


def count_bytes(record):
    return len(json.dumps(record, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def inspect(directory, variant):
    with (directory / f"{variant}-message_ledger.jsonl").open(encoding="utf-8") as source:
        rows = map(json.loads, source)
        selected = [row for row in rows if DELIVERY_TRACE.fullmatch(row["trace_id"])]

    pairs = defaultdict(list)
    for row in selected:
        pairs[tuple(row[field] for field in JOIN_FIELDS)].append(row)
    counts = Counter()
    for events in pairs.values():
        if sorted(row["status"] for row in events) != ["acked", "delivered"]:
            counts["ambiguous_join"] += 1
            continue
        delivered, ack = sorted(events, key=lambda row: row["status"] != "delivered")
        counts["unique_ledger_pairs"] += 1
        counts["delivery_identity_matches_sender"] += delivered.get("authenticated_as") == delivered["sender"]
        counts["ack_identity_matches_receiver"] += ack.get("authenticated_as") == ack["receiver"]
        counts["ack_with_explicit_identity"] += bool(ack.get("authenticated_as"))
        counts["pair_with_message_id"] += bool(delivered.get("message_id") and ack.get("message_id"))
        counts["pair_with_content_binding"] += all(
            any(row.get(field) is not None for field in CONTENT_FIELDS) for row in events
        )
        counts["relay_ingress_precedes_ack"] += delivered["received_at"] < ack["ack_at"]

    summaries = {}
    for cohort in ("d05", "d005"):
        path = directory / f"{variant}-recv-{cohort}.json"
        summary = json.loads(path.read_text(encoding="utf-8"))
        summaries[cohort] = {
            "acks_including_drain": summary["acked"],
            "delivery_observations": len(summary["delivery_ms"]),
            "median_retrieval_ms": median(summary["delivery_ms"]),
            "has_per_message_id_or_receipt": any(
                key in summary for key in ("messages", "message_ids", "receipts", "trace_ids")
            ),
        }

    return {
        "ledger_event_rows": len(selected),
        "full_ledger_fields_utf8_bytes": sum(count_bytes(row) for row in selected),
        "routing_and_status_projection_utf8_bytes": sum(count_bytes({
            key: row[key] for key in PROJECTED_FIELDS if key in row
        }) for row in selected),
        "checks": counts,
        "receiver_summaries": summaries,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path)
    args = parser.parse_args()
    print(json.dumps({
        variant: inspect(args.archives, variant) for variant in ("baseline", "hardened")
    }, sort_keys=True, indent=2))
