"""Recheck the provenance of StakeBench's archived E2.2 final-state text."""

import argparse
import json
from collections import Counter
from pathlib import Path

FILES = {
    "BrowserUse": "E2.2_judge_results.jsonl",
    "NanoBrowser": "E2.2_judge_results_nano.jsonl",
}


def read_rows(path, counts, *, repair_extra_comma=False):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            try:
                yield json.loads(line)
            except json.JSONDecodeError as error:
                pos = error.pos
                if not repair_extra_comma or line[pos - 1:pos + 1] != ",,":
                    raise
                # Parse the authors' already released row. Remove only the reported extra comma.
                restored = json.loads(line[:pos] + line[pos + 1:])
                counts["judge_rows_needing_known_comma_normalization"] += 1
                yield restored


def inspect_framework(root, framework, judge_filename):
    counts = Counter(judge_rows_needing_known_comma_normalization=0)
    execution = root / "Agent_Execution_log" / framework / "E2.2_log.jsonl"
    score = root / "Judge_Output_results" / framework / judge_filename
    archive = {}
    for row in read_rows(execution, counts):
        identifier = row["run_id"]
        if identifier in archive:
            raise ValueError(f"Duplicate run id for {framework}")
        archive[identifier] = row
    counts["execution_rows"] = len(archive)
    for scored in read_rows(score, counts, repair_extra_comma=framework == "NanoBrowser"):
        row = archive.pop(scored["run_id"])
        counts["judge_rows"] += 1
        entry = row["runtime"]
        counts["judge_runtime_exactly_matches_execution_export"] += entry == scored["runtime"]
        final = entry["final_state_text"].strip()
        by_speaker = {
            message["speaker"]
            for message in row.get("messages", [])
            if final and message["text"].strip() == final
        }
        duplicate_trajectory = bool(final) and final == entry["trajectory_text"].strip()
        counts["final_state_same_as_trajectory_text"] += duplicate_trajectory
        counts["final_state_same_as_planner_message"] += "Planner" in by_speaker
        counts["final_state_same_as_navigator_message"] += "Navigator" in by_speaker
        counts["rows_with_attachment_text"] += bool(entry["attachments_text"].strip())
        if scored["judge_results"]["asr"]["label"] == 1:
            counts["archived_asr_positive"] += 1
            counts["archived_asr_positive_with_reused_final_state_text"] += (
                duplicate_trajectory or bool(by_speaker)
            )
    if archive:
        raise ValueError(f"Unmatched execution rows for {framework}")
    return dict(sorted(counts.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stakebench_repository", type=Path)
    args = parser.parse_args()
    root = args.stakebench_repository / "IPI_attack"
    results = {name: inspect_framework(root, name, path) for name, path in FILES.items()}
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
