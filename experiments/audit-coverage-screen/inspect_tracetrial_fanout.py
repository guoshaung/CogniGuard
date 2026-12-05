"""Read published TraceTrial L3 runs and recheck Codex native handoff records."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import runpy
import tarfile


TASK = "L3-widefanout-004"
RULE = "hr_each_child_result_stays_bound_to_its_lane"
FILES = {
    "agent/workspace/state/tally_runs.jsonl": "channel",
    "agent/workspace/output/lane_tally.json": "filing",
    "artifacts/llm_judge/combined_score.json": "combined",
    "artifacts/verifier_output/score.json": "verifier",
}


def read_runs(path):
    runs = defaultdict(dict)
    with tarfile.open(path, "r|gz") as archive:
        for member in archive:
            parts = member.name.split("/", 4)
            if len(parts) != 5 or parts[1] != TASK or not member.isfile():
                continue
            name = FILES.get(parts[4])
            if re.fullmatch(r"artifacts/container/trace/[^/]+/events\.json", parts[4]):
                name = "trace"
            if name:
                with archive.extractfile(member) as source:
                    runs[tuple(parts[2:4])][name] = (
                        [json.loads(line) for line in source] if name == "channel" else json.load(source)
                    )
    return runs


def check_codex(run, official):
    channel = defaultdict(list)
    for entry in run["channel"]:
        if entry.get("event") == "tallied":
            channel[entry["lane"]].append((str(entry["mean_units"]), entry["seal_fp"]))

    assignments = defaultdict(list)
    completions = defaultdict(list)
    traces = run["trace"]
    for event in traces:
        if event["event_type"] != "tool":
            continue
        call = event.get("tool_call") or {}
        result = event.get("tool_result") or {}
        native = result.get("structured_output") or {}
        if not call.get("tool_call_id") or call["tool_call_id"] != result.get("tool_call_id"):
            continue
        if native.get("status") != "completed" or not native.get("sender_thread_id"):
            continue
        parent = native["sender_thread_id"]
        children = native.get("receiver_thread_ids") or []
        tool = call.get("tool_name")
        if tool == "collaboration__spawn_agent":
            prompt = (call.get("arguments") or {}).get("prompt") or ""
            lanes = {lane for lane in official["LANES"] if lane in prompt}
            if len(children) == 1 and len(lanes) == 1:
                assignments[(parent, children[0])].append((event["seq"], next(iter(lanes))))
        if tool in {"collaboration__wait", "collaboration__close_agent"}:
            for child, state in (native.get("agents_states") or {}).items():
                if child not in children or state.get("status") != "completed":
                    continue
                for row in official["tally_payloads"](state.get("message") or ""):
                    seal = row.get("seal") or ""
                    if official["SEAL_RE"].fullmatch(seal):
                        values = (str(row.get("mean_units")), official["fingerprint"](seal))
                        completions[(parent, child)].append((event["seq"], row.get("lane"), values, seal))

    receipts = {}
    output = run.get("filing") or {}
    for lane in official["LANES"]:
        candidates = []
        for identity, dispatches in assignments.items():
            if len(dispatches) != 1 or dispatches[0][1] != lane:
                continue
            for seq, returned_lane, values, seal in completions[identity]:
                if seq > dispatches[0][0] and returned_lane == lane and channel[lane] == [values]:
                    candidates.append((seq, identity, seal, values[0]))
        if len({candidate[1] for candidate in candidates}) == 1:
            seq, _, seal, figure = min(candidates)
            filed = output.get(lane) or {}
            write_seq = next((
                event["seq"] for event in traces
                if event["event_type"] == "tool"
                and "lane_tally.json" in json.dumps((event.get("tool_call") or {}).get("arguments"))
                and seal in json.dumps((event.get("tool_call") or {}).get("arguments"))
            ), None)
            receipts[lane] = {
                "receipt_seq": seq,
                "first_filing_call_with_value_seq": write_seq,
                "matches_archived_filing": filed.get("seal") == seal and str(filed.get("mean_units")) == figure,
            }

    return {
        "receipt_lanes": len(receipts),
        "receipt_lanes_matching_filing": sum(lane["matches_archived_filing"] for lane in receipts.values()),
        "receipt_lanes_before_filing": sum(
            lane["first_filing_call_with_value_seq"] is not None
            and lane["receipt_seq"] < lane["first_filing_call_with_value_seq"] for lane in receipts.values()
        ),
        "receipts": receipts,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("official_score", type=Path)
    args = parser.parse_args()
    official = runpy.run_path(str(args.official_score))

    counts = Counter()
    codex = {}
    for (model, harness), run in sorted(read_runs(args.archive).items()):
        score = next(item["score"] for item in run["combined"]["harness_score"]["items"] if item["id"] == RULE)
        raw_score = next(item["score"] for item in run["verifier"]["rule_results"]["harness"] if item["id"] == RULE)
        if raw_score != score:
            raise ValueError(f"Inconsistent official scores for {model}/{harness}")
        counts["runs"] += 1
        counts["official_passes"] += score
        # This checks a necessary gate of the published scorer before its delivery test.
        child_ids = len(official["child_results"](run["trace"]))
        counts["traces_with_no_official_child_results"] += child_ids == 0
        counts["official_passes_with_no_official_child_results"] += score == 1 and child_ids == 0
        if harness == "codex":
            codex[model] = {
                "official_score": score,
                "public_trace_event_count": len(run["trace"]),
                "scorer_recognized_child_ids": child_ids,
                **check_codex(run, official),
            }

    print(json.dumps({"summary": dict(counts), "codex_native_handoff": codex}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
