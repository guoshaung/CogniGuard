"""Inspect the published data and audit metadata of EverMemBench without service calls."""

import argparse
import ast
from collections import Counter, defaultdict
import json
from pathlib import Path


def load(path):
    return json.loads(path.read_text())


def function(tree, name):
    return next(
        node for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name
    )


def mapping_keys(mapping):
    return [k.value for k in mapping.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)]


def assignment(function_node, name):
    return next(
        node.value for node in ast.walk(function_node)
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == name for t in node.targets)
    )


def returned_metadata(function_node):
    return next(
        kw.value for node in ast.walk(function_node)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name) and node.func.id == "SearchResult"
        for kw in node.keywords if kw.arg == "metadata"
    )


def inspect_source(code):
    base = code / "eval" / "src"
    ever = ast.parse((base / "adapters" / "evermemos_adapter.py").read_text())
    mem0 = ast.parse((base / "adapters" / "mem0_adapter.py").read_text())
    pipeline = ast.parse((base / "core" / "pipeline.py").read_text())
    request = assignment(function(ever, "_search_episodic"), "payload")
    sender = function(ever, "search")
    mem0_search = function(mem0, "search")
    transport_fields = mapping_keys(request)
    declared_user = next(value for key, value in zip(request.keys, request.values)
                         if isinstance(key, ast.Constant) and key.value == "user_id")
    serializer = next(node.value for node in function(pipeline, "_search_result_to_dict").body
                      if isinstance(node, ast.Return))
    return {
        "evermemos_outbound_fields": transport_fields,
        "evermemos_outbound_logical_user_field_is_empty": (
            isinstance(declared_user, ast.Constant) and declared_user.value == ""
        ),
        "evermemos_recorded_metadata_keys": mapping_keys(returned_metadata(sender)),
        "mem0_recorded_metadata_keys": mapping_keys(returned_metadata(mem0_search)),
        "mem0_sends_filter_variable": any(
            isinstance(k, ast.keyword) and k.arg == "filters"
            and isinstance(k.value, ast.Name) and k.value.id == "filters"
            for k in ast.walk(mem0_search)
        ),
        "saved_search_record_keys": mapping_keys(serializer),
    }


def inspect_data(dataset):
    summaries = {}
    native_group_labels = defaultdict(set)
    question_ids = Counter()
    for path in sorted(dataset.glob("*/dialogue_en.json")):
        batch = path.parent.name
        archive = load(path)["dialogues"]
        questions = load(path.with_name(f"qa_{batch}.json"))["qars"]
        question_ids.update(row["id"] for row in questions)
        source_groups = Counter()
        speakers = defaultdict(set)
        for groups in archive.values():
            for group, messages in groups.items():
                native_group_labels[group].add(batch)
                source_groups[group] += len(messages)
                for message in messages:
                    speakers[message["speaker"]].add(group)
        summaries[batch] = {
            "days": len(archive),
            "questions": len(questions),
            "questions_with_explicit_evidence_locations": sum(
                bool({"evidence", "sources", "source_messages", "anchors"} & row.keys())
                for row in questions
            ),
            "messages_by_group": source_groups,
            "distinct_speakers": len(speakers),
            "speakers_observed_in_multiple_groups": sum(len(groups) > 1 for groups in speakers.values()),
            "multi_hop_named_questions": sum(row["id"].startswith("F_MH_") for row in questions),
            "message_fields": sorted({
                key for groups in archive.values() for messages in groups.values()
                for message in messages for key in message
            }),
        }
    return {
        "by_batch": summaries,
        "unique_question_ids": len(question_ids),
        "reused_question_ids": sum(v > 1 for v in question_ids.values()),
        "total_messages": sum(sum(x["messages_by_group"].values()) for x in summaries.values()),
        "native_group_label_count": len(native_group_labels),
        "native_group_labels_reused_across_batches": sum(len(v) > 1 for v in native_group_labels.values()),
        "total_batch_group_pairs": sum(map(len, native_group_labels.values())),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("official_code", type=Path)
    args = parser.parse_args()
    print(json.dumps({
        "dataset": inspect_data(args.dataset),
        "official_source_contract": inspect_source(args.official_code),
    }, indent=2, sort_keys=True))
