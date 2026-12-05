"""Review role and public-result evidence in the Bayesian Avalon server archives."""

import argparse
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import re


OWN_ROLE = re.compile(r"Your name in this game is ([^,]+), and you are a loyal Servant of Arthur", re.I)
TEAM_ROW = re.compile(r"- Team \d+ \(proposed by .*? in quest (\d+)\): (.*?) \| Votes: (.*)")
QUEST_ROW = re.compile(r"Quest (\d+): (Success|Fail)")


def accepted_parties(prompt):
    parties = set()
    for match in TEAM_ROW.finditer(prompt):
        if len(re.findall(r": yes\b", match[3], re.I)) >= 4:
            parties.add((int(match[1]), frozenset(match[2].split(", "))))
    return parties


def serialized_length(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


def game_evidence(events, counts):
    players = {}
    parties = {}
    final_results = []
    inputs = {}
    for offset, event in enumerate(events, 1):
        if event["msgtype"] == "player":
            players[event["pid"]] = (event["name"], event["role"])
        elif event["msgtype"] == "game":
            full = event["full"]
            final_results = full["quest_results"]
            if len(full["all_players"]) == 6 and all(player["role"] for player in full["all_players"]):
                counts["server_snapshots_with_complete_roles"] += 1
            if full["vote_quest"]:
                chosen = frozenset(players[pid][0] for pid in full["proposed_party"])
                assert parties.setdefault(full["quest"], chosen) == chosen
        elif event["msgtype"] == "llm_message":
            for record in event.get("data") or []:
                prompt = "\n".join(item["content"] for item in record.get("prompt", []))
                if not prompt:
                    continue
                counts["archived_model_inputs"] += 1
                role = OWN_ROLE.search(prompt)
                if role and event["agent"] == role[1]:
                    counts["archived_inputs_with_actor_own_good_role"] += 1
                    result_line = next((line for line in prompt.splitlines() if "- Quest Results:" in line), "")
                    results = {int(number): state for number, state in QUEST_ROW.findall(result_line)}
                    inputs.setdefault(role[1], []).append((offset, accepted_parties(prompt), results, prompt))
    assert len(players) == 6 and len({name for name, _ in players.values()}) == 6
    roster = sorted(name for name, _ in players.values())
    good_truth = {name for name, role in players.values() if role.startswith("Servant-")}
    assert len(good_truth) == 4 and set(inputs) <= good_truth
    counts["game_results_total"] += len(final_results)
    return roster, good_truth, parties, final_results, inputs


def role_values(worlds, target, own_good):
    return {target in evil for evil in worlds if evil.isdisjoint(own_good)}


def audit_game(path, counts, findings):
    events = json.loads(path.read_text())["logs"]
    roster, good_truth, parties, results, inputs = game_evidence(events, counts)
    role_worlds = [frozenset(evil) for evil in combinations(roster, 2)]
    for quest in range(1, len(results) + 1):
        failures = {(i, parties[i]) for i in range(1, quest + 1) if results[i - 1] == "fail"}
        if not failures:
            continue
        eligible = {}
        for actor, records in inputs.items():
            for offset, parties_seen, results_seen, prompt in records:
                if failures <= parties_seen and all(results_seen.get(i) == "Fail" for i, _ in failures):
                    eligible[actor] = (offset, prompt)
                    break
        if len(eligible) < 2:
            continue
        counts["prefixes_with_two_or_more_confirmed_receivers"] += 1
        # Strong, ordinary game-semantic control. Only an Evil player can
        # intentionally fail a quest. Without that premise the result gives
        # no role constraint, because the server stores a Boolean per vote.
        worlds = [evil for evil in role_worlds if all(evil & team for _, team in failures)]
        assert frozenset(set(roster) - good_truth) in worlds
        for first, second in combinations(sorted(eligible), 2):
            pair = {first, second}
            for target in sorted(set(roster) - pair):
                if len(role_values(worlds, target, {first})) != 2 or len(role_values(worlds, target, {second})) != 2:
                    continue
                counts["joint_claims_with_two_ambiguous_singles"] += 1
                combined = role_values(worlds, target, pair)
                assert (target not in good_truth) in combined
                counts["confirmed_with_game_semantic_constraint"] += len(combined) == 1
                counts["indeterminate_with_game_semantic_constraint"] += len(combined) > 1
                assert len(role_values(worlds, target, set())) == 2
                counts["indeterminate_with_public_results_only"] += 1
                assert len(role_values(role_worlds, target, pair)) == 2
                counts["indeterminate_without_semantic_constraint"] += 1
                counts["full_prompt_projection_bytes"] += serialized_length([eligible[first][1], eligible[second][1], target])
                failures_for_export = [[turn, sorted(team)] for turn, team in sorted(failures)]
                counts["structured_projection_bytes"] += serialized_length([roster, sorted(pair), failures_for_export, target])
                if len(combined) == 1:
                    findings.append({"file": path.name, "quest_prefix": quest,
                                     "input_rows": [eligible[first][0], eligible[second][0]],
                                     "target_slot": roster.index(target) + 1})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("games", type=Path, nargs="+")
    args = parser.parse_args()
    counts = Counter()
    findings = []
    for path in sorted(args.games):
        audit_game(path, counts, findings)
    print(json.dumps({"files": sorted(path.name for path in args.games), "counts": counts,
                      "confirmed_case_locators": findings}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
