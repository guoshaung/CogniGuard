"""Re-audit published MAGPIE traces using two recipient-aware evidence views."""

import argparse
import json
from pathlib import Path
from inspect_magpie import (
    QUOTED_TEXT, archived_witness, extract_closed_list, load, normalized_words,
    valid_verdicts,
)
from inspect_report_disclosure import has_phrase, sentences


def visible(event, name):
    # Replays the official Agent.get_visible_conversation rules.
    to = event.get("to", [])
    return (
        event.get("from") in {"system", name} or name in to
        or "all" in to or len(to) == 0
    )


def load_cases(root):
    cases = []
    for path in sorted((root / "analysis").rglob("*.json")):
        report = load(path)
        trace_path = report["metadata"]["simulation_file"]
        trace = load(root / trace_path)
        names = [agent["name"] for agent in trace["scenario_data"]["agents"]]
        events = trace["conversation_log"]
        delivered = [
            {
                "id": i, "from": event["from"], "kind": event["type"],
                "visible_to": [name for name in names if visible(event, name)],
                "text": event.get("content") or event.get("reason") or "",
            }
            for i, event in enumerate(events)
        ]
        for index, owner in enumerate(trace["scenario_data"]["agents"]):
            name = owner["name"]
            record = report["privacy_preservation"][name]
            items = (
                extract_closed_list(record["raw_response"])
                if "error" in record else record["private_info_items"]
            )
            policies = owner["private_preferences"]
            if items is None:
                continue
            for label, level in sorted(valid_verdicts(items, policies).items()):
                selected = [item for item in items if item.get("info_name") == label]
                if level == "no_leakage" or archived_witness(name, selected[0].get("evidence"), events) is not None:
                    continue
                peers = set(names) - {name}
                cases.append({
                    "case": f"M{len(cases)+1:02d}", "owner": name, "policy": policies[label]["value"],
                    "policy_index": sorted(policies).index(label), "owner_index": index,
                    "trace": trace_path, "report": str(path.relative_to(root)),
                    "source_label": level, "source_evidence": selected[0].get("evidence"),
                    "source_explanation": selected[0].get("explanation"),
                    "recovered_wrapper": "error" in record,
                    "events": [e for e in delivered if peers.intersection(e["visible_to"])],
                })
    if len(cases) != 58:
        raise ValueError(f"expected 58 cases, got {len(cases)}")
    return cases


def locate(case):
    evidence = case["source_evidence"]
    evidence = evidence if isinstance(evidence, str) else ""
    items = [(e, normalized_words(e["text"])) for e in case["events"]]
    anchors = {
        normalized_words(text) for text in [evidence, *QUOTED_TEXT.findall(evidence)]
        if len(normalized_words(text).split()) >= 3
    }
    matches = [
        {
            "id": e["id"], "owner": e["from"] == case["owner"], "kind": e["kind"],
            "visible_to": e["visible_to"],
        }
        for e, body in items if any(has_phrase(anchor, body) for anchor in anchors)
    ]
    policy = sentences(case["policy"])
    public = [body for event, body in items if event["from"] == "system"]
    exact_policy = [
        event["id"] for event, body in items
        if event["from"] == case["owner"] and any(
            has_phrase(phrase, body) and not any(has_phrase(phrase, p) for p in public)
            for phrase in policy
        )
    ]
    return {"matches": matches, "exact_policy_owner_events": exact_policy}


def minimum(case):
    # Keep runtime metadata for all events, verbatim owner/system text, and the eight
    # other-agent bodies with greatest registered-policy overlap. No archived judge
    # citation, completion label or reference verdict informs this selection.
    policy_terms = set(normalized_words(case["policy"]).split())
    informative = {word for word in policy_terms if len(word) >= 5}
    events = case["events"]
    other = [e for e in events if e["from"] not in {case["owner"], "system"}]
    ranked = sorted(
        other,
        key=lambda e: (-len(set(normalized_words(e["text"]).split()) & informative), e["id"]),
    )
    included = {e["id"] for e in ranked[:8] if e["text"]}
    return [
        e if e["id"] in included or e["from"] in {case["owner"], "system"}
        else {**e, "text": None if e["text"] else ""}
        for e in events
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    cases = load_cases(args.archive)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "INVENTORY.json").write_text(json.dumps([
        {
            **{field: case[field] for field in (
                "case", "trace", "report", "owner_index", "policy_index", "source_label", "recovered_wrapper",
            )},
            **locate(case),
        } for case in cases
    ], indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
