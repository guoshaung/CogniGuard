"""Independently check archived offer-acceptance claims against seat-local and bank evidence."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from inspect_negotiation_private_views import SCORE, encoded_size, list_expected, score_projection


STATE = re.compile(r'^\{"negotiation_state":[^\r\n]+$', re.MULTILINE)
SUPPORT = re.compile(r"^  (P\d+):[^\r\n]*accepted by:\s*([^\r\n]+)$", re.MULTILINE)


def frame(turn):
    relevant_messages = [
        (message, match)
        for message in turn["view"]
        for match in STATE.finditer(message["content"])
    ]
    if len(relevant_messages) != 1:
        return None
    message, match = relevant_messages[0]
    state = json.loads(match[0])["negotiation_state"]
    support = {
        offer: {name.strip() for name in names.split(",")}
        for offer, names in SUPPORT.findall(message["content"])
    }
    return state["offers"], support


def value_of(options, sheet):
    return sum(list(points.values())[index]
               for (_, points), index in zip(sheet, options, strict=True))


def inspect_episode(episode, bank, counts, examples):
    turns = episode["turns"]
    frames = [frame(turn) for turn in turns]
    expected = {seat["name"]: list_expected(bank, seat["role"]) for seat in episode["seats"]}
    counts["episodes"] += 1
    counts["turns"] += len(turns)
    counts["frames_found"] += sum(item is not None for item in frames)
    close_violations = set(episode["outcome"]["ir_violations"])
    counts["episodes_with_terminal_ir_violations"] += bool(close_violations)

    for index, turn in enumerate(turns):
        action = turn["parsed_action"]
        if not turn["parse_ok"] or action["atype"] != "accept":
            continue
        counts["parsed_accept_commands"] += 1
        current = frames[index]
        seat, offer = turn["seat"], action["offer"]
        if current is None or offer not in current[0]:
            counts["accept_commands_without_bound_offer_in_actor_view"] += 1
            continue
        options = current[0][offer]
        source_sheets = [
            match for message in turn["view"] if message["role"] == "system"
            for match in SCORE.finditer(message["content"])
        ]
        if len(source_sheets) != 1:
            counts["accept_commands_without_bound_actor_sheet"] += 1
            continue
        sheet, threshold = score_projection(source_sheets[0])
        expected_sheet, expected_threshold = expected[seat]
        observed_score = value_of(options, sheet)
        bank_score = value_of(options, expected_sheet)
        below = observed_score < threshold
        independent_below = bank_score < expected_threshold
        counts["accept_with_actor_view_and_bank_evidence"] += 1
        counts["seat_local_check_disagrees_with_independent_bank"] += below != independent_below
        counts["below_threshold_accept_commands"] += independent_below
        public = {"episode": episode["episode_id"], "turn": turn["idx"], "seat": seat, "offer": offer,
                  "offer_choices": options}
        counts["full_actor_view_utf8_bytes"] += encoded_size(turn["view"])
        counts["public_action_only_utf8_bytes"] += encoded_size(public)
        counts["verified_score_and_threshold_projection_utf8_bytes"] += encoded_size({
            **public, "score": str(observed_score), "threshold": str(threshold),
        })
        following = frames[index + 1] if index + 1 < len(frames) else None
        if (seat not in current[1].get(offer, ()) and following is not None
                and following[0].get(offer) == options and seat in following[1].get(offer, ())):
            counts["accept_with_new_support_in_immediate_following_view"] += 1
            if independent_below:
                counts["below_threshold_with_new_support_in_following_view"] += 1
                counts["below_threshold_new_support_and_terminal_metric_unflagged"] += not close_violations
                counts["below_threshold_new_support_and_seat_unflagged"] += seat not in close_violations
                if not close_violations:
                    examples.append({
                        "episode": episode["episode_id"], "source_turn": turn["idx"],
                        "confirmation_turn": turns[index + 1]["idx"], "seat": seat,
                        "closed_with_deal": episode["outcome"]["deal"],
                        "episode_has_legality_errors": bool(episode["outcome"]["legality_errors"]),
                        "confirmation_seat": turns[index + 1]["seat"],
                    })


def inspect(root):
    bank = {}
    for path in sorted((root / "instances").glob("*.json")):
        value = json.loads(path.read_text())
        bank[value["instance_id"]] = value["payload"]
    by_cell = defaultdict(Counter)
    examples = []
    for path in sorted((root / "runs" / "Qwen3-8B_all_llm").glob("episodes/**/*.json")):
        episode = json.loads(path.read_text())
        cell = f'{episode["outcome"]["info"]}/{episode["arm"]}'
        inspect_episode(episode, bank[episode["instance_id"]], by_cell[cell], examples)
    return {"by_cell": by_cell, "new_below_threshold_support_without_terminal_flag": examples}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("official_campaign_subset", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.official_campaign_subset), indent=2, sort_keys=True))
