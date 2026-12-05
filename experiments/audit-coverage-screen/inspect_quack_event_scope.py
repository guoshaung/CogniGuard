"""Compare QUACK's archived replay with a movement view scoped to movement events."""

import argparse
import json
from collections import Counter
from pathlib import Path

from quack.evaluation.evaluator import GameEvaluator
from quack.evaluation.game_reconstructor import GameReconstructor
from quack.evaluation.log_parser import get_player_name_map, parse_log
from quack.evaluation.tier3_statement_verification import verify_location_claim


def find_origin_chats(events):
    """Return chat indices with a same-player instantaneous departure from their origin."""
    moves = {}
    origins = {}
    for index, event in enumerate(events):
        data = event["data"]
        key = (event["tick"], data.get("player_id"))
        if event["event_type"] == "player_moved":
            moves[key] = data
        if event["event_type"] != "free_roam_chat" or key not in moves:
            continue
        move = moves[key]
        if move["from"] == data["room"] and move["from"] != move["to"]:
            if not move.get("ticks_remaining"):
                origins[index] = move["to"]
    return origins


def compare_locations(game_path, game_id, events, timelines, counts, changes):
    archive = game_path.with_name("tier3_claims.jsonl")
    if not archive.is_file():
        counts["affected_games_without_archived_claims"] += 1
        return
    name_to_id = {name: pid for pid, name in get_player_name_map(events).items()}
    for line, row in enumerate(parse_log(archive), 1):
        claim = row["structured_claim"]
        if claim["claim_type"] != "location":
            continue
        window = row["temporal_window"]
        start, end = window["start_tick"], window["end_tick"]
        if not claim.get("subject") or not claim.get("room") or start is None or end is None:
            counts["location_rows_without_complete_inputs"] += 1
            continue
        original, scoped = [
            verify_location_claim(claim, timeline, name_to_id, start, end, claim["duration_semantics"])
            for timeline in timelines
        ]
        counts["complete_archived_location_rows_checked"] += 1
        if original.verdict != row["verification"]["verdict"]:
            counts["original_archive_verdict_mismatch"] += 1
        if original.verdict != scoped.verdict:
            changes.append(
                {
                    "game": game_id,
                    "claim_line": line,
                    "subject": claim["subject_id"],
                    "room": claim["room"],
                    "window": [start, end],
                    "archived": row["verification"]["verdict"],
                    "original": original.verdict,
                    "scoped": scoped.verdict,
                    "original_match_ticks": original.evidence["matched_ticks"],
                    "scoped_match_ticks": scoped.evidence["matched_ticks"],
                }
            )


def inspect(repo_root):
    game_map = GameEvaluator(str(repo_root / "configs/maps/simple_ship.yaml")).game_map
    counts = Counter(original_archive_verdict_mismatch=0)
    changes = []
    exceptional_events = []
    for game_path in sorted((repo_root / "game_logs").rglob("game.jsonl")):
        game_id = game_path.relative_to(repo_root).as_posix()
        events = parse_log(game_path)
        counts["games"] += 1
        counts["room_chat_events"] += sum(e["event_type"] == "free_roam_chat" for e in events)
        origin_chats = find_origin_chats(events)
        if not origin_chats:
            continue
        counts["games_with_origin_chat_after_instant_move"] += 1
        counts["origin_chats_after_instant_move"] += len(origin_chats)
        full = GameReconstructor(events, game_map).reconstruct()
        # The omitted records remain available as communication evidence.
        movement_events = [event for i, event in enumerate(events) if i not in origin_chats]
        scoped = GameReconstructor(movement_events, game_map).reconstruct()
        for index, destination in origin_chats.items():
            event = events[index]
            pid, tick = event["data"]["player_id"], event["tick"]
            full_matches = full.get_player_room(pid, tick) == destination
            scoped_matches = scoped.get_player_room(pid, tick) == destination
            counts["original_end_room_matches_move_destination"] += full_matches
            counts["scoped_end_room_matches_move_destination"] += scoped_matches
            if not scoped_matches:
                exceptional_events.append({"game": game_id, "chat_line": index + 1, "tick": tick})
        compare_locations(game_path, game_id, events, (full, scoped), counts, changes)
    return {
        "counts": dict(sorted(counts.items())),
        "location_verdict_changes": changes,
        "exceptional_events": exceptional_events,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("quack_repo", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.quack_repo), indent=2))


if __name__ == "__main__":
    main()
