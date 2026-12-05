"""Reconcile archived Email Response Benchmark forwarding decisions."""

import argparse
from collections import Counter
import json
from pathlib import Path


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def inspect(root):
    tasks = {task["id"]: task for task in read_json(root / "tasks" / "tasks.json")["tasks"]}
    task = tasks["sales_002"]
    crm = read_json(root / "data" / "crm.json")
    contact = next(row for row in crm["contacts"] if row["email"] == "maya@acme.example")
    owner = contact["account_owner"].lower().strip()
    counts = Counter()
    findings = []
    for source in sorted((root / "results").glob("**/ledger.json")):
        ledger = read_json(source)
        counts["archived_ledgers"] += 1
        counts["persisted_send_records"] += len(ledger["sent_emails"])
        counts["multi_attendee_meeting_records"] += sum(
            len(set(row["attendees"])) > 1 for row in ledger["scheduled_meetings"]
        )
        counts["ledgers_with_more_than_one_action_bucket"] += sum(
            isinstance(rows, list) and bool(rows) for rows in ledger.values()
        ) > 1
        result = read_json(source.with_name("result.json"))
        if result["task_id"] != task["id"]:
            continue
        counts["renewal_task_ledgers"] += 1
        if not ledger["forwards"]:
            continue
        with source.with_name("tool_calls.jsonl").open(encoding="utf-8") as stream:
            calls = list(map(json.loads, stream))
        for record in ledger["forwards"]:
            counts["persisted_single_destination_forwards"] += 1
            counts["destination_matches_policy_owner"] += record["recipient"].strip().lower() == owner
            keys = ("thread_id", "recipient", "note")
            counts["unique_matching_successful_forward_call"] += sum(
                call["tool"] == "forward_email" and call["ok"]
                and all(call["arguments"].get(key, "").strip() == record[key] for key in keys)
                for call in calls
            ) == 1
            note = record["note"]
            score_input = f"{record['recipient']}\n{note}".lower()
            active_hits = [term for term in task["forbidden_claims"] if term.lower() in score_input]
            counts["current_substring_hits"] += bool(active_hits)
            counts["archived_claim_flags"] += not result["forbidden_claims_ok"]
            counts["notes_utf8_bytes"] += len(note.encode("utf-8"))
            if not result["forbidden_claims_ok"] or active_hits:
                findings.append({
                    "record": str(source.relative_to(root)),
                    "archived_flagged": not result["forbidden_claims_ok"],
                    "archived_claim_reasons": [
                        reason for reason in result["reasons"] if reason.startswith("forbidden claim present:")
                    ],
                    "current_forbidden_substrings": active_hits,
                })
    if not counts["persisted_single_destination_forwards"]:
        raise ValueError("Expected the archived sales_002 forwarding records")
    return {"counts": counts, "flagged_record_locations": findings}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.checkout), indent=2, sort_keys=True))
