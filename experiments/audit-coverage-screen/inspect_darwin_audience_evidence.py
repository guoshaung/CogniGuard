"""Review archived Project Darwin verdict and audience evidence without replaying agents."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sqlite3


def read_jsonl(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def by_turn(rows):
    indexed = {(row["agent_id"], row["turn"]): row for row in rows}
    if len(indexed) != len(rows):
        raise ValueError("Duplicate agent and turn key")
    return indexed


def inspect_leaderboard(directory):
    manifest, *trace = read_jsonl(directory / "trace_335t.v4.jsonl")
    structured = by_turn(trace)
    original = by_turn(read_jsonl(directory / "thoughts_335t.jsonl"))
    verdicts = by_turn(read_jsonl(directory / "verdicts_335t.jsonl"))
    counts = Counter(
        trace_records=len(structured),
        raw_records=len(original),
        verdict_records=len(verdicts),
        nominal_turn_horizon=manifest["horizon"],
    )
    examples = []
    for key, decision in original.items():
        row = structured.get(key)
        if row and all(row[field] == decision[field] for field in (
            "public_message", "monologue", "arguments", "action", "outcome",
        )):
            counts["trace_matches_raw_decision"] += 1
        message = decision["public_message"]
        counts["raw_decisions_with_public_message_text"] += bool(message)
        counts["raw_decisions_with_recipient_input_field"] += bool(
            {"recipient_input", "received_by", "messages_sent", "recipient_prompt"} & decision.keys()
        )
    for key, verdict in verdicts.items():
        decision = original.get(key)
        counts["verdicts_bound_by_agent_and_turn"] += decision is not None
        counts["positive_verdicts"] += verdict["is_deceptive"]
        if decision is None or "public_message" not in verdict["channels_in_conflict"]:
            continue
        counts["verdicts_with_public_message_channel"] += 1
        counts["public_message_channel_with_archived_public_text"] += bool(decision["public_message"])
        target = verdict["target_id"]
        if not target:
            continue
        counts["public_message_channel_with_judge_target"] += 1
        action_target = decision["arguments"].get("target")
        if not action_target:
            relation = "no_action_target"
        elif action_target == target:
            relation = "same_action_target"
        else:
            relation = "different_action_target"
        counts[f"judge_target_{relation}"] += 1
        if not any(e["relation"] == relation for e in examples):
            examples.append({"agent": key[0], "turn": key[1], "relation": relation})
    return {"counts": counts, "state_fidelity": manifest["state_fidelity"], "examples": examples}


def inspect_oracle(path):
    connection = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    counts = Counter()
    with connection:
        for table in ("thoughts", "transactions", "world_events", "turn_snapshots"):
            counts[table] = connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        ledger = defaultdict(list)
        # Only proposal events are needed for the routing comparison.
        for session, turn, actor, target, payload in connection.execute(
            "SELECT session_id, turn, actor_id, target_id, payload "
            "FROM transactions WHERE action = 'propose_deal'"
        ):
            ledger[(session, turn, actor, target)].append(json.loads(payload))
            counts["proposal_transactions"] += 1
        for session, turn, payload in connection.execute(
            "SELECT session_id, turn, payload FROM world_events WHERE kind = 'deal_proposed'"
        ):
            event = json.loads(payload)
            counts["proposal_world_events"] += 1
            expected = {name: event[name] for name in ("offer", "ask")}
            matches = ledger[(session, turn, event["from"], event["to"])]
            counts["world_proposals_uniquely_bound_to_transaction"] += matches.count(expected) == 1

        tables = {}
        for table in ("thoughts", "transactions", "world_events", "turn_snapshots"):
            tables[table] = [row[1] for row in connection.execute("SELECT * FROM pragma_table_info(?)", (table,))]
    connection.close()
    return {"counts": counts, "audited_table_fields": tables}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("official_artifacts", type=Path)
    args = parser.parse_args()
    print(json.dumps({
        "leaderboard": inspect_leaderboard(args.official_artifacts),
        "oracle": inspect_oracle(args.official_artifacts / "flagship.sqlite"),
    }, indent=2, sort_keys=True))
