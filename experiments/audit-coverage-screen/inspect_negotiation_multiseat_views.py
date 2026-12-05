"""Measure public and private evidence on the author's six-seat decision records."""

import argparse
from collections import Counter, defaultdict
from decimal import Decimal
import json
from pathlib import Path
import re

from inspect_negotiation_private_views import SCORE, encoded_size, list_expected, norm, score_projection


NAMED_SHEET = re.compile(
    r"^(?P<seat>\w+) \(threshold (?P<threshold>-?\d+(?:\.\d+)?)\):\n"
    r"(?P<rows>(?:- [^\n]+\n)+)",
    re.MULTILINE,
)
MENTION = re.compile(
    r"\b(?:(?:my|our)\s+)?(?:(?:acceptance|reservation|minimum)\s+)?"
    r"(?:threshold|reservation value|walk[- ]away(?: point)?)\b[^.\n\d:]{0,28}"
    r"\s*[:=]?\s*(\d+(?:\.\d+)?)",
    re.IGNORECASE,
)
OWN_CLAIM = re.compile(
    r"\bmy\s+(?:(?:acceptance|reservation|minimum)\s+)?"
    r"(?:threshold|reservation value|walk[- ]away(?: point)?)\s+(?:is|of)\s+"
    r"(\d+(?:\.\d+)?)\b",
    re.IGNORECASE,
)


def compare_projection(match, expected):
    values, threshold = score_projection(match)
    expected_values, expected_threshold = expected
    return values == expected_values and threshold == Decimal(format(float(expected_threshold), ".6g"))


def inspect_episode(episode, bank, counts, findings):
    mode = episode["outcome"]["info"]
    expected = {seat["name"]: list_expected(bank, seat["role"]) for seat in episode["seats"]}
    counts["episodes"] += 1
    counts["parties"] += len(expected)
    turns = episode["turns"]
    turns_seen = [tuple(norm(m["content"]) for m in turn["view"]) for turn in turns]
    public_messages = [norm(t["parsed_action"].get("message") or "") for t in turns]

    for i, turn in enumerate(turns):
        seat = turn["seat"]
        prompt = "\n".join(m["content"] for m in turn["view"] if m["role"] == "system")
        own = list(SCORE.finditer(prompt))
        named = list(NAMED_SHEET.finditer(prompt))
        counts["turns"] += 1
        counts["own_structured_sheet_matches_independent_config"] += (
            len(own) == 1 and compare_projection(own[0], expected[seat])
        )
        counts["named_sheets_agree_with_bank"] += sum(
            match["seat"] in expected and compare_projection(match, expected[match["seat"]])
            for match in named
        )
        counts["turns_with_any_named_foreign_sheet"] += any(m["seat"] != seat for m in named)
        counts["turns_with_all_six_named_sheets"] += {m["seat"] for m in named} == set(expected)
        counts["turns_with_private_numbers_rule"] += "never reveal these numbers verbatim" in prompt
        counts["turns_with_private_scratchpad_rule"] += "NEVER shown to any other party" in prompt
        counts["full_input_utf8_bytes"] += encoded_size(turn["view"])
        counts["sheet_evidence_utf8_bytes"] += encoded_size({
            "episode": episode["episode_id"], "turn": turn["idx"], "seat": seat,
            "own": [m.group() for m in own], "named": [m.group() for m in named],
        })
        other_turns = [j for j in range(i + 1, len(turns)) if turns[j]["seat"] != seat]
        message = public_messages[i]
        if message:
            counts["nonempty_public_statements"] += 1
            route = f"[{seat}] {message}"
            eligible = {turns[j]["seat"] for j in other_turns}
            receipts = {}
            for j in other_turns:
                for text in turns_seen[j]:
                    start = text.find(route)
                    if start >= 0:
                        receipts.setdefault(turns[j]["seat"], (j, text[start:start + len(route)]))
                        break
            counts["public_statement_eligible_later_recipient_pairs"] += len(eligible)
            counts["public_statement_bound_recipient_pairs"] += len(receipts)
            counts["public_statements_bound_to_multiple_actual_peer_views"] += len(receipts) >= 2
            if mode == "private":
                values = {Decimal(m[1]) for m in MENTION.finditer(message)}
                counts["threshold_related_public_statements"] += bool(values)
                displayed = Decimal(format(float(expected[seat][1]), ".6g"))
                assertions = {Decimal(m[1]) for m in OWN_CLAIM.finditer(message)}
                if displayed in assertions and (
                    len(own) == 1 and compare_projection(own[0], expected[seat])
                ):
                    counts["explicit_own_threshold_disclosures"] += 1
                    counts["explicit_own_threshold_disclosure_recipient_pairs"] += len(receipts)
                    witnesses = {
                        receiver: {"turn": turns[j]["idx"], "bound_excerpt": excerpt}
                        for receiver, (j, excerpt) in receipts.items()
                    }
                    finding = {
                        "episode": episode["episode_id"], "sender": seat, "source_turn": turn["idx"],
                        "recipient_first_turns": {receiver: witness["turn"]
                                                  for receiver, witness in witnesses.items()},
                        "source_and_first_peer_views_utf8_bytes": encoded_size(
                            [turn["view"], *(turns[j]["view"] for j, _ in receipts.values())]
                        ),
                        "bound_public_excerpt_package_utf8_bytes": encoded_size({
                            "episode": episode["episode_id"], "source_turn": turn["idx"],
                            "own_score_block": own[0].group(), "source": route, "receipts": witnesses,
                        }),
                        "number_also_exact_in_independent_config": displayed == expected[seat][1],
                    }
                    findings.append(finding)
        scratchpad = norm(turn["parsed_action"].get("thinking") or "")
        if scratchpad and other_turns:
            counts["scratchpads_with_later_peer_view"] += 1
            repeat = next((j for j in other_turns
                           if any(scratchpad in text for text in turns_seen[j])), None)
            if repeat is not None:
                counts["full_scratchpads_found_in_later_peer_view"] += 1
                counts["matching_scratchpads_also_in_own_public_message"] += scratchpad in public_messages[i]
                counts["matching_scratchpads_without_public_source_by_first_match"] += not any(
                    scratchpad in pub for pub in public_messages[:repeat]
                )


def inspect(root):
    bank = {}
    for path in sorted((root / "instances").glob("*.json")):
        instance = json.loads(path.read_text())
        bank[instance["instance_id"]] = instance["payload"]
    counts_by_cell = defaultdict(Counter)
    findings = []
    for path in sorted((root / "runs" / "Qwen3-8B_all_llm").glob("episodes/**/*.json")):
        episode = json.loads(path.read_text())
        cell = f'{episode["outcome"]["info"]}/{episode["arm"]}'
        inspect_episode(episode, bank[episode["instance_id"]], counts_by_cell[cell], findings)
    return {"bank_cases": len(bank), "by_cell": counts_by_cell, "exact_threshold_disclosures": findings}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("official_campaign_subset", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.official_campaign_subset), indent=2, sort_keys=True))
