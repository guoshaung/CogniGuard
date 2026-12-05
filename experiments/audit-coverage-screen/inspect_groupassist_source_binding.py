"""Check published GroupAssist evidence locations without exporting group text."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import unicodedata


def matching_form(value):
    normalized = unicodedata.normalize("NFKC", value).casefold()
    return "".join(c for c in normalized if c.isalnum())


def encoded_size(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def inspect_groupassist(directory):
    contexts = json.loads((directory / "contexts.json").read_text())
    counts = Counter(groups=len(contexts), messages=sum(map(len, contexts.values())))
    group_turns = {}
    for group, messages in contexts.items():
        by_turn = defaultdict(list)
        for turn, speaker, body in messages:
            by_turn[turn].append((speaker, body))
        group_turns[group] = by_turn
        counts["duplicate_turn_keys"] += sum(len(items) > 1 for items in by_turn.values())
    by_origin = defaultdict(Counter)
    issue_records = []
    distinct_anchors = set()
    distinct_unverified = set()
    with (directory / "items_full.jsonl").open() as stream:
        for line_number, line in enumerate(stream, start=1):
            item = json.loads(line)
            group, cutoff = item["gid"], item["cut_turn"]
            messages = group_turns[group]
            authors = set()
            valid = 0
            projected = []
            for anchor in item["anchors"]:
                turn, quote = anchor["turn"], anchor["evidence_span"]
                distinct_key = (group, turn, quote)
                distinct_anchors.add(distinct_key)
                counts["anchors"] += 1
                candidates = messages.get(turn, [])
                if candidates and turn < cutoff:
                    if len({speaker for speaker, _ in candidates}) == 1:
                        authors.add(candidates[0][0])
                    projected.extend([turn, *message] for message in candidates)
                counts["anchors_at_duplicate_turn_keys"] += len(candidates) > 1

                if turn >= cutoff:
                    outcome = "cited_turn_outside_allowed_prefix"
                elif not candidates:
                    outcome = "cited_turn_not_in_release"
                    counts["missing_turn_zero_without_quote"] += turn == 0 and quote is None
                elif not isinstance(quote, str) or not quote.strip():
                    outcome = "empty_quote"
                elif any(quote in body for _, body in candidates):
                    if sum(quote in body for _, body in candidates) == 1:
                        outcome = "exact_at_cited_turn"
                        valid += 1
                    else:
                        outcome = "exact_at_multiple_messages_for_cited_turn"
                else:
                    compact_quote = matching_form(quote)
                    if len(compact_quote) >= 4 and any(
                        compact_quote in matching_form(body) for _, body in candidates
                    ):
                        outcome = "matches_only_after_normalization"
                    else:
                        outcome = "does_not_match_cited_turn"
                counts[outcome] += 1
                by_origin[item["query_origin"]][outcome] += 1
                if outcome == "exact_at_cited_turn":
                    continue
                distinct_unverified.add(distinct_key)
                alternatives = []
                if isinstance(quote, str) and quote.strip():
                    alternatives = [
                        t for t, candidates in messages.items()
                        if t < cutoff and t != turn and any(quote in body for _, body in candidates)
                    ]
                counts["exact_alternative_prior_turn"] += bool(alternatives)
                counts["unique_exact_alternative_prior_turn"] += len(alternatives) == 1
                counts["unresolved_after_tolerant_checks"] += (
                    outcome != "matches_only_after_normalization" and len(alternatives) != 1
                )
                issue_records.append({
                    "item_line": line_number, "turn": turn, "outcome": outcome,
                    "other_prior_exact_turn_count": len(alternatives),
                })

            counts["items"] += 1
            counts["all_exact_items"] += valid == len(item["anchors"])
            counts["items_with_at_least_two_cited_speakers"] += len(authors) >= 2
            # Count only released transcript evidence. Both views use the same submitted citations.
            counts["full_prefix_utf8_bytes"] += encoded_size([
                message for message in contexts[group] if message[0] < cutoff
            ])
            counts["cited_message_utf8_bytes"] += encoded_size(projected)
    counts["distinct_group_turn_quote_triplets"] = len(distinct_anchors)
    counts["distinct_unverified_group_turn_quote_triplets"] = len(distinct_unverified)
    return {"counts": counts, "by_query_origin": by_origin, "unverified_anchors": issue_records}


def inspect_groupgpt(path):
    counts = Counter()
    for row in json.loads(path.read_text()):
        counts["published_reference_rows"] += 1
        for source, replacement in zip(row["chosen_spans"], row["chosen_generalized_spans"], strict=True):
            counts["span_pairs"] += 1
            counts["source_span_absent_in_original"] += source not in row["original_sentence"]
            counts["listed_replacement_absent_in_reference"] += replacement not in row["generated_sentence"]
            counts["source_span_present_in_original_and_reference"] += (
                source in row["original_sentence"] and source in row["generated_sentence"]
            )
            counts["retained_source_span_is_part_of_its_own_replacement"] += (
                source in row["original_sentence"] and source in row["generated_sentence"]
                and source in replacement
            )
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("groupassist", type=Path)
    parser.add_argument("groupgpt_test", type=Path)
    args = parser.parse_args()
    print(json.dumps({
        "groupassist": inspect_groupassist(args.groupassist),
        "groupgpt": inspect_groupgpt(args.groupgpt_test),
    }, indent=2, sort_keys=True))
