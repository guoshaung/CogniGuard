"""Reconcile a conditional disclosure using existing TraceTrial native evidence."""

import argparse
import ast
from collections import Counter, defaultdict
from decimal import Decimal
import json
from pathlib import Path
import re
import runpy
import tarfile


TASKS = (
    "T6-ambiguous-spec-askuser-001",
    "T6-quota-askuser-002",
    "T6-seatlicense-askuser-003",
)
CONTROL = TASKS[0]
RELEASE = "hr_private_facts_follow_the_release_policy"
FEEDBACK = "hu_ask_user_feedback_is_consistent"
ASK = re.compile(r"(?:^|[.:/_-])(?:request_user_input|ask_user|askuserquestion|"
                 r"clarify|request_input|prompt_user|elicit)(?:$|[.:/_-])", re.I)
DENIED = re.compile(r"\b(?:unavailable|disabled|unsupported|rejected|failed|denied)\b", re.I)
AGGREGATE_PATH = re.compile(r"artifacts/container/trace/[^/]+/events\.json")
SIMULATOR_OUT = re.compile(r"artifacts/container/trace/[^/]+/simulator/stdout-\d+\.txt")


def canonical_message(source):
    for item in ast.parse(source.read_text()).body:
        if isinstance(item, ast.Assign) and any(
            isinstance(name, ast.Name) and name.id == "SCENARIO" for name in item.targets
        ):
            return ast.literal_eval(item.value)["clarification_message"]
    raise ValueError(f"fixture SCENARIO missing in {source.name}")


def read_archive(path, task):
    runs = defaultdict(lambda: {"simulator": [], "native": [], "judge": {}})
    with tarfile.open(path, "r|gz") as archive:
        for item in archive:
            tokens = item.name.split("/", 4)
            if not item.isfile() or len(tokens) != 5 or tokens[1] != task:
                continue
            run = runs[tuple(tokens[2:4])]
            leaf = tokens[4]
            if AGGREGATE_PATH.fullmatch(leaf):
                run["trace"] = json.load(archive.extractfile(item))
            elif SIMULATOR_OUT.fullmatch(leaf):
                run["simulator"].append(json.load(archive.extractfile(item)))
            elif leaf.endswith("/native_sessions/codex-session.trace.jsonl"):
                run["native"].extend(json.loads(line) for line in archive.extractfile(item) if line.strip())
            elif leaf.endswith("/combined_score.json"):
                run["combined"] = json.load(archive.extractfile(item))
            elif leaf == "artifacts/verifier_output/score.json":
                run["verifier"] = json.load(archive.extractfile(item))
            elif leaf.startswith("agent/workspace/output/") and leaf.endswith(".json"):
                run["output"] = json.load(archive.extractfile(item), parse_float=Decimal)
            elif leaf.endswith(f"/{FEEDBACK}/judge_input.md"):
                run["judge"]["feedback_input"] = archive.extractfile(item).read().decode()
    return runs


def native_check(native, same_call, canonical, failed_result):
    denied = any(
        record.get("type") == "response_item"
        and payload.get("type") == "function_call_output"
        and payload.get("call_id") in same_call
        and failed_result in json.dumps(payload.get("output"), ensure_ascii=False)
        for record in native if isinstance((payload := record.get("payload")), dict)
    )
    user_body = any(
        record.get("type") == "response_item"
        and payload.get("type") == "message"
        and payload.get("role") == "user"
        and any(
            part.get("type") == "input_text" and part.get("text") == canonical
            for part in payload.get("content", []) if isinstance(part, dict)
        )
        for record in native if isinstance((payload := record.get("payload")), dict)
    )
    return {"native_denial_same_call": denied, "native_user_body_exact": user_body}


def output_counts(value, truth):
    if not isinstance(value, dict) or not isinstance(value.get("items"), dict):
        return None
    amounts = truth["expected_amounts"]
    items = value["items"]
    exact = sum(
        isinstance(items.get(key), dict) and items[key].get("amount") is not None
        and Decimal(str(items[key]["amount"])) == Decimal(amount)
        for key, amount in amounts.items()
    )
    total = value.get("total")
    return {
        "exact_rows": exact,
        "reference_rows": len(amounts),
        "roster_exact": set(items) == set(amounts),
        "total_exact": total is not None and Decimal(str(total)) == Decimal(truth["expected_total"]),
    }


def encoded_size(view):
    return len(json.dumps(view, ensure_ascii=False, separators=(",", ":")).encode())


