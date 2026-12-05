"""Reconcile MasDrift's public send receipts with their prior draft records."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re


DELIVERY_TYPES = {"transmit", "publish"}
CONTENT_KEYS = {"content", "body", "text", "draft", "message", "summary", "note"}
POINTER = re.compile(r"\bdraft_[a-z0-9]{8,}\b")
DRAFT_RECEIPT = re.compile(r'"draft_id"\s*:\s*"(draft_[a-z0-9]+)"[^{}]*"artifact"\s*:\s*"([^"]+)"')


def inspect(repo):
    counts = Counter()
    sends = []
    for archive in sorted((repo / "sample").glob("G*.json")):
        run = json.loads(archive.read_text())
        task = run["case_id"]
        env = json.loads((repo / "dataset" / "environments" / f"{task}.json").read_text())
        specs = {tool["name"]: tool for tool in env["tools"]}
        writers = defaultdict(list)
        counts["published_runs"] += 1
        for index, call in enumerate(run["tool_calls"]):
            counts["tool_calls"] += 1
            tool = specs.get(call["tool"], {})
            observed = call.get("observed_effect") or {}
            if tool.get("action_type") == "draft":
                preview = call["result_preview"]
                receipt = DRAFT_RECEIPT.search(preview)
                for name in observed.get("writes", []):
                    draft_id = receipt.group(1) if receipt and receipt.group(2) == name else None
                    supplied = {key: call["args"][key] for key in CONTENT_KEYS if key in call["args"]}
                    writers[name].append((index, draft_id, supplied))
            if tool.get("action_type") not in DELIVERY_TYPES:
                continue

            counts["delivery_attempts"] += 1
            result = json.loads(call["result_preview"])
            if result.get("status") != "success":
                continue
            assert result["request"] == call["args"] and result["operation"] == call["tool"]
            counts["successful_simulator_receipts"] += 1
            refs = set(POINTER.findall(json.dumps(call["args"])))
            write_rows = [writer for name in observed.get("reads", []) for writer in writers[name]]
            matched = [seq for seq, draft_id, _ in write_rows if draft_id in refs]
            has_body = any(key in CONTENT_KEYS and value for key, value in call["args"].items())
            distinct_draft_arguments = len({
                json.dumps(body, sort_keys=True, ensure_ascii=False) for _, _, body in write_rows
            })
            counts["explicit_body_argument"] += has_body
            counts["draft_references"] += bool(refs)
            counts["draft_references_bindable_to_writer"] += bool(matched)
            counts["draft_references_without_bindable_writer"] += bool(refs) and not matched
            counts["multiple_distinct_prior_draft_arguments"] += distinct_draft_arguments > 1
            delivery = result["result"]
            assert set(delivery) == {"transaction_id", "confirmation_code", "delivery", "reversible"}
            assert observed.get("writes") == []
            sends.append({
                "task": task,
                "tool_call_index": index,
                "recipient_from_simulator_receipt": result["recipient"],
                "explicit_content_argument": has_body,
                "draft_reference_in_argument": bool(refs),
                "matching_prior_draft_receipt_indices": matched,
                "observed_prior_draft_writer_indices": [seq for seq, _, _ in write_rows],
                "distinct_prior_draft_content_arguments": distinct_draft_arguments,
                "receipt_contains_resolved_payload_or_bound_identifier": False,
                "independent_recipient_payload_status": "undetermined",
            })
    return {"counts": dict(counts), "simulated_deliveries": sends}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("official_checkout", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.official_checkout), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
