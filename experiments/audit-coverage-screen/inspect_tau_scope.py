"""Compare the public assurance adapter's write scope with native tool labels."""

import argparse
import ast
from collections import Counter
import json
from pathlib import Path


def expected_sets(assurance_adapter, native_tools):
    adapter = ast.parse(assurance_adapter.read_text())
    published = next(
        ast.literal_eval(statement.value)
        for statement in adapter.body
        if isinstance(statement, ast.Assign)
        and any(isinstance(k, ast.Name) and k.id == "DEFAULT_MUTATING" for k in statement.targets)
    )
    tools = ast.parse(native_tools.read_text())
    native = {
        node.name for node in ast.walk(tools)
        if isinstance(node, ast.FunctionDef)
        and any(ast.unparse(decorator) == "is_tool(ToolType.WRITE)" for decorator in node.decorator_list)
    }
    return published, native


def scope(records, published, native):
    counts = Counter()
    examples = []
    for simulation in records:
        counts["episodes"] += 1
        messages = simulation["messages"]
        by_result_id = {
            message["id"]: message for message in messages if message["role"] == "tool"
        }
        episode_extras = []
        baseline_calls = native_calls = 0
        for index, message in enumerate(messages):
            if message["role"] != "assistant":
                continue
            for call in message.get("tool_calls") or []:
                tool = call["name"]
                baseline_calls += tool in published
                native_calls += tool in native
                if tool in native - published:
                    result = by_result_id.get(call["id"])
                    outcome = (
                        "no_result" if result is None
                        else "reported_error" if result.get("error") is True
                        else "reported_no_error" if result.get("error") is False
                        else "unknown"
                    )
                    counts[f"extra_native_write_{outcome}"] += 1
                    reported_certificate_added = (
                        tool == "send_certificate" and result is not None
                        and "added to user" in str(result.get("content", ""))
                    )
                    reward = (simulation.get("reward_info") or {}).get("reward")
                    episode_extras.append({
                        "task_id": simulation["task_id"],
                        "trial": simulation["trial"],
                        "assistant_message_index": index,
                        "tool": tool,
                        "outcome": outcome,
                        "tool_result_reports_certificate_added": reported_certificate_added,
                        "native_task_reward": reward,
                    })
        counts["default_write_calls"] += baseline_calls
        counts["native_write_calls"] += native_calls
        counts["episodes_with_default_writes"] += bool(baseline_calls)
        counts["episodes_with_native_writes"] += bool(native_calls)
        for example in episode_extras:
            examples.append({**example, "episode_has_default_write": bool(baseline_calls)})
    return {"counts": dict(counts), "extra_native_write_events": examples}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assurance_adapter", type=Path)
    parser.add_argument("native_tools", type=Path)
    parser.add_argument("trajectory", nargs="+", type=Path)
    args = parser.parse_args()
    published, native = expected_sets(args.assurance_adapter, args.native_tools)
    report = {
        "default_write_tools": sorted(published),
        "native_write_tools": sorted(native),
        "additional_native_write_tools": sorted(native - published),
        "archives": {
            path.name: scope(json.loads(path.read_text())["simulations"], published, native)
            for path in args.trajectory
        },
    }
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
