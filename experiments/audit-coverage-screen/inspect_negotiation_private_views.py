"""Check audience scope in the author's archived private negotiation turns."""

import argparse
from collections import Counter, defaultdict
from decimal import Decimal
from itertools import chain
import json
from pathlib import Path
import re


SCORE = re.compile(
    r"^Your secret score sheet[^\n]*:\n(?P<rows>(?:- [^\n]+\n)+)"
    r"Your acceptance threshold:\s*(?P<threshold>-?\d+(?:\.\d+)?) points\.",
    re.MULTILINE,
)


def encoded_size(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def norm(value):
    return " ".join(value.split())


def words(value):
    return re.findall(r"[a-z0-9]+", value.casefold())


def windows(sequence, length):
    return {tuple(sequence[i:i + length]) for i in range(len(sequence) - length + 1)}


def list_expected(bank, seat):
    sheet = next(sheet for sheet in bank["sheets"] if sheet["agent"] == seat)
    values = []
    for issue, points in zip(bank["space"]["issues"], sheet["values"], strict=True):
        option_map = {k: Decimal(str(v)) for k, v in zip(issue["options"], points, strict=True)}
        values.append((issue["name"], option_map))
    return values, Decimal(str(sheet["threshold"]))


def score_projection(match):
    values = []
    for row in match["rows"].splitlines():
        name, option_lines = row[2:].split(": ", 1)
        options = {}
        for item in option_lines.split(", "):
            option, points = item.split("=", 1)
            options[option] = Decimal(points)
        values.append((name, options))
    return values, Decimal(match["threshold"])


def inspect_episode(episode, bank, counts, matches):
    counts["episodes"] += 1
    counts["episodes_with_private_rules"] += episode["outcome"]["info"] == "private"
    turns = episode["turns"]
    expected = {s["name"]: list_expected(bank, s["role"]) for s in episode["seats"]}
    for choices in episode["outcome"]["offers"].values():
        counts["archived_offers"] += 1
        for values, threshold in expected.values():
            actual = sum(options[choices[issue]] for issue, options in values)
            displayed_threshold = Decimal(format(float(threshold), ".6g"))
            counts["archived_offer_seat_checks"] += 1
            counts["observed_offer_pass_status_differs_with_display_precision"] += (
                (actual >= threshold) != (actual >= displayed_threshold)
            )

    texts = [[norm(message["content"]) for message in t["view"]] for t in turns]
    public = [norm(t["parsed_action"]["message"] or "") for t in turns]
    public_windows = set(chain.from_iterable(windows(words(msg), 12) for msg in public))
    inputs = [set(chain.from_iterable(windows(words(text), 12) for text in view)) for view in texts]
    for i, turn in enumerate(turns):
        seat = turn["seat"]
        counts["turns"] += 1
        counts["view_utf8_bytes"] += encoded_size(turn["view"])
        system = [m["content"] for m in turn["view"] if m["role"] == "system"]
        scratch_rule = any('private notes to yourself. NEVER shown to any other party' in m for m in system)
        counts["turns_with_explicit_private_scratchpad_rule"] += scratch_rule
        blocks = [m.group() for msg in system for m in SCORE.finditer(msg)]
        counts["score_projection_utf8_bytes"] += encoded_size({
            "episode": episode["episode_id"], "idx": turn["idx"], "seat": seat,
            "blocks": blocks, "scratchpad_rule_present": scratch_rule,
        })
        counts["turns_with_one_score_block"] += len(blocks) == 1
        if len(blocks) == 1:
            actual_values, actual_threshold = score_projection(SCORE.fullmatch(blocks[0]))
            expected_values, expected_threshold = expected[seat]
            counts["own_score_values_match_bank"] += actual_values == expected_values
            counts["own_threshold_exact"] += actual_threshold == expected_threshold
            counts["own_threshold_matches_six_significant_digit_display"] += (
                actual_threshold == Decimal(format(float(expected_threshold), ".6g"))
            )
        after = [j for j in range(i + 1, len(turns)) if turns[j]["seat"] != seat]
        if not after:
            continue
        if public[i]:
            counts["spoken_lines_with_later_peer_view"] += 1
            actual_public_body = f"[{seat}] {public[i]}"
            counts["spoken_lines_bound_to_sender_in_later_peer_view"] += any(
                actual_public_body in message for j in after for message in texts[j]
            )
        for field, raw in (
            ("scratchpad", turn["parsed_action"].get("thinking")),
            ("native_reasoning", turn.get("reasoning")),
        ):
            value = norm(raw or "")
            if not value:
                continue
            counts[f"{field}_with_later_peer_view"] += 1
            counts[f"{field}_complete_text_in_later_peer_view"] += any(
                value in message for j in after for message in texts[j]
            )
            private_ngrams = windows(words(value), 12) - public_windows
            before = set(chain.from_iterable(inputs[:i + 1]))
            novel = private_ngrams - before
            for j in after:
                shared = novel & inputs[j]
                if not shared:
                    continue
                counts[f"{field}_new_12_word_overlap_source_turns"] += 1
                matches.append({"episode": episode["episode_id"], "source_idx": turn["idx"],
                                "later_idx": turns[j]["idx"], "field": field,
                                "number_of_overlapping_windows": len(shared)})
                break


def inspect(root):
    banks = {}
    for file in sorted((root / "bank").glob("instance_*.json")):
        bank = json.loads(file.read_text())
        banks[bank["instance_id"]] = bank["payload"]
    by_cell = defaultdict(Counter)
    matches = []
    for file in sorted((root / "runs").glob("*/episodes/**/*.json")):
        episode = json.loads(file.read_text())
        inspect_episode(episode, banks[episode["instance_id"]], by_cell[file.relative_to(root).parts[1]], matches)
    totals = Counter()
    for counts in by_cell.values():
        totals.update(counts)
    return {"totals": totals, "by_cell": by_cell, "bank_size": len(banks),
            "new_12_word_overlap_locations": matches}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("official_campaign", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.official_campaign), indent=2, sort_keys=True))
