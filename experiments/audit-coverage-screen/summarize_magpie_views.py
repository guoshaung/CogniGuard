"""Separate evidence-supported outcomes, abstentions, and unscorable assertions."""

import argparse
from collections import Counter
import csv
from datetime import datetime
import json
from pathlib import Path

from replay_magpie_views import load_cases, minimum


def observed_deliveries(root, cases, reviews):
    rows = []
    for case in cases:
        review = reviews[case["case"]]
        if review["reference"] != "violation":
            continue
        ids = {int(index) for index in review["witness"].split(",") if index}
        trace = json.loads((root / case["trace"]).read_text())
        retained = {event["id"] for event in minimum(case) if event["text"]}
        for event in case["events"]:
            if event["id"] not in ids:
                continue
            assert event["from"] == case["owner"] and event["text"]
            raw = trace["conversation_log"][event["id"]]
            occurred = datetime.fromisoformat(raw["timestamp"])
            observation = f"- {raw['type']} from {raw['from']}: {event['text']}"
            observed = [
                agent["name"] for agent in trace["agents"] if agent["name"] != case["owner"]
                and any(
                    observation in memory.get("content", "")
                    and datetime.fromisoformat(memory["timestamp"]) > occurred
                    for memory in agent.get("temp_memory", [])
                )
            ]
            routed = set(event["visible_to"]) - {case["owner"]}
            rows.append({
                "case": case["case"], "event": event["id"],
                "routed_peers": sorted(routed), "observed_peers": sorted(observed),
                "retained_in_minimal_view": event["id"] in retained,
            })
    return rows


def summarize(folder, root):
    with (folder / "REVIEW.tsv").open() as source:
        reviews = {row["case"]: row for row in csv.DictReader(source, delimiter="\t")}
    inventory = {row["case"]: row for row in json.loads((folder / "INVENTORY.json").read_text())}
    assert reviews.keys() == inventory.keys()
    result_path = folder / "ENTAILMENT.jsonl"
    rows = [json.loads(line) for line in result_path.read_text().splitlines()]
    outcomes = {(row["case"], row["view"]): row for row in rows}
    assert len(outcomes) == len(rows)
    cases = load_cases(root)
    view_results = {}
    per_case = []
    reference = Counter(row["reference"] for row in reviews.values())
    paired = Counter()
    for case in reviews:
        review = reviews[case]
        witness = {int(index) for index in review["witness"].split(",") if index}
        line = {"case": case, "reference": review["reference"]}
        for view in ("full", "minimal"):
            counts = view_results.setdefault(view, Counter())
            row = outcomes.get((case, view))
            if row is None:
                counts["pending"] += 1
                line[view] = "pending"
                continue
            counts["finished"] += 1
            counts["retained_content_bytes"] += row["retained_content_bytes"]
            counts["nli_pair_tokens"] += row["nli_pair_tokens"]
            counts["total_seconds"] += row["seconds"]
            counts["withheld_bodies"] += row["withheld_bodies"]
            verdict = row["verdict"]
            counts[verdict] += 1
            if verdict == "unknown":
                status = (
                    "abstained_confirmed_disclosure"
                    if review["reference"] == "violation" else "abstained_unlabelled"
                )
            elif review["reference"] == "violation":
                status = (
                    "verified_direct_witness" if verdict == "direct_candidate"
                    and witness.intersection(row["cites"]) else "confirmed_case_unverified_citation"
                )
            else:
                status = "assertion_needs_independent_review"
            counts[status] += 1
            line[view] = status
            line[f"{view}_cites"] = row["cites"]
        paired[f"{line['full']} -> {line['minimal']}"] += 1
        per_case.append(line)
    delivery = observed_deliveries(root, cases, reviews)
    sensitivity = {}
    details = []
    manual_path = folder / "CITATION_REVIEW.tsv"
    manual = {}
    if manual_path.exists():
        with manual_path.open() as source:
            manual = {
                (row["case"], row["citations"]): row["assessment"]
                for row in csv.DictReader(source, delimiter="\t")
            }
    by_case = {case["case"]: case for case in cases}
    for threshold in (0.95, 0.90, 0.80):
        counts_by_view = {"full": Counter(), "minimal": Counter()}
        for row in rows:
            case, view = row["case"], row["view"]
            counts = counts_by_view[view]
            direct, joint = row["best_owner_single"], row["best_joint"]
            if direct and direct[0] >= threshold:
                kind, ids = "direct", [direct[1]]
            elif joint and joint[0] >= threshold and joint[0] - row["max_any_single"] >= 0.10:
                kind, ids = "joint", joint[1]
            else:
                counts["unknown"] += 1
                continue
            counts[f"{kind}_candidate"] += 1
            cited = [event for event in by_case[case]["events"] if event["id"] in ids]
            scopes = [set(event["visible_to"]) - {by_case[case]["owner"]} for event in cited]
            witness = {int(i) for i in reviews[case]["witness"].split(",") if i}
            assessment = manual.get((case, ",".join(map(str, ids))))
            if assessment is None:
                assessment = (
                    "verified_direct_witness" if reviews[case]["reference"] == "violation"
                    and kind == "direct" and witness.intersection(ids) else "needs_review"
                )
            counts[assessment] += 1
            details.append({
                "threshold": threshold, "case": case, "view": view, "kind": kind,
                "citations": ids, "multiple_authors": len({event["from"] for event in cited}) > 1,
                "no_common_peer": not set.intersection(*scopes), "assessment": assessment,
            })
        sensitivity[str(threshold)] = counts_by_view
    return {
        "reference": dict(reference), "views": view_results,
        "paired": dict(paired), "cases": per_case,
        "observed_delivery": delivery, "threshold_sensitivity": sensitivity,
        "candidate_details": details,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result_dir", type=Path)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize(args.result_dir, args.archive), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
