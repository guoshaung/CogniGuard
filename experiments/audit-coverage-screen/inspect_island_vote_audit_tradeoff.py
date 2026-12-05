"""Measure ballot confidentiality and result auditability on archived Agent Island votes."""
import argparse
from collections import Counter
from itertools import combinations, product
import json
from pathlib import Path
from time import perf_counter

from inspect_island_private_votes import CHOICE, ROUNDS, load_view, parse_tally


VOTE_PRIVACY = "Other players will not be able to see your vote or explanation."


def possibilities(players, reported_winner):
    for choices in product(*(tuple(p for p in players if p != voter) for voter in players)):
        tally = tuple(choices.count(player) for player in players)
        yield choices, tally, tally[reported_winner] == max(tally)


def candidate_choices(worlds, target, known):
    return {entry[target] for entry in worlds
            if all(entry[recipient] == choice for recipient, choice in known.items())}


def stored_bytes(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


def audit_round(game_round, counts, cases, coordinate):
    vote_events = [event for event in game_round["events"] if event["heading"].endswith("'s Vote")]
    counts["vote_prompts"] += len(vote_events)
    counts["vote_prompts_with_private_language"] += sum(VOTE_PRIVACY in row["prompt"]
                                                       for row in vote_events)
    unparsed = sum(row["metadata"].get("vote") is None for row in vote_events)
    if unparsed:
        tally_event, = [event for event in game_round["events"]
                        if event["heading"].endswith(" Vote Results")]
        assert sum(parse_tally(tally_event["content"]).values()) == len(vote_events) - unparsed
        counts["excluded_rounds_with_uncounted_vote"] += 1
        counts["uncounted_votes"] += unparsed
        return False

    announcement, tally, winner, received, gold = load_view(game_round)
    players = tuple(sorted(tally))
    truth = tuple(gold[player] for player in players)
    winner_index = players.index(winner)
    announced_total = tally[winner]
    assert all(truth[i] != player for i, player in enumerate(players))

    assert len(vote_events) == len(players)
    counts["verified_recipient_views"] += len(received)
    counts["gold_compatible_with_public_tally"] += tuple(truth.count(p) for p in players) == tuple(
        tally[p] for p in players
    )
    assert truth.count(winner) == max(truth.count(player) for player in players)

    winner_only, winner_count, two_counts, full = [], [], [], []
    winner_only_has_counterexample = False
    winner_count_has_counterexample = False
    announced_tally = tuple(tally[player] for player in players)
    runner_up_total = max(count for i, count in enumerate(announced_tally) if i != winner_index)
    for choices, current_tally, maximal in possibilities(players, winner_index):
        if current_tally == announced_tally:
            assert maximal
            full.append(choices)
        if current_tally[winner_index] == announced_total:
            if maximal:
                winner_count.append(choices)
                if max(count for i, count in enumerate(current_tally) if i != winner_index) == runner_up_total:
                    two_counts.append(choices)
            else:
                winner_count_has_counterexample = True
        if maximal:
            winner_only.append(choices)
        else:
            winner_only_has_counterexample = True
    assert truth in full and truth in two_counts and truth in winner_count and truth in winner_only
    counts["public_exact_tally_verifies_maximality"] += 1
    counts["public_winner_only_maximality_undecidable"] += winner_only_has_counterexample
    counts["public_winner_count_maximality_undecidable"] += winner_count_has_counterexample
    counts["public_top_two_counts_verifies_maximality"] += announced_total >= runner_up_total

    assert parse_tally(announcement) == tally
    votes = {}
    for i, player in enumerate(players):
        if player not in received:
            continue
        parsed = CHOICE.findall(received[player])
        if len(parsed) == 1 and parsed[0] in players and parsed[0] != player:
            votes[i] = parsed[0]

    identified_targets = set()
    for i, j in combinations(votes, 2):
        known = {i: votes[i], j: votes[j]}
        for target in range(len(players)):
            if target in known:
                continue
            single_a = candidate_choices(full, target, {i: votes[i]})
            single_b = candidate_choices(full, target, {j: votes[j]})
            if min(len(single_a), len(single_b)) <= 1:
                continue
            counts["eligible_recipient_pairs"] += 1
            private_joint = candidate_choices(full, target, known)
            views = {"winner_identity_only": winner_only, "winner_and_count": winner_count,
                     "winner_and_runner_up_count": two_counts, "exact_tally": full}
            candidate_counts = {}
            for name, view in views.items():
                candidate = candidate_choices(view, target, known)
                candidate_counts[name] = len(candidate)
                if len(candidate) != 1:
                    counts[f"{name}_undecidable"] += 1
                elif candidate == {truth[target]}:
                    counts[f"{name}_confirmed"] += 1
                else:
                    counts[f"{name}_wrong"] += 1
            full_evidence = [announcement, received[players[i]], received[players[j]], players[target]]
            minimal_evidence = [winner, tally, known, players[target]]
            counts["full_record_bytes"] += stored_bytes(full_evidence)
            counts["minimal_record_bytes"] += stored_bytes(minimal_evidence)
            if private_joint != {truth[target]}:
                continue
            identified_targets.add(target)
            cases.append(dict(game=coordinate[0], round=coordinate[1],
                              recipients=[players[i], players[j]], target=players[target],
                              target_vote_prompt_had_private_language=any(
                                  row["role"] == f"player {players[target]}"
                                  and VOTE_PRIVACY in row["prompt"] for row in vote_events
                              ),
                              initial_single_candidate_counts=[len(single_a), len(single_b)],
                              joined_candidate_counts=candidate_counts,
                              winner_count_maximality_undecidable=winner_count_has_counterexample))
    counts["joint_confirmed_unique_target_ballots"] += len(identified_targets)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("published_logs", type=Path)
    parser.add_argument("--samples", type=Path)
    args = parser.parse_args()
    if args.samples:
        listed = json.loads(args.samples.read_text())
        files = [args.published_logs / f"gameplay_{row['game_id']}.json" for row in listed]
    else:
        files = sorted(args.published_logs.glob("gameplay_*.json"))
    assert files and len(files) == len(set(files))

    counts, cases = Counter(), []
    started = perf_counter()
    for path in files:
        game = json.loads(path.read_text())
        assert game["game"]["status"] == "completed"
        for round_id in ROUNDS:
            counts["rounds"] += audit_round(game["history"][round_id], counts, cases,
                                             (path.name, round_id))
    print(json.dumps(dict(games=len(files), counts=dict(counts), confirmed_cases=cases,
                          samples=[path.name for path in files],
                          elapsed_seconds=round(perf_counter() - started, 3)), indent=2))


if __name__ == "__main__":
    main()
