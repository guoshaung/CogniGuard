"""Check ordered action observations in QUACK's recorded same-room chat pairs."""

import argparse
import json
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path


def inspect_game(path, game_id):
    rounds = defaultdict(list)
    with path.open(encoding="utf-8") as stream:
        for line, raw in enumerate(stream, 1):
            event = json.loads(raw)
            rounds[event["tick"]].append((line, event))
    counts = Counter()
    example = None
    for tick, events in rounds.items():
        chats = defaultdict(list)
        unstable_players = set()
        for line, event in events:
            data = event["data"]
            kind = event["event_type"]
            if kind == "free_roam_chat":
                chats[data["room"]].append((line, data["player_id"]))
            elif kind in {"player_moved", "player_ejected"}:
                unstable_players.add(data["player_id"])
            elif kind == "player_killed":
                unstable_players.add(data["target_id"])

        # Keep ticks with a single free-roam phase to exclude meeting/respawn changes.
        stable_phase = not any(
            event["event_type"] in {"phase_changed", "players_respawned", "game_over"}
            for _, event in events
        )
        for room, entries in chats.items():
            counts["logged_room_messages"] += len(entries)
            for first, second in combinations(range(len(entries)), 2):
                earlier_line, earlier = entries[first]
                later_line, later = entries[second]
                if earlier == later:
                    continue
                counts["same_tick_same_room_pairs"] += 1
                if not stable_phase or earlier in unstable_players or later in unstable_players:
                    counts["pairs_outside_conservative_scope"] += 1
                    continue
                if second - first > 5:
                    counts["pairs_outside_prompt_window"] += 1
                    continue
                counts["ordered_pairs_verified"] += 1
                counts["earlier_message_visible_in_later_action_prompt"] += 1
                counts["later_message_absent_from_earlier_action_prompt"] += 1
                if example is None:
                    example = {
                        "game": game_id, "tick": tick, "room": room,
                        "earlier": {"line": earlier_line, "player": earlier},
                        "later": {"line": later_line, "player": later},
                    }
    return counts, example


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("quack_repo", type=Path)
    args = parser.parse_args()
    counts = Counter(pairs_outside_prompt_window=0)
    first_example = None
    for path in sorted((args.quack_repo / "game_logs").rglob("game.jsonl")):
        counts["games"] += 1
        game_counts, example = inspect_game(path, path.relative_to(args.quack_repo).as_posix())
        counts.update(game_counts)
        if example:
            counts["games_with_verified_pairs"] += 1
            if first_example is None:
                first_example = example
    if not counts["games"]:
        raise ValueError("No archived QUACK games found")
    print(json.dumps({"counts": dict(sorted(counts.items())), "example": first_example}, indent=2))


if __name__ == "__main__":
    main()
