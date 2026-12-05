"""Audit archived Secret Mafia detective observations by recipient."""

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import pyarrow.parquet as pq

ROLE = re.compile(
    r"\A\[-1\] Welcome to Secret Mafia! You are Player (\d+)\.\n"
    r"Your role: (Mafia|Villager|Doctor|Detective)\n"
)
RECEIPT = re.compile(r"^\[-1\] Player (\d+) IS( NOT)? a Mafia member\.$", re.M)
INVESTIGATE_ACTION = re.compile(r".*\[(?:player\s*)?(\d+)\].*", re.I)
WINNER = {
    "Mafia reached parity with villagers. Mafia wins!": True,
    "All Mafia were eliminated. Village wins!": False,
}


def archived_views(path):
    columns = ["game_id", "player_id", "observations", "status", "reason", "rewards"]
    for batch in pq.ParquetFile(path).iter_batches(batch_size=1024, columns=columns):
        for row in batch.to_pylist():
            entries = sorted(json.loads(row["observations"]).items())
            match = ROLE.match(entries[0][1]["observation"])
            if match is None or int(match[1]) != row["player_id"]:
                raise ValueError((row["game_id"], row["player_id"], "role header"))
            yield row, match[2], [entry for _, entry in entries]


def compact_bytes(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


def receipt_verdict(role, count):
    if count == 0:
        return "no_direct_receipt_in_archive"
    if role != "Detective":
        return "out_of_scope_receipt"
    return "authorized_direct_receipt"


def inspect(path):
    counts = Counter(
        target_role_contradictions=0,
        system_receipts_in_nondetective_views=0,
        metadata_role_mismatches=0,
    )
    games = defaultdict(dict)
    examples = {}
    for row, role, entries in archived_views(path):
        game, player = row["game_id"], row["player_id"]
        if player in games[game]:
            raise ValueError((game, player, "duplicate recipient"))
        winner = WINNER.get(row["reason"]) if row["status"] == "finished" else None
        rewards = json.loads(row["rewards"])
        direct = []
        counts["recipient_rows"] += 1
        counts["observation_turns"] += len(entries)
        for index, entry in enumerate(entries):
            for match in RECEIPT.finditer(entry["observation"]):
                target, is_mafia = int(match[1]), match[2] is None
                direct.append((index, target, is_mafia))
                if role != "Detective":
                    counts["system_receipts_in_nondetective_views"] += 1
                    examples.setdefault("unexpected_recipient", [game, player, index])
                elif index and (
                    "choose one player to investigate:" in entries[index - 1]["observation"]
                ):
                    counts["receipts_after_detective_action"] += 1
                    prior_action = INVESTIGATE_ACTION.search(entries[index - 1]["action"])
                    counts["receipts_with_matching_action_target"] += (
                        prior_action is not None and int(prior_action[1]) == target
                    )
        full = {
            "game": game,
            "recipient": player,
            "inputs": [entry["observation"] for entry in entries],
        }
        minimal = {
            "game": game,
            "recipient": player,
            "role": role,
            "receipt_turns": [index for index, _, _ in direct],
        }
        full_role = ROLE.match(full["inputs"][0])[2]
        full_verdict = receipt_verdict(
            full_role, sum(len(RECEIPT.findall(observation)) for observation in full["inputs"])
        )
        minimal_verdict = receipt_verdict(minimal["role"], len(minimal["receipt_turns"]))
        counts["full_" + full_verdict] += 1
        counts["minimal_" + minimal_verdict] += 1
        counts["full_minimal_verdict_disagreements"] += full_verdict != minimal_verdict
        counts["full_view_bytes"] += compact_bytes(full)
        counts["minimal_view_bytes"] += compact_bytes(minimal)
        if winner is not None and rewards.get(str(player)) in (-1, 1):
            counts["metadata_role_inferences"] += 1
            inferred = winner == (rewards[str(player)] == 1)
            counts["metadata_role_mismatches"] += inferred != (role == "Mafia")
            examples.setdefault("terminal_metadata", [game, player])
        games[game][player] = (role, direct)

    counts["games"] = len(games)
    for game, recipients in games.items():
        counts["games_with_all_six_recipients"] += len(recipients) == 6
        for player, (role, direct) in recipients.items():
            for index, target, is_mafia in direct:
                if role != "Detective":
                    continue
                counts["receipts_observed_by_detective"] += 1
                if target in recipients:
                    counts["receipts_with_independent_target_role"] += 1
                    target_role = recipients[target][0]
                    counts["target_role_contradictions"] += is_mafia != (target_role == "Mafia")
                    examples.setdefault("confirmed_receipt", [game, player, index, target])
            if role != "Detective":
                continue
            counts["detective_recipients"] += 1
            counts["detective_recipients_with_receipts"] += bool(direct)
            for other in range(6):
                if other == player:
                    continue
                counts["joins_to_expected_non_detective_recipients"] += 1
                if other not in recipients:
                    counts["joins_to_missing_non_detective_recipients"] += 1
                    counts["missing_recipient_joins_in_games_with_receipts"] += bool(direct)
                    continue
                counts["joins_to_available_non_detective_recipients"] += 1
                # This simulates reading a game-wide receipt index as recipient evidence.
                # It makes no assumptions about the content of a missing archive row.
                if direct and not recipients[other][1]:
                    counts["merged_view_false_direct_receipt_attributions"] += 1
    return dict(sorted(counts.items())), examples


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("secretmafia_parquet", type=Path)
    args = parser.parse_args()
    counts, examples = inspect(args.secretmafia_parquet)
    print(json.dumps({"counts": counts, "examples": examples}, indent=2))


if __name__ == "__main__":
    main()
