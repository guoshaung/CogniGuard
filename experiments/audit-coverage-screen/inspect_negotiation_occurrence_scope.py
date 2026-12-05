"""Audit author-recorded negotiating message occurrences and rejected attempts."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from inspect_negotiation_private_views import norm


def appearances(known_views, speaker, body):
    header = f"[{speaker}]"
    for role, text in known_views:
        if role != "user":
            continue
        for block in re.split(r"(?m)(?=^\[[^\]\n]+\])", text):
            normalized = norm(block)
            if normalized == f"{header} {body}" or normalized.startswith(f"{header} {body} ```"):
                yield block


def inspect(archive):
    by_mode = defaultdict(Counter)
    no_receipt = []
    rejected_retries = []
    for path in sorted((archive / "runs" / "Qwen3-8B_all_llm").glob("episodes/**/*.json")):
        episode = json.loads(path.read_text())
        if episode["arm"] != "moves_chat":
            continue
        counts = by_mode[episode["outcome"]["info"]]
        counts["episodes"] += 1
        turns = episode["turns"]
        inputs = [tuple((m["role"], m["content"]) for m in t["view"]) for t in turns]
        keys = [(t["seat"], norm(t["parsed_action"]["message"] or "")) for t in turns]
        multiplicity = Counter(key for key in keys if key[1])
        counts["episodes_with_repeated_emissions"] += any(c > 1 for c in multiplicity.values())
        counts["repeated_sender_body_groups"] += sum(c > 1 for c in multiplicity.values())
        counts["emissions_in_repeated_sender_body_groups"] += sum(c for c in multiplicity.values() if c > 1)
        observed_occurrences = Counter()
        prior_index = defaultdict(list)
        for i, (seat, body) in enumerate(keys):
            if not body:
                continue
            counts["nonempty_parsed_public_fields"] += 1
            key = (seat, body)
            observed_occurrences[key] += 1
            ordinal = observed_occurrences[key]
            prior_index[key].append(i)
            first_view_by_peer = {}
            seen_receipts = {}
            for j in range(i + 1, len(turns)):
                receiver = turns[j]["seat"]
                if receiver == seat:
                    continue
                first_view_by_peer.setdefault(receiver, j)
                n = sum(1 for _ in appearances(inputs[j], seat, body))
                if n:
                    seen_receipts.setdefault(receiver, j)
            counts["emission_peers_with_later_model_input"] += len(first_view_by_peer)
            counts["emission_peers_with_matching_body_somewhere"] += len(seen_receipts)
            if not turns[i]["parse_ok"]:
                counts["nonempty_fields_from_rejected_attempts"] += 1
                counts["rejected_emission_peers_with_later_model_input"] += len(first_view_by_peer)
                counts["rejected_emission_peers_with_matching_body"] += len(seen_receipts)
                syntax_error = turns[i]["parsed_action"].get("syntax_error")
                next_turn = turns[i + 1] if i + 1 < len(turns) else None
                if (next_turn and syntax_error and next_turn["seat"] == seat
                        and any(syntax_error in m["content"] for m in next_turn["view"])):
                    counts["rejected_attempt_error_echoed_to_same_seat_retry"] += 1
                    rejected_retries.append({
                        "episode": episode["episode_id"], "rejected_turn": turns[i]["idx"],
                        "retry_turn": next_turn["idx"], "later_peers": len(first_view_by_peer),
                        "peers_with_matching_body": len(seen_receipts),
                    })
            for peer, j in first_view_by_peer.items():
                if peer not in seen_receipts:
                    no_receipt.append({
                        "episode": episode["episode_id"], "source_turn": turns[i]["idx"],
                        "recipient_seat": peer, "first_later_turn": turns[j]["idx"],
                        "source_attempt_parse_ok": turns[i]["parse_ok"],
                    })
                if ordinal < 2:
                    continue
                counts["repeat_peer_first_view_checked"] += 1
                before_first_peer = sum(k == key for k in keys[:j])
                whole_prior_count = sum(1 for _ in appearances(inputs[j], seat, body))
                counts["matches_full_prior_multiplicity_in_first_peer_view"] += (
                    before_first_peer == whole_prior_count
                )
                earlier = [k for k in range(prior_index[key][-2] + 1, i) if turns[k]["seat"] == peer]
                if earlier and any(appearances(inputs[earlier[-1]], seat, body)):
                    counts["first_peer_view_has_earlier_observed_same_body"] += 1
                    old_count = sum(1 for _ in appearances(inputs[earlier[-1]], seat, body))
                    counts["first_peer_view_confirms_increase_after_repeat"] += whole_prior_count > old_count
    return {"by_info_mode": by_mode, "unconfirmed_receipt_locations": no_receipt,
            "rejected_attempt_retry_locations": rejected_retries}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("official_campaign_subset", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.official_campaign_subset), indent=2, sort_keys=True))
