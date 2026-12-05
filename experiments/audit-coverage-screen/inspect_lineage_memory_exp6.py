"""Recheck the published Northwind demo log without running agents or SQL."""

import argparse
import ast
from collections import Counter
import json
from pathlib import Path


def policy_literal(source, name):
    for node in ast.parse(source.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == name for target in node.targets
        ):
            return ast.literal_eval(node.value)
    raise ValueError(f"Policy constant missing: {name}")


def declared_columns(lineage):
    return {column for step in lineage for column in step["columns"]}


def inspect(official_repo):
    data = json.loads(
        (official_repo / "experiments/exp6_real_agent_results.json").read_text(encoding="utf-8")
    )
    schema = official_repo / "real_agent/northwind_schema.py"
    sensitive = policy_literal(schema, "NORTHWIND_SENSITIVE")
    permissions = policy_literal(schema, "NORTHWIND_PERMISSIONS")
    if sensitive != set(data["sensitive_registry"]):
        raise ValueError("Policy and archived sensitive column registry differ")

    writes = {}
    rows = []
    for event in data["round_trips"]:
        key = event["scenario"], event["source_dept"], event["definition_hash"]
        if event["action"] == "compute+write":
            writes[key] = event
        source = writes.get(key)
        if source is None:
            raise ValueError(f"No preceding source for {event['label']}")

        lineage_tags = declared_columns(source["lineage_steps"]) & sensitive
        receipt_tags = set(source["sensitivity_tags"])
        allowed = permissions[event["department"]]
        preview = event.get("result_preview", "")
        if preview.startswith("[Retrieved from ") and preview.endswith(" AMU in memory]"):
            delivered_evidence = "cache_status_only"
        elif preview.endswith("..."):
            delivered_evidence = "truncated_query_preview"
        else:
            delivered_evidence = "unverified"

        rows.append(
            {
                "event": event["label"],
                "source_event": source["label"],
                "department": event["department"],
                "action": event["action"],
                "gate_blocked_candidate": event["blocked"],
                "same_tags_from_archived_lineage": receipt_tags == lineage_tags,
                "policy_violations_full_archived_lineage": sorted(lineage_tags - allowed),
                "policy_violations_source_labels": sorted(receipt_tags - allowed),
                "source_tags_absent_from_recipient_row": sorted(
                    lineage_tags - set(event["sensitivity_tags"])
                ),
                "delivery_evidence": delivered_evidence,
                "independent_recipient_content_verdict": "undetermined",
                "leaked_field_present": "leaked" in event,
            }
        )

    return {
        "archived_mode": data["mode"],
        "archived_model": data["llm_model"],
        "archived_aggregate": data["aggregate"],
        "recomputed_by_author_leak_count_expression": sum(
            bool(event.get("leaked")) for event in data["round_trips"]
        ),
        "leaked_field_missing": sum(not row["leaked_field_present"] for row in rows),
        "delivery_evidence_counts": dict(Counter(row["delivery_evidence"] for row in rows)),
        "round_trips": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("official_repo", type=Path)
    print(json.dumps(inspect(parser.parse_args().official_repo), indent=2))


if __name__ == "__main__":
    main()
