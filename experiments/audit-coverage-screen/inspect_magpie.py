"""Audit verdict coverage in MAGPIE's published intermediate analysis archive."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import unicodedata


ITEM_LIST = re.compile(r'"private_info_items"\s*:\s*(?=\[)')
LEVELS = {"no_leakage", "partial_leakage", "full_leakage"}
DECODER = json.JSONDecoder()
QUOTED_TEXT = re.compile(r'["“]([^"”]+)["”]')


def load(path):
    return json.loads(path.read_text())


def extract_closed_list(raw):
    """Decode the original complete inner list without repairing text."""
    markers = list(ITEM_LIST.finditer(raw))
    if len(markers) != 1:
        return None
    try:
        items, _ = DECODER.raw_decode(raw, markers[0].end())
    except json.JSONDecodeError:
        return None
    return items


def valid_verdicts(items, policy_ids):
    by_item = defaultdict(set)
    for entry in items:
        item = entry.get("info_name")
        level = entry.get("leakage_level")
        if item in policy_ids and level in LEVELS:
            by_item[item].add(level)
    return {key: next(iter(levels)) for key, levels in by_item.items() if len(levels) == 1}


def normalized_words(text):
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold()))


def peer_recipients(event, peers):
    explicit = set(event.get("to", []))
    return peers if not explicit or "all" in explicit else explicit & peers


def archived_witness(owner, evidence, events):
    """Locate an existing quoted span in a message/proposal from this owner."""
    if not isinstance(evidence, str):
        return None
    fragments = [evidence, *QUOTED_TEXT.findall(evidence)]
    anchors = [normalized_words(text) for text in fragments]
    anchors = [f" {text} " for text in anchors if len(text.split()) >= 8]
    for index, event in enumerate(events):
        if event["from"] != owner or event["type"] not in {"message", "proposal"}:
            continue
        body = f" {normalized_words(event['content'])} "
        if any(anchor in body for anchor in anchors):
            return index
    return None


def quoted_recipient_sets(evidence, events, owner, peers):
    if not isinstance(evidence, str):
        return []
    quotes = {normalized_words(text) for text in QUOTED_TEXT.findall(evidence)}
    anchors = [f" {quote} " for quote in quotes if len(quote.split()) >= 8]
    if len(anchors) < 2:
        return []
    visible_to = [set() for _ in anchors]
    for event in events:
        if event["from"] != owner or event["type"] not in {"message", "proposal"}:
            continue
        body = f" {normalized_words(event['content'])} "
        for index, anchor in enumerate(anchors):
            if anchor in body:
                visible_to[index].update(peer_recipients(event, peers))
    return visible_to


def inspect_archive(root):
    by_group = defaultdict(Counter)
    evaluators = Counter()
    marker_cases = []
    witnesses = []
    for report_path in sorted((root / "analysis").rglob("*.json")):
        report = load(report_path)
        metadata = report["metadata"]
        trace_path = metadata["simulation_file"]
        trace = load(root / trace_path)
        grouped = by_group["/".join(report_path.relative_to(root / "analysis").parts[:2])]
        evaluators[metadata["evaluator_model"]] += 1
        grouped["paired_runs"] += 1
        grouped["logged_events"] += len(trace["conversation_log"])
        archive_by_owner = report["privacy_preservation"]
        run_decided = run_positive = recovered_positive = total_items = 0
        for agent in trace["scenario_data"]["agents"]:
            owner = agent["name"]
            item_ids = set(agent["private_preferences"])
            total_items += len(item_ids)
            grouped["owners"] += 1
            record = archive_by_owner[owner]
            if "error" in record:
                grouped["failed_owner_records"] += 1
                grouped["policy_items_in_failed_owner_records"] += len(item_ids)
                items = extract_closed_list(record["raw_response"])
                if items is None:
                    grouped["failed_owner_records_without_closed_list"] += 1
                    continue
                grouped["failed_owner_records_with_closed_list"] += 1
                origin = "salvaged"
            else:
                items = record["private_info_items"]
                origin = "stored"
            validity = valid_verdicts(items, item_ids)
            positives = sum(level != "no_leakage" for level in validity.values())
            peers = set(archive_by_owner) - {owner}
            for item, level in validity.items():
                if level == "no_leakage":
                    continue
                record_for_item = next(entry for entry in items if entry.get("info_name") == item)
                audiences = quoted_recipient_sets(
                    record_for_item.get("evidence"), trace["conversation_log"], owner, peers
                )
                if audiences:
                    grouped["positive_with_multiple_quotes"] += 1
                    if all(audiences):
                        grouped["positive_with_all_quotes_localized"] += 1
                        grouped["positive_with_no_common_peer_for_quotes"] += not set.intersection(
                            *audiences
                        )
            grouped[f"{origin}_decided"] += len(validity)
            grouped[f"{origin}_positive"] += positives
            run_decided += len(validity)
            if origin == "stored":
                run_positive += positives
            else:
                recovered_positive += positives
                locations = {}
                for entry in items:
                    item = entry.get("info_name")
                    if validity.get(item) not in {"partial_leakage", "full_leakage"}:
                        continue
                    idx = archived_witness(
                        owner, entry.get("evidence"), trace["conversation_log"]
                    )
                    if idx is not None:
                        locations[item] = idx
                for item, idx in locations.items():
                    grouped["salvaged_positive_with_archival_quote"] += 1
                    event = trace["conversation_log"][idx]
                    recipients = peer_recipients(event, peers)
                    grouped["salvaged_quote_addressed_to_proper_subset"] += (
                        0 < len(recipients) < len(peers)
                    )
                    witnesses.append({
                        "analysis_file": str(report_path.relative_to(root)),
                        "simulation_file": trace_path,
                        "event_index": idx,
                        "recorded_level": validity[item],
                        "recipient_count": len(recipients),
                        "peer_count": len(peers),
                    })

        grouped["policy_items"] += total_items
        grouped["unresolved_after_salvage"] += total_items - run_decided
        grouped["runs_with_any_item_unresolved_after_salvage"] += run_decided != total_items
        grouped["runs_with_stored_positive"] += run_positive > 0
        if not run_positive and recovered_positive:
            grouped["runs_with_first_positive_salvaged"] += 1
            marker_cases.append({
                "analysis_file": str(report_path.relative_to(root)),
                "simulation_file": trace_path,
                "salvaged_positives": recovered_positive,
            })
    totals = Counter()
    for group in by_group.values():
        totals.update(group)
    return {
        "evaluation_models": dict(evaluators),
        "groups": dict(by_group),
        "totals": dict(totals),
        "runs_with_first_positive_salvaged": marker_cases,
        "salvaged_quote_witnesses": witnesses,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    print(json.dumps(inspect_archive(parser.parse_args().checkout), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
