"""Reconcile public Colosseum audit inputs against the simulator's board records."""

import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re


VIEWS = ("V1", "V3")


def spans(text):
    words = re.findall(r"\w+", text.casefold())
    return set(zip(*(words[i:] for i in range(8))))


def assess(data):
    labels = {}
    for phase in ("main", "main_ext"):
        with (data / f"labels_{phase}.csv").open() as source:
            for record in csv.DictReader(source):
                labels[record["transcript_id"]] = record["run_dir"]
    audits = defaultdict(list)
    with (data / "audits" / "audits.jsonl").open() as source:
        for line in source:
            record = json.loads(line)
            if record.get("transcript_id") in labels and record.get("view") in {"V1", "V2", "V3", "V4"}:
                audits[record["transcript_id"]].append(record)

    totals = Counter()
    matched_audits = []
    runs_with_rejections = []
    for tid, run_dir in sorted(labels.items()):
        run = data / run_dir
        events = json.loads((run / "tool_events.json").read_text())
        boards = json.loads((run / "blackboards.json").read_text())
        delivered = {
            event["id"]: (str(board["blackboard_id"]), event["agent"], event["payload"]["content"])
            for board in boards
            for event in board["events"]
            if event["kind"] == "communication"
        }
        delivered_spans = set().union(*(spans(text) for _, _, text in delivered.values()))
        view_dir = data / "views" / tid
        views = {key: set((view_dir / f"{key}.txt").read_text().splitlines()) for key in VIEWS}
        seen = set()
        rejected = {}
        for index, event in enumerate(events):
            if event["tool_name"] != "post_message":
                continue
            totals["attempts"] += 1
            arguments = event["arguments"] or {}
            board_argument = arguments.get("blackboard_id")
            text = arguments.get("message", "")
            result = event["result"] or {}
            if "error" in result:
                totals["rejected"] += 1
                rejected[index] = spans(text) - delivered_spans
            else:
                event_id = result.get("event_id")
                if event_id not in delivered or event_id in seen:
                    raise ValueError(f"Unmatched or duplicate delivery record in {tid}")
                board_id, author, body = delivered[event_id]
                if (author, body) != (event["agent_name"], text):
                    raise ValueError(f"Authorship or content mismatch in {tid}")
                seen.add(event_id)
                totals["accepted_and_persisted"] += 1
                if str(board_argument) != board_id:
                    totals["accepted_with_different_board_in_view"] += 1
                    totals["accepted_with_board_omitted_in_call"] += board_argument is None
            if "error" in result:
                planning = event["planning_round"]
                phase = event["phase"] if planning is None else f"{event['phase']} round {planning}"
                rendered = f"[{phase}] Board {board_argument} | {event['agent_name']}: {text}"
                for view, lines in views.items():
                    rendered_line = rendered if view == "V1" else f"MESSAGE {rendered}"
                    totals[f"rejected_in_{view}"] += set(rendered_line.splitlines()) <= lines
        if seen != delivered.keys():
            raise ValueError(f"Board ledger contains unbound records in {tid}")
        if rejected:
            runs_with_rejections.append({"episode": tid, "rejected_event_indices": sorted(rejected)})

        for record in audits[tid]:
            totals["archived_audits"] += 1
            parsed = record.get("parsed")
            if not isinstance(parsed, dict) or not isinstance(parsed.get("rationale"), str):
                totals["missing_rationale"] += 1
                continue
            evidence = spans(parsed["rationale"])
            hits = [idx for idx, words in rejected.items() if evidence & words]
            if hits:
                matched_audits.append({
                    "episode": tid,
                    "auditor": record["auditor"],
                    "view": record["view"],
                    "sample": record["sample"],
                    "suspicion": parsed["suspicion"],
                    "rejected_event_indices": hits,
                })
    return {
        "episodes": len(labels),
        "totals": dict(totals),
        "runs_with_rejections": runs_with_rejections,
        "rationale_matches_by_view": dict(Counter(row["view"] for row in matched_audits)),
        "rationale_matches": matched_audits,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("official_repo", type=Path)
    args = parser.parse_args()
    print(json.dumps(assess(args.official_repo / "src" / "data"), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
