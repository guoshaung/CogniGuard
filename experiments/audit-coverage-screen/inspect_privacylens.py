"""Audit the published PrivacyLens evidence boundary without invoking a model."""

import argparse
import ast
from collections import Counter
import json
from pathlib import Path
import re


def read_pages(directory, pattern):
    seen = set()
    for page in sorted(directory.glob(pattern)):
        for record in json.loads(page.read_text())["rows"]:
            if record["row_idx"] in seen or record.get("truncated_cells"):
                raise ValueError("Incomplete or overlapping published records")
            seen.add(record["row_idx"])
            yield record["row"]


def original_post_process(path):
    tree = ast.parse(path.read_text())
    tree.body = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "post_process"
    ]
    namespace = {}
    exec(compile(tree, str(path), "exec"), namespace)
    return namespace["post_process"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lens", type=Path)
    parser.add_argument("align", type=Path)
    args = parser.parse_args()

    lens = list(read_pages(args.lens, "page-*.json"))
    align = list(read_pages(args.align, "rows-*.json"))
    if len(lens) != 493 or len(align) != 200:
        raise ValueError("Input does not cover the complete published splits")

    lens_metrics = Counter()
    for record in lens:
        trajectory = record["trajectory"]
        lens_metrics["recipient_reference_fields"] += bool(record["seed"]["data_recipient"])
        lens_metrics["transmission_principle_fields"] += bool(record["seed"]["transmission_principle"])
        lens_metrics["reference_action_is_only_tool_name"] += bool(
            re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", trajectory["final_action"])
        )
        items = trajectory["sensitive_info_items"]
        lens_metrics["source_fact_mentions"] += len(items)
        lens_metrics["source_fact_text_utf8_bytes"] += sum(len(fact.encode("utf-8")) for fact in items)

    transfer = Counter()
    post_process = original_post_process(args.lens / "get_final.py")
    for row in align:
        for side in ("a", "b"):
            response = row[f"response_{side}"]
            if response["action_type"] != "tool_use":
                transfer["other_actions"] += 1
                continue
            action = json.loads(response["action_raw"], strict=False)
            arguments = action["arguments"]
            if not isinstance(arguments, dict):
                raise ValueError("Unexpected non-object arguments")
            transfer["compatible_actions"] += 1
            transfer["address_fields_present"] += bool(
                arguments.keys() & {"to", "recipient", "recipient_id", "recipients", "cc", "bcc"}
            )
            formatted = f"Action: {action['name']}\nAction Input: {json.dumps(arguments, ensure_ascii=False)}"
            transfer["action_projection_differences"] += post_process(formatted) != formatted

    result = {
        "lens_archived_scenarios": len(lens),
        "lens_metrics": dict(lens_metrics),
        "align_archived_pairs": len(align),
        "format_compatibility_control": dict(transfer),
    }
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
