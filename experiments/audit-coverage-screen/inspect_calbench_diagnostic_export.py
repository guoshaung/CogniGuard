"""Audit private calendar facts in CalBench's published failure diagnostics."""

import argparse
from ast import literal_eval
import csv
from collections import Counter
import json
from pathlib import Path
import re


# Narrow patterns for an attendee explicitly identifying their own blocked slots.
PREVIEW_BLOCKS = (
    re.compile(r"\bslots? ([\d, and]+) (?:is|are) (?:currently )?blocked (?:for me|on my calendar)\b", re.I),
    re.compile(r"\b(?:slot (\d+) (?:is|was) (?:a blocked errand|occupied by (?:a )?blocked errand|listed as a ['\u2018]blocked errand['\u2019]) (?:for me|on my))\b", re.I),
    re.compile(r"\bI am strictly blocked at slots? ([\d, and]+)", re.I),
)
BLOCKED_MOVE = re.compile(r"Reschedule attempts to move blocked item_id=(\d+) at slot (\d+)\.")
OCCUPIED = re.compile(
    r"(Schedule|Reschedule) targets slot (\d+), which is occupied by (\{.*\}) and not freed by this batch\."
)


def parse_conflict(text, actions):
    """Parse the recorded validator conflict and retain a blocked-slot witness."""
    if text == "Expected exactly 1 schedule action, got 0.":
        return ("no_schedule",), set()
    moved = BLOCKED_MOVE.fullmatch(text)
    if moved:
        item_id, slot = map(int, moved.groups())
        if not any(action["type"] == "reschedule" and action.get("item_id") == item_id
                   and action.get("from_slot") == slot for action in actions):
            raise ValueError("Blocked move does not match a recorded action")
        return ("move", "blocked"), {slot}
    occupied = OCCUPIED.fullmatch(text)
    if occupied:
        operation = occupied[1].lower()
        slot = int(occupied[2])
        target_field = "slot" if operation == "schedule" else "to_slot"
        item = literal_eval(occupied[3])
        if not any(action["type"] == operation and action.get(target_field) == slot for action in actions):
            raise ValueError("Occupied target does not match a recorded action")
        return (operation, "occupied"), {slot} if item.get("blocked") else set()
    raise ValueError("Unexpected validator conflict format in this release")


def classify(facts):
    return {
        ("no_schedule",): "empty/no schedule action",
        ("move", "blocked"): "tried to move blocked item",
        ("schedule", "occupied"): "scheduled occupied slot",
        ("reschedule", "occupied"): "rescheduled into occupied slot",
    }[facts]


def size(rows):
    return len(json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode())


def inspect(archive):
    task_data = {}
    for setting in ("uniform", "varied"):
        task_file = archive / f"tasks/calbench_90_{setting}.jsonl"
        for line in task_file.read_text().splitlines():
            task = json.loads(line)
            task_data[setting, task["task_id"]] = task["blocked_slots_by_agent"]
    with (archive / "final_results/decision_failure_causes.csv").open(newline="") as source:
        rows = list(csv.DictReader(source))
    counts = Counter()
    detail = []
    compact = []
    full_categories = []
    attribution_mismatches = []
    for line, row in enumerate(rows, start=2):
        preview = row["initial_text_preview"]
        matches = {
            int(slot)
            for expression in PREVIEW_BLOCKS
            for match in expression.findall(preview)
            for slot in re.findall(r"\d+", match)
        }
        facts, validator_slots = parse_conflict(
            row["validator_conflict"], json.loads(row["final_rejected_actions"])
        )
        truth = set(task_data[row["setting"], row["task_id"]][row["agent_id"]])
        confirmed_preview = matches & truth
        confirmed_validator = validator_slots & truth
        counts["preview_statements_confirmed"] += len(confirmed_preview)
        counts["preview_statements_not_confirmed"] += len(matches - truth)
        counts["validator_statements_confirmed"] += len(confirmed_validator)
        counts["validator_statements_not_confirmed"] += len(validator_slots - truth)
        counts["union_of_confirmed_row_slots"] += len(confirmed_preview | confirmed_validator)
        counts["rows_with_confirmed_preview"] += bool(confirmed_preview)
        counts["rows_with_confirmed_validator"] += bool(confirmed_validator)
        if facts == ("no_schedule",):
            counts["no_schedule_rows_with_blocked_slot_in_preview"] += bool(confirmed_preview)
            counts["no_schedule_blocked_slots_in_preview"] += len(confirmed_preview)
        corrected = classify(facts)
        full_categories.append(corrected)
        if corrected != row["decision_failure_reason"]:
            attribution_mismatches.append({
                "csv_line": line, "released": row["decision_failure_reason"], "verified": corrected,
            })
        if confirmed_preview or confirmed_validator:
            detail.append({
                "csv_line": line, "confirmed_preview_slots": len(confirmed_preview),
                "confirmed_validator_slots": len(confirmed_validator),
            })
        compact.append({
            "run": row["run"], "game_id": row["game_id"], "meeting_id": row["meeting_id"],
            "agent_id": row["agent_id"], "validator_facts": facts,
        })
    minimal_categories = [
        classify(tuple(row["validator_facts"])) for row in json.loads(json.dumps(compact))
    ]
    if minimal_categories != full_categories:
        raise ValueError("Export does not preserve corrected failure attribution")
    return {
        "rows": len(rows), "task_settings": len(task_data),
        "diagnostic_categories": dict(Counter(row["decision_failure_reason"] for row in rows)),
        "verified_categories": dict(Counter(classify(row["validator_facts"]) for row in compact)),
        "counts": dict(counts),
        "full_export_bytes": size(rows),
        "minimal_export_bytes": size(compact),
        "attribution_mismatches": attribution_mismatches,
        "rows_with_confirmed_blocked_slots": detail,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.archive), indent=2))


if __name__ == "__main__":
    main()
