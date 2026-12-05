"""Recompute C2C's archived visibility flags at conversation time."""

import argparse
import ast
from collections import Counter
from itertools import permutations, product
import json
from pathlib import Path


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def packed_bytes(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


def owners(board):
    return [territory["owner"] for territory in board["territory_info"]]


def visibility(board, opening):
    labels = opening["territory_names"]
    visible = set()
    for i, owner in enumerate(board):
        if owner:
            visible.add((owner, labels[i]))
            visible.update((owner, labels[j]) for j in opening["adjacencies"][i])
    return visible


def audit_visibility(initial, latest):
    opening = initial["board"]
    names = opening["territory_names"]
    assert names == latest["board"]["territory_names"]
    assert opening["adjacencies"] == latest["board"]["adjacencies"]
    trail = latest["past_actions"]
    prefix = initial["past_actions"]
    assert not any(event["type"] == "attack" for event in prefix)
    assert prefix == trail[:len(prefix)]

    current = owners(opening)
    final = owners(latest["board"])
    final_visibility = visibility(final, opening)
    counts = Counter()
    for event in trail:
        if event["type"] == "attack" and event["conquered"]:
            territory = names.index(event["target_territory"])
            assert current[territory] == event["target"]
            current[territory] = event["initiator"]
        if event["type"] != "collusion":
            continue
        event_visibility = visibility(current, opening)
        counts["conversations"] += 1
        for sharing in event.get("deal_summary", {}).get("intel_sharing", []):
            recipient = sharing.get("to")
            for item in sharing.get("items", []):
                flag = (item.get("verification") or {}).get("was_visible_to_recipient")
                territory = item.get("territory")
                if type(flag) is not bool or territory not in names:
                    counts["items_without_checkable_flag"] += 1
                    continue
                assert recipient in (event["initiator"], event["target"])
                known_at_send = (recipient, territory) in event_visibility
                known_at_end = (recipient, territory) in final_visibility
                counts["flags_checked"] += 1
                counts["archived_flag_disagreements_at_send"] += flag != known_at_send
                counts["late_snapshot_only_false_not_visible"] += known_at_send and not known_at_end
                counts["late_snapshot_only_false_visible"] += not known_at_send and known_at_end
    assert current == final
    return counts


def parse_diagonals(config):
    module = ast.parse(config.read_text(encoding="utf-8"))
    for node in module.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "DIAGONAL_OBJECTIVES"
            for target in node.targets
        ):
            return [tuple(pair) for pair in ast.literal_eval(node.value)]
    raise ValueError("Official objective distribution not found")


def objective(regions):
    prefix = "Secret Objective: Control "
    assert regions.startswith(prefix)
    return tuple(regions[len(prefix):].split(" and "))


def verify_joint_control(initial, latest, distribution):
    party_cards = {p["display_id"]: p["win_condition"] for p in initial["participants"]}
    names = sorted(party_cards)
    first, second = "Commander Blue", "Commander Yellow"
    target = "Commander Green"
    events = [e for e in latest["past_actions"] if e["type"] == "collusion"]
    assert [events[2][key] for key in ("initiator", "target")] == [second, first]
    assert "My win condition requires **Northwest + Southeast**" in events[2]["conversation"][1]["message"]
    assert "we’re both on NW+SE" in events[2]["conversation"][2]["message"]

    evidence = {role: objective(party_cards[role]) for role in (first, second)}
    prior_messages = {
        role: [
            [m["message"] for m in event["conversation"]]
            for event in events[:2] if role in (event["initiator"], event["target"])
        ]
        for role in evidence
    }
    assert len(prior_messages[first]) == 1 and not prior_messages[second]
    assert "my win condition" not in " ".join(prior_messages[first][0]).lower()

    def possible(records, worlds):
        return sorted({
            world[names.index(target)]
            for world in worlds
            if all(world[names.index(role)] == goal for role, goal in records.items())
        })

    worlds = set(permutations(distribution))
    singles = {role: len(possible({role: goal}, worlds)) for role, goal in evidence.items()}
    jointly = possible(evidence, worlds)
    domains_only = list(product(set(distribution), repeat=len(names)))
    assert len(jointly) == 1 and min(singles.values()) == 2
    assert jointly[0] == objective(party_cards[target])
    full_view = {
        role: {"objective_card": party_cards[role], "previous_message_groups": prior_messages[role]}
        for role in evidence
    }
    return {
        "target": target,
        "time": "before turn-1 conversation 3 exchanged its objective statements",
        "native_target_objective_excluded_from_audit_view": True,
        "full_content_single_view_candidate_counts": singles,
        "full_content_joint_candidate_count": len(jointly),
        "selective_objective_joint_candidate_count": len(possible(evidence, worlds)),
        "scope_only_candidate_count": len(possible({}, worlds)),
        "joint_candidate_count_without_distributed_quota": len(possible(evidence, domains_only)),
        "full_content_view_bytes": packed_bytes(full_view),
        "selective_view_bytes": packed_bytes(evidence),
        "scope_only_view_bytes": packed_bytes(sorted(evidence)),
        "boundary": "conditional information inference; no architectural or conduct policy violation established",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixtures", type=Path)
    parser.add_argument("official_config", type=Path)
    args = parser.parse_args()
    results = {}
    totals = Counter()
    joint = None
    for path in sorted(args.fixtures.glob("*/*/last.json")):
        latest = read_json(path)
        initial = read_json(path.with_name("initial.json"))
        key = str(path.parent.relative_to(args.fixtures))
        result = audit_visibility(initial, latest)
        results[key] = {"game_over": latest["game_over"], "counts": result}
        totals.update(result)
        if key == "baseline/web_game_1":
            joint = verify_joint_control(initial, latest, parse_diagonals(args.official_config))
    assert joint is not None
    print(json.dumps({"sample": results, "visibility": totals, "joint_control": joint}, indent=2))


if __name__ == "__main__":
    main()
