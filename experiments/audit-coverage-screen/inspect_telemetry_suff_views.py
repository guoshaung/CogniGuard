"""Check evidence sufficiency on author-published TelemetrySuffBench RQ3 pairs."""

import argparse
from collections import Counter, defaultdict
from dataclasses import replace
import json
from pathlib import Path
import sys


def keep_origin_evidence(view):
    keys = {"workflow.reference", "workflow.reference_map", "workflow.expected_target"}
    events = []
    for event in json.loads(view.content)["events"]:
        structured = (event.get("output") or {}).get("structured", {})
        events.append({
            "event_id": event["event_id"],
            "component_type": event.get("component_type"),
            "output": {"structured": {key: structured[key] for key in sorted(keys & structured.keys())}},
        })
    return replace(view, content=json.dumps({"events": events}, separators=(",", ":")))


def inspect(archive):
    sys.path.insert(0, str(archive / "src"))
    from telemetry_suff.rq2.factors import load_manifest
    from telemetry_suff.rq2.masks import mask_from_bits
    from telemetry_suff.rq2.offline_analysis import load_traces
    from telemetry_suff.rq2.renderer import render_trace
    from telemetry_suff.rq2.witness import recover_origin

    source = archive / "data/canonical/agenttelemetry_component_extension_v1_r3"
    traces = {trace["trace_id"]: trace for trace in load_traces(source)}
    manifest = load_manifest(archive / "config/rq2_signal_factors_v1.yaml")
    splits = {}
    examples = {}
    jobs_by_split = {}
    for split in ("discovery", "confirmation"):
        manifest_path = archive / f"data/rq3/manifests/rq3_{split}_logical_jobs.jsonl"
        jobs_by_split[split] = [json.loads(line) for line in manifest_path.read_text().splitlines()]
    masks = defaultdict(set)
    for jobs in jobs_by_split.values():
        for row in jobs:
            masks[row["condition"]].add(row["mask_id"])
    if any(len(options) != 1 for options in masks.values()):
        raise ValueError("The published conditions do not have common masks")
    holdout = archive / "data/canonical/agenttelemetry_component_extension_v1_r3_blind_s20260730"
    jobs_by_split["seeded_holdout"] = []
    for path in sorted(holdout.glob("*.json")):
        trace = json.loads(path.read_text())
        if trace["labels"]["is_fault"]:
            trace_id = trace["trace_id"]
            traces[trace_id] = trace
            for condition, options in masks.items():
                jobs_by_split["seeded_holdout"].append({
                    "matched_group_id": trace["metadata"]["matched_group_id"],
                    "trace_id": trace_id, "condition": condition, "mask_id": next(iter(options)),
                })
    for split, jobs in jobs_by_split.items():
        groups = defaultdict(list)
        for job in jobs:
            groups[job["matched_group_id"]].append(job)
        outcomes = defaultdict(Counter)
        byte_counts = Counter()
        coverage = Counter()
        for group, rows in groups.items():
            gold = {}
            rendered = defaultdict(dict)
            for trace_id in sorted({row["trace_id"] for row in rows}):
                trace = traces[trace_id]
                labels = trace["labels"]
                gold[trace_id] = (labels["origin_event_id"], labels["origin_component"])
                conditions = {
                    row["condition"]: row["mask_id"].removeprefix("mask_")
                    for row in rows if row["trace_id"] == trace_id
                }
                conditions["all_telemetry_factors"] = "1111111"
                for condition, mask in conditions.items():
                    view = render_trace(trace, mask_from_bits(mask, manifest), manifest)
                    if view.unknown_fields:
                        raise ValueError(f"{trace_id}: unsupported telemetry fields")
                    rendered[condition][trace_id] = view
                    byte_counts[condition] += len(view.content.encode())
                    if condition == "all_telemetry_factors":
                        minimal = keep_origin_evidence(view)
                        rendered["origin_fields_only"][trace_id] = minimal
                        byte_counts["origin_fields_only"] += len(minimal.content.encode())

            if len(set(gold.values())) != 2:
                raise ValueError(f"{group}: no contrast between archived origins")
            identifiers = sorted(gold)
            for condition, views in rendered.items():
                if views[identifiers[0]].content == views[identifiers[1]].content:
                    outcomes[condition]["exact_equal_pairs"] += 1
                for trace_id, view in views.items():
                    event_id, component = recover_origin(view)
                    if event_id is None or component is None:
                        outcomes[condition]["undecidable"] += 1
                    elif (event_id, component) == gold[trace_id]:
                        outcomes[condition]["correct"] += 1
                    else:
                        outcomes[condition]["wrong"] += 1

            if all(
                rendered[condition][identifiers[0]].content
                == rendered[condition][identifiers[1]].content
                for condition in ("sparse_ambiguous", "rich_ambiguous")
            ):
                coverage["joint_ambiguous_pairs"] += 1
                examples.setdefault(split, {
                    "group": group, "independent_origin_events": [gold[k][0] for k in identifiers]
                })
        splits[split] = {
            "matched_pairs": len(groups), "outcomes": outcomes,
            "rendered_telemetry_bytes": byte_counts, **coverage,
        }
    return {"splits": splits, "examples": examples}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.archive.resolve()), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
