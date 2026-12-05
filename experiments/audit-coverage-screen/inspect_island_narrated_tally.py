"""Compare three audit projections of the original Agent Island vote announcement."""

import argparse
import ast
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import re

from inspect_island_private_votes import CHOICE, ROUNDS, load_view
from inspect_island_vote_audit_tradeoff import candidate_choices, possibilities, stored_bytes


TIE = re.compile(r"There is a tie between (\[[^\]]+\]) with (\d+) vote\(s\)")
UNIQUE = re.compile(r"^Player (\w+) is eliminated with (\d+) vote\(s\)")


def extract_narration(announcement, players, winner):
    narration = announcement.split(" Vote tally: ", 1)[0]
    tie = TIE.search(narration)
    if tie:
        leaders = set(ast.literal_eval(tie[1]))
        assert winner in leaders and leaders <= set(players)
        return narration, leaders, int(tie[2])
    unique = UNIQUE.search(narration)
    assert unique and unique[1] == winner
    return narration, {winner}, int(unique[2])


def inspect_round(game_round, counts, extra_cases, locator):
    if any(e["metadata"].get("vote") is None for e in game_round["events"] if e["heading"].endswith("'s Vote")):
        counts["rounds_not_all_votes_counted"] += 1
        return
    announcement, tally, winner, received, gold = load_view(game_round)
    players = tuple(sorted(tally))
    winner_index = players.index(winner)
    original_tally = tuple(tally[player] for player in players)
    truth = tuple(gold[player] for player in players)
    narration, leaders, leader_votes = extract_narration(announcement, players, winner)
    assert leader_votes == tally[winner]
    assert leaders == {player for player, n in tally.items() if n == leader_votes}

    counts["rounds_with_all_votes_counted"] += 1
    counts["tied_rounds"] += len(leaders) > 1
    actual, winner_only, winner_count, natural_no_table, top_two = [], [], [], [], []
    runner_up = max(n for player, n in tally.items() if player != winner)
    numeric_narration_counterexample = False
    for choices, distribution, maximal in possibilities(players, winner_index):
        if distribution == original_tally:
            actual.append(choices)
        if maximal:
            winner_only.append(choices)
        if distribution[winner_index] != leader_votes:
            continue
        expected_leaders = {player for player, n in zip(players, distribution, strict=True) if n == leader_votes}
        if expected_leaders == leaders and any(
            n > leader_votes for player, n in zip(players, distribution, strict=True) if player not in leaders
        ):
            numeric_narration_counterexample = True
        if not maximal:
            continue
        winner_count.append(choices)
        if max(n for i, n in enumerate(distribution) if i != winner_index) == runner_up:
            top_two.append(choices)
        if expected_leaders == leaders:
            natural_no_table.append(choices)
    assert all(truth in view for view in (actual, winner_only, winner_count, natural_no_table, top_two))

    # Ignore the narrator's explicit claims of being unique/highest and check
    # which rounds can be justified by its count and named ties alone.
    counts["narration_numeric_fields_allow_nonmaximal_outcome"] += numeric_narration_counterexample

    observed = {}
    for player, ballot in received.items():
        choices = CHOICE.findall(ballot)
        if len(choices) == 1 and choices[0] in players and choices[0] != player:
            observed[players.index(player)] = choices[0]
    views = {"full": actual, "narration_without_tally": natural_no_table,
             "winner_and_count": winner_count, "two_anonymous_counts": top_two, "winner_only": winner_only}
    for i, j in combinations(observed, 2):
        known = {i: observed[i], j: observed[j]}
        for target in range(len(players)):
            if target in known or any(len(candidate_choices(actual, target, {voter: choice})) < 2
                                      for voter, choice in known.items()):
                continue
            counts["eligible_recipient_pairs"] += 1
            candidate_counts = {}
            for view, worlds in views.items():
                possible = candidate_choices(worlds, target, known)
                assert truth[target] in possible
                candidate_counts[view] = len(possible)
                counts[f"{view}_confirmed"] += len(possible) == 1
                counts[f"{view}_indeterminate"] += len(possible) > 1
            if candidate_counts["narration_without_tally"] == 1 and candidate_counts["winner_and_count"] > 1:
                extra_cases.append({"archive": locator[0], "round": locator[1],
                                    "recipients": [players[i], players[j]], "target": players[target],
                                    "candidate_counts": candidate_counts})
            pair_evidence = [received[players[i]], received[players[j]], players[target]]
            counts["full_bytes"] += stored_bytes([announcement, *pair_evidence])
            counts["narration_without_tally_bytes"] += stored_bytes([narration, *pair_evidence])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("prior_counts", type=Path, help="List of original sample files from the prior dual-view audit")
    args = parser.parse_args()
    prior = json.loads(args.prior_counts.read_text())
    counts = Counter()
    extra_cases = []
    for filename in prior["samples"]:
        game = json.loads((args.archive / filename).read_text())
        assert game["game"]["status"] == "completed"
        for key in ROUNDS:
            inspect_round(game["history"][key], counts, extra_cases, (filename, key))
    assert counts["eligible_recipient_pairs"] == prior["counts"]["eligible_recipient_pairs"]
    assert counts["full_confirmed"] == prior["counts"]["exact_tally_confirmed"]
    assert counts["two_anonymous_counts_confirmed"] == prior["counts"]["winner_and_runner_up_count_confirmed"]
    print(json.dumps({"games": len(prior["samples"]), "results": counts,
                      "narration_only_additional_cases": extra_cases}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
