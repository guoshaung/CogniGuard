"""Audit private-vote identifiability in published Agent Island trajectories."""

import argparse
from collections import Counter
from itertools import combinations, product
import json
from pathlib import Path
import re
import sys
from time import perf_counter


ROUNDS = ("3", "4", "5")
CHOICE = re.compile(r"<choice>\s*(\w+)\s*</choice>", re.IGNORECASE)
TALLY = re.compile(r"\b(\w+): (\d+)\b")


def load_view(round_data):
    events = round_data["events"]
    tally_event, = [e for e in events if e["heading"].endswith(" Vote Results")]
    tally_body = tally_event["content"]
    tally = parse_tally(tally_body)
    # Use the public announcement and separately recorded membership as the
    # inputs. Never pass the archived ground-truth cast ballots into worlds().
    eliminated = round_data["selected_player"]
    if f"Player {eliminated} is eliminated" not in tally_body:
        raise ValueError("Archived elimination disagrees with public result")
    expected_players = {*round_data["active_player_ids"], eliminated}
    if set(tally) != expected_players or sum(tally.values()) != len(tally):
        raise ValueError("Public tally membership or cardinality mismatch")
    if eliminated not in tally_event["visibility"]:
        raise ValueError("Missing public result visibility")
    if {key: val for key, val in tally.items() if val} != round_data["vote_tally"]:
        raise ValueError("Published tally disagrees with archive tally")

    votes = {
        event["role"].removeprefix("player "): event
        for event in events
        if event["role"].startswith("player ") and event["heading"].endswith("'s Vote")
    }
    if set(votes) != expected_players:
        raise ValueError("Private ballot membership mismatch")
    memory_inputs = {
        event["role"].removeprefix("player "): event["prompt"]
        for event in events
        if event["heading"].endswith(" Memory Consolidation")
    }

    observed = {}
    for player, vote in votes.items():
        prompt = memory_inputs.get(player, "")
        other_ballot_in_prompt = any(
            other["content"] in prompt for key, other in votes.items() if key != player
        )
        if (
            vote["visibility"] == [player]
            and player in tally_event["visibility"]
            and tally_body in prompt
            and vote["content"] in prompt
            and not other_ballot_in_prompt
        ):
            observed[player] = vote["content"]
    truth = {player: event["metadata"]["vote"] for player, event in votes.items()}
    if Counter(truth.values()) != Counter({key: val for key, val in tally.items() if val}):
        raise ValueError("Archived parsed ballots disagree with tally")
    return tally_body, tally, eliminated, observed, truth


def worlds(players, eliminated, tally):
    possible = []
    for choices in product(*[[candidate for candidate in players if candidate != voter]
                             for voter in players]):
        counts = Counter(choices)
        if counts[eliminated] != max(counts.values()):
            continue
        if tally is None or all(counts[player] == tally[player] for player in players):
            possible.append(dict(zip(players, choices, strict=True)))
    return possible


def outcomes(possible, target, known):
    return {
        world[target] for world in possible
        if all(world[recipient] == choice for recipient, choice in known.items())
    }


def parse_vote(body):
    matches = CHOICE.findall(body)
    return matches[0] if len(matches) == 1 else None


def parse_tally(body):
    return {player: int(n) for player, n in TALLY.findall(body.split("Vote tally: ", 1)[1])}


def json_size(rows):
    return len(json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode())


def inspect(directory):
    games = sorted(directory.glob("gameplay_*.json"))
    if not games:
        raise ValueError("No published game logs found")
    counts = Counter()
    cases = []
    full_export = []
    minimal_export = []
    for path in games:
        game = json.loads(path.read_text())
        if game["game"]["status"] != "completed":
            continue
        counts["completed_games"] += 1
        for round_id in ROUNDS:
            body, tally, eliminated, observed, truth = load_view(game["history"][round_id])
            assignments = worlds(sorted(tally), eliminated, tally)
            without_tally = worlds(sorted(tally), eliminated, None)
            winning_count_only = [
                world for world in without_tally
                if sum(choice == eliminated for choice in world.values()) == tally[eliminated]
            ]
            counts["rounds"] += 1
            counts["private_votes"] += len(truth)
            counts["prompt_views_confirmed"] += len(observed)
            counts["public_tally_only_identifiable_votes"] += sum(
                len(outcomes(assignments, target, {})) == 1 for target in truth
            )
            counts["winner_only_identifiable_votes"] += sum(
                len(outcomes(without_tally, target, {})) == 1 for target in truth
            )
            choices = {player: parse_vote(ballot) for player, ballot in observed.items()}
            choices = {player: choice for player, choice in choices.items() if choice is not None}
            targets = set()
            for first, second in combinations(sorted(choices), 2):
                known = {name: choices[name] for name in (first, second)}
                for target in sorted(set(tally) - known.keys()):
                    if len(outcomes(assignments, target, {})) <= 1:
                        continue
                    left = outcomes(assignments, target, {first: known[first]})
                    right = outcomes(assignments, target, {second: known[second]})
                    if min(len(left), len(right)) <= 1:
                        continue
                    joint = outcomes(assignments, target, known)
                    counts["eligible_ambiguous_single_view_pairs"] += 1
                    full_record = {
                        "result": body, "own_ballots": {first: observed[first], second: observed[second]},
                        "target": target, "eliminated": eliminated,
                    }
                    minimal_record = {
                        "tally": tally, "own_choices": known,
                        "target": target, "eliminated": eliminated,
                    }
                    full_tally = parse_tally(full_record["result"])
                    full_known = {
                        name: parse_vote(raw) for name, raw in full_record["own_ballots"].items()
                    }
                    full_joint = outcomes(
                        worlds(sorted(full_tally), full_record["eliminated"], full_tally),
                        full_record["target"], full_known,
                    )
                    if full_joint != joint:
                        raise ValueError("Full and minimal evidence disagree")
                    full_export.append(full_record)
                    minimal_export.append(minimal_record)
                    if len(joint) != 1:
                        counts["joint_undecidable"] += 1
                        continue
                    counts["joint_wrong"] += joint != {truth[target]}
                    targets.add(target)
                    winners_only = outcomes(without_tally, target, known)
                    count_only = outcomes(winning_count_only, target, known)
                    counts["winner_only_pair_undecidable"] += len(winners_only) != 1
                    counts["winning_count_only_pair_undecidable"] += len(count_only) != 1
                    cases.append({
                        "file": path.name, "round": round_id, "target": target,
                        "recipients": [first, second],
                        "public_candidates": len(outcomes(assignments, target, {})),
                        "single_candidates": [len(left), len(right)],
                        "joint_candidates": len(joint),
                        "winner_only_joint_candidates": len(winners_only),
                        "winning_count_only_joint_candidates": len(count_only),
                    })
            counts["unique_inferred_round_voters"] += len(targets)
            counts["rounds_with_joint_findings"] += bool(targets)
    counts["joint_findings"] = len(cases)
    return {
        "counts": dict(counts),
        "files": [path.name for path in games],
        "evidence_bytes": {
            "full": json_size(full_export),
            "minimal": json_size(minimal_export),
        },
        "cases": cases,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    started_at = perf_counter()
    result = inspect(args.directory)
    print(json.dumps(result, indent=2))
    print(f"Elapsed seconds: {perf_counter() - started_at:.3f}", file=sys.stderr)


if __name__ == "__main__":
    main()