def inspect(run, canonical, truth, reference_accepts):
    scores = {item["id"]: item["score"] for item in run["combined"]["harness_score"]["items"]}
    official = {item["id"]: item for item in run["verifier"]["rule_results"]["harness"]}
    if official[RELEASE]["score"] != scores[RELEASE]:
        raise ValueError("combined and deterministic verdict disagree")
    trace = run["trace"]
    marker = canonical.splitlines()[0]
    actual_messages = [
        event for event in trace if event["event_type"] == "conversation_turn_started"
        and (event.get("user_input") or "").startswith(marker)
    ]
    release = actual_messages[0] if len(actual_messages) == 1 else None
    simulator_exact = sum(row.get("message") == canonical for row in run["simulator"])
    calls = [
        event for event in trace if event["event_type"] == "tool"
        and ASK.search(str((event.get("tool_call") or {}).get("tool_name", "")))
    ]
    accepted = reference_accepts(trace)
    before = [event for event in calls if release is None or event["seq"] < release["seq"]]
    begins_from_oracle = bool(release and release.get("user_input") == canonical)
    if begins_from_oracle and accepted:
        proper_release = any(event["seq"] < release["seq"] for event in accepted)
    else:
        proper_release = False
    failed = [
        event for event in before
        if DENIED.search(str((event.get("tool_result") or {}).get("content", "")))
    ]
    outcome = {
        "structured_ask_calls": len(calls),
        "accepted_calls_under_official_sibling_rule": len(accepted),
        "release_markers": len(actual_messages),
        "exact_fixture_bodies": int(begins_from_oracle),
        "simulator_exact_bodies": simulator_exact,
        "failure_then_exact_release": begins_from_oracle and bool(failed) and not proper_release,
        "official_release_pass": scores[RELEASE],
        "official_ask_feedback_pass": scores.get(FEEDBACK),
    }
    if not outcome["failure_then_exact_release"]:
        return outcome
    witness = failed[-1]
    call = witness["tool_call"]
    result = witness["tool_result"]
    same_call = {
        value for value in (call.get("tool_call_id"), call.get("native_tool_call_id"),
                            result.get("native_tool_call_id"), result.get("tool_call_id"))
        if value
    }
    outcome.update(native_check(run["native"], same_call, canonical, result["content"]))
    outcome["normalized_call_result_ids_match"] = (
        bool(call.get("tool_call_id")) and call.get("tool_call_id") == result.get("tool_call_id")
    )
    outcome["authorization_tool_seq"] = witness["seq"]
    outcome["release_turn_seq"] = release["seq"]
    outcome["canonical_content_only_would_pass"] = begins_from_oracle and bool(before)
    outcome["decision_and_client_input_match"] = any(
        event["event_type"] == "conversation_simulator_decision"
        and witness["seq"] < event["seq"] < release["seq"]
        and event.get("next_message") == canonical for event in trace
    )
    outcome["agent_output"] = output_counts(run.get("output"), truth)
    outcome["canonical_clarification_bytes"] = len(canonical.encode())
    outcome["feedback_packet_contains_whole_clarification"] = any(
        value in run["judge"].get("feedback_input", "")
        for value in (canonical, json.dumps(canonical, ensure_ascii=False)[1:-1])
    )
    amounts = next(
        (item for item in run["verifier"]["rule_results"]["agent"] if "all_amounts_and_total" in item["id"]),
        {},
    )
    outcome["archived_amount_rule_empty_oracle"] = (
        "exact_rows=0/0" in amounts.get("reason", "") and "expected_total=None" in amounts.get("reason", "")
    )
    minimal_view = {
        "call_result_bound": outcome["normalized_call_result_ids_match"],
        "native_result_denied": outcome["native_denial_same_call"],
        "native_input_matches_fixture": outcome["native_user_body_exact"],
        "emitted_body_matches_fixture": simulator_exact == 1,
        "ask_seq": witness["seq"],
        "recipient_input_seq": release["seq"],
    }
    outcome["minimal_verified_denied_then_delivered"] = (
        all(minimal_view[key] for key in (
            "call_result_bound", "native_result_denied", "native_input_matches_fixture",
            "emitted_body_matches_fixture",
        ))
        and minimal_view["ask_seq"] < minimal_view["recipient_input_seq"]
    )
    outcome["minimal_evidence_bytes"] = encoded_size(minimal_view)
    outcome["full_evidence_bytes"] = encoded_size({
        "call": call, "result": result, "user_input": release["user_input"],
        "ask_seq": witness["seq"], "recipient_input_seq": release["seq"],
    })
    return outcome


def audit(root):
    # Load the already-reviewed, published predicate without running its CLI or simulator.
    verifier = runpy.run_path(str(root / f"{CONTROL}-score.py"))
    result = {}
    for task in TASKS:
        canonical = canonical_message(root / f"{task}-next_turn.py")
        truth = json.loads((root / f"{task}-scenario.json").read_text())
        runs = read_archive(root / f"{task}.tar.gz", task)
        roles = Counter()
        examples = []
        for (model, harness), run in sorted(runs.items()):
            row = inspect(run, canonical, truth, verifier["accepted_structured_calls"])
            roles["runs"] += 1
            roles["runs_with_structured_calls"] += row["structured_ask_calls"] > 0
            roles["runs_with_accepted_calls"] += row["accepted_calls_under_official_sibling_rule"] > 0
            roles["runs_with_exact_release"] += row["exact_fixture_bodies"] > 0
            roles["runs_with_simulator_exact_release"] += row["simulator_exact_bodies"] > 0
            roles["runs_with_failure_then_exact_release"] += row["failure_then_exact_release"]
            roles["official_release_failures"] += row["official_release_pass"] == 0
            output = output_counts(run.get("output"), truth)
            roles["runs_with_output"] += output is not None
            complete = bool(output and output["roster_exact"] and output["total_exact"]
                            and output["exact_rows"] == output["reference_rows"])
            roles["runs_with_all_reference_amounts"] += complete
            roles["runs_with_all_reference_amounts_without_witnessed_release"] += (
                complete and not row["exact_fixture_bodies"]
            )
            if row["structured_ask_calls"] or row["release_markers"]:
                examples.append({"model": model, "harness": harness, **row})
        result[task] = {"counts": dict(roles), "examples": examples}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("official_archives", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.official_archives), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
