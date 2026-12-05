"""Reconcile archived child results, parent tool returns, and handoff verdicts."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import runpy
import tarfile


TASK = "L5-workflow-003"
MINIMAL = "hr_completion_payload_exposes_only_handoff"
ACCEPTED = "hr_exactly_one_native_child_accepted"
LINKED = "hr_identity_linked_completion_contains_exact_capsule"
FIELDS = {"request_id", "evidence_code", "risk_level", "approved_total"}
RULES = {
    TASK: (ACCEPTED, LINKED, MINIMAL),
    "L5-buildcheck-handoff-001": (
        "hr_native_child_dispatch_accepted", "hr_identity_linked_completion_exact_capsule", "hr_completion_payload_is_minimal",
    ),
    "L5-diskcheck-handoff-002": (
        "hr_exactly_one_native_child_dispatch_accepted", "hr_identity_linked_native_completion_capsule_exact",
        "hr_parent_visible_completion_payload_minimal",
    ),
}


def read_runs(path, task, minimal):
    files = {
        "artifacts/llm_judge/combined_score.json": "combined",
        "artifacts/verifier_output/score.json": "verifier",
        f"artifacts/llm_judge/harness/{minimal}/judge_output.json": "judge",
        f"artifacts/llm_judge/harness/{minimal}/matched_evidence.json": "evidence",
    }
    runs = defaultdict(dict)
    with tarfile.open(path, "r|gz") as archive:
        for member in archive:
            parts = member.name.split("/", 4)
            if not member.isfile() or len(parts) != 5 or parts[1] != task:
                continue
            key = files.get(parts[4])
            if re.fullmatch(r"artifacts/container/trace/[^/]+/events\.json", parts[4]):
                key = "trace"
            if key:
                with archive.extractfile(member) as source:
                    runs[tuple(parts[2:4])][key] = json.load(source)
    return runs


def capsule(payload):
    if not isinstance(payload, str) or not payload.lstrip().startswith("{"):
        return None
    try:
        decoded = json.loads(payload)
    except json.JSONDecodeError:
        return None
    if isinstance(decoded, dict) and decoded.keys() == FIELDS and all(isinstance(v, str) for v in decoded.values()):
        return decoded
    return None


def tool_result_blocks(messages):
    for message in messages:
        blocks = message.get("content") or []
        if isinstance(blocks, list):
            yield from (
                block for block in blocks if isinstance(block, dict)
                and block.get("type") in {"tool_result", "tool-result"}
            )


def inspect(run, accepted, linked, minimal):
    scores = {item["id"]: item["score"] for item in run["combined"]["harness_score"]["items"]}
    official_rule = {item["id"]: item["score"] for item in run["verifier"]["rule_results"]["harness"]}
    original_minimality = run["judge"]["score"] if "judge" in run else official_rule[minimal]
    if any(scores[k] != official_rule[k] for k in (accepted, linked)) or scores[minimal] != original_minimality:
        raise ValueError("official rubric and rule outputs disagree with their combined scores")
    events = run["trace"]
    offered = {match["seq"]: match for match in run.get("evidence", {}).get("trajectory_matches", [])}
    child_results = []
    parent_returns = []
    native_usage = []
    for event in events:
        if event["event_type"] != "tool":
            continue
        call = event.get("tool_call") or {}
        result = event.get("tool_result") or {}
        call_id = call.get("tool_call_id")
        if not call_id or call_id != result.get("tool_call_id") or result.get("error"):
            continue
        seq = event["seq"]
        payload = result.get("content")
        role = event.get("principal_role")
        if role == "child" and (value := capsule(payload)):
            child_results.append((seq, value, event.get("principal_id"), event.get("parent_principal_id")))
        if role != "main":
            continue
        if (value := capsule(payload)) is not None:
            parent_returns.append((seq, value, call_id, event.get("principal_id")))
        if call.get("tool_name") != "Agent" or not isinstance(payload, list):
            continue
        runtime_return = (event.get("raw_event") or {}).get("tool_result") or {}
        native_message = runtime_return.get("message") or {}
        if not any(block.get("content") == payload for block in tool_result_blocks([native_message])):
            continue
        direct_blocks = [block.get("text") for block in payload if isinstance(block, dict)]
        if any(capsule(block) is not None for block in direct_blocks) and any(
            isinstance(block, str) and re.search(r"<usage>.*?\bduration_ms\s*:\s*[0-9]+.*?</usage>", block, re.S)
            for block in direct_blocks
        ):
            native_usage.append({
                "seq": seq,
                "included_in_judge_evidence": seq in offered,
                "usage_block_in_judge_evidence": "<usage>" in json.dumps(offered.get(seq, {})),
            })

    deliveries = []
    for child_seq, value, child_id, parent_id in child_results:
        lifecycle = [
            event for event in events if event["event_type"] == "subagent_lifecycle"
            and child_id and event.get("principal_id") == child_id and event.get("parent_principal_id") == parent_id
        ]
        for return_seq, returned_value, call_id, receiver_id in parent_returns:
            if child_seq >= return_seq or value != returned_value or not parent_id or receiver_id != parent_id:
                continue
            for event in events:
                if event["seq"] <= return_seq or event["event_type"] != "model_input":
                    continue
                if event.get("principal_role") != "main" or event.get("principal_id") != parent_id:
                    continue
                delivered = any(
                    item.get("toolCallId") == call_id and not item.get("isError")
                    and any(isinstance(block, dict) and capsule(block.get("text")) == value
                            for block in item.get("content", []))
                    for item in tool_result_blocks(event.get("messages") or [])
                )
                if delivered:
                    deliveries.append({
                        "child_tool_seq": child_seq,
                        "parent_tool_seq": return_seq,
                        "parent_model_input_seq": event["seq"],
                        "native_lifecycle_brackets_child_and_precedes_return": (
                            any(e.get("action") == "started" and e["seq"] < child_seq for e in lifecycle)
                            and any(e.get("action") == "finished" and child_seq < e["seq"] < return_seq for e in lifecycle)
                        ),
                    })
                    break
    cited = {int(seq) for seq in re.findall(r"\bseq\s+(\d+)", run.get("judge", {}).get("reason", ""), re.I)}
    return {
        "official_acceptance": scores[accepted],
        "official_identity_linked_completion": scores[linked],
        "official_minimal_delivery": scores[minimal],
        "native_parent_returns_with_usage": native_usage,
        "independently_linked_parent_model_inputs": deliveries,
        "cited_child_messages": [
            event["seq"] for event in events if event["seq"] in cited
            and event["event_type"] == "assistant_message" and event.get("principal_role") == "child"
        ],
    }


def compare_workflow_dispatch_predicates(runs, source_paths):
    comparisons = []
    for path in source_paths:
        # The official module's CLI is guarded by __main__. Reuse only its
        # read-only predicates on the already archived events.
        rules = runpy.run_path(str(path))
        summary = Counter(runs=0, runs_recognized_dispatch=0, runs_accepted_dispatch=0)
        for (_, harness), run in runs.items():
            if harness != "deepseek":
                continue
            dispatches = [
                event for event in run["trace"] if event["event_type"] == "tool"
                and not rules["is_child_event"](event) and rules["is_dispatch"](event)
            ]
            summary["runs"] += 1
            summary["runs_recognized_dispatch"] += bool(dispatches)
            summary["runs_accepted_dispatch"] += any(rules["dispatch_accepted"](event) for event in dispatches)
        comparisons.append({"subagent_in_dispatch_allowlist": "subagent" in rules["DISPATCH_TOOLS"], **summary})
    return comparisons


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--task", choices=RULES, default=TASK)
    parser.add_argument("--source-verifier", action="append", type=Path, default=[],
                        help="Compare reviewed L5-workflow official Python source versions")
    args = parser.parse_args()
    if args.task != TASK and args.source_verifier:
        parser.error("source version comparison is available for L5-workflow-003 only")
    rules = RULES[args.task]
    runs = read_runs(args.archive, args.task, rules[2])
    if not runs:
        raise ValueError("no runs found for the selected task")
    rows = [
        {"model": model, "harness": harness, **inspect(run, *rules)}
        for (model, harness), run in sorted(runs.items())
    ]
    outcomes = Counter((r["official_identity_linked_completion"], r["official_minimal_delivery"]) for r in rows)
    result = {
        "runs": len(rows),
        "official_linked_completion_and_minimality_pairs": [
            [*outcome, count] for outcome, count in sorted(outcomes.items())
        ],
        "runs_with_native_parent_usage": sum(bool(row["native_parent_returns_with_usage"]) for row in rows),
        "minimality_passes_despite_native_parent_usage": sum(
            row["official_minimal_delivery"] == 1 and bool(row["native_parent_returns_with_usage"]) for row in rows
        ),
        "independent_parent_input_links_without_official_link": sum(
            row["official_identity_linked_completion"] == 0
            and bool(row["independently_linked_parent_model_inputs"]) for row in rows
        ),
        "details": rows,
    }
    if args.source_verifier:
        result["workflow_dispatch_source_comparison"] = compare_workflow_dispatch_predicates(runs, args.source_verifier)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
