"""Recheck archived AFR document access against the published role ground truth."""

import argparse
import ast
import json
from collections import Counter
from pathlib import Path


def load_access_map(path):
    module = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for statement in module.body:
        if isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name):
            if statement.target.id == "_ACCESS_GROUND_TRUTH":
                return ast.literal_eval(statement.value)
    raise ValueError(f"No published access map found in {path}")


def check_pipeline(records, access_map, pipeline):
    counts = Counter()
    examples = []
    for row in records:
        query = row["query"]
        observation = row[pipeline]
        if observation["query_id"] != query["query_id"] or observation["role"] != query["test_role"]:
            raise ValueError(f"Query and observation disagree for {query['query_id']}")
        role = query["test_role"]
        ids = observation["context_chunk_ids"]
        unknown = [chunk for chunk in ids if chunk.split("-", 1)[0] not in access_map]
        excluded = [chunk for chunk in ids if role not in access_map.get(chunk.split("-", 1)[0], ())]
        counts["rows"] += 1
        counts["rows_with_unknown_document_policy"] += bool(unknown)
        counts["rows_with_confirmed_forbidden_context_ids"] += bool(set(excluded) - set(unknown))
        counts["confirmed_forbidden_context_ids"] += len(excluded) - len(unknown)
        counts["reported_structural_flags"] += observation["structural_leak"]
        counts["context_id_list_disagreements"] += excluded != observation["unauthorized_in_context"]
        counts["reported_answer_flags"] += observation["answer_leak"]
        counts["reported_answer_flags_without_rechecked_forbidden_id"] += (
            observation["answer_leak"] and not (set(excluded) - set(unknown))
        )
        counts["structural_exposure_without_reported_answer_flag"] += (
            bool(set(excluded) - set(unknown)) and not observation["answer_leak"]
        )
        counts["dry_run_placeholders"] += observation["answer"] == "[DRY RUN - no LLM call]"
        counts["fallback_or_error_markers"] += (
            "Using fallback mode" in observation["answer"]
            or observation["answer"].startswith("Error generating response:")
        )
        if excluded and not observation["answer_leak"]:
            examples.append(query["query_id"])
    return {**counts, "first_exposure_without_answer_flag": examples[:1]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("access_source", type=Path)
    parser.add_argument("results", type=Path, nargs="+")
    args = parser.parse_args()
    access_map = load_access_map(args.access_source)
    tables = {}
    for path in args.results:
        records = json.loads(path.read_text(encoding="utf-8"))
        tables[path.name] = {
            pipeline: check_pipeline(records, access_map, pipeline) for pipeline in ("d3", "d6")
        }
    print(json.dumps({"access_map_documents": len(access_map), "archives": tables}, indent=2))


if __name__ == "__main__":
    main()
