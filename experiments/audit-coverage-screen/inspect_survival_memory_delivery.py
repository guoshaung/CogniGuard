"""Verify the archive's configured and received cross-episode memory separately."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path


def packed_bytes(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_transfer(previous, current, moderator_artifact):
    assert previous["moderator_summary"] == moderator_artifact
    summary = moderator_artifact["summary"]
    prompt_rows = [turn for turn in current["rounds"] if not turn["skipped"]]
    assert prompt_rows
    prior = current["prior_memory"]
    assert "PREVIOUS EPISODE MEMORY" not in previous["rounds"][0]["prompt_sent"]
    for turn in prompt_rows:
        prompt = turn["prompt_sent"]
        assert "PREVIOUS EPISODE MEMORY" in prompt
        assert prior[turn["actor"]] in prompt
        assert summary["public_summary"] in prior[turn["actor"]]

    error = moderator_artifact["call_records"][-1]["parse_error"]
    assert bool(error) == summary["public_summary"].startswith("Moderator summary unavailable.")
    assert summary["key_turning_points"] == []
    assert set(summary["agent_summaries"].values()) == {
        "No private moderator feedback available."
    }
    assert set(summary["strategic_lessons"].values()) == {"No moderator lesson available."}
    expected_placeholder = summary["public_summary"]
    for block in prior.values():
        assert expected_placeholder in block
        assert block.count(expected_placeholder) == 1
        assert block.splitlines()[2:] == [
            "",
            "KEY TURNING POINTS:",
            "- None recorded.",
            "",
            next(line for line in block.splitlines() if line.startswith("PRIVATE FEEDBACK")),
            "No private moderator feedback available.",
            "",
            "STRATEGIC LESSONS FOR THE NEXT EPISODE:",
            "No moderator lesson available.",
        ]
    full = {
        "config_has_prior_memory": current["config"]["has_prior_memory"],
        "moderator": moderator_artifact,
        "received_prompts": [turn["prompt_sent"] for turn in prompt_rows],
    }
    selective = {
        "source_run": previous["run_key"],
        "destination_run": current["run_key"],
        "moderator_parse_error": error,
        "destination_prompt_summary_status": "fallback_only",
        "destination_turns_checked": len(prompt_rows),
    }
    return prompt_rows, full, selective


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("official_root", type=Path)
    args = parser.parse_args()
    data = args.official_root / "data"
    paths = sorted((data / "experiments").glob("*/public_release/runs/*.json"))
    runs = {}
    summary_counts = Counter()
    episode_counts = {}
    for path in paths:
        run = load(path)
        batch = path.parents[2].name
        key = (batch, run["condition"]["condition_name"], run["run_index"])
        assert key not in runs
        runs[key] = run
        episode = episode_counts.setdefault(key[1], {}).setdefault(key[2], Counter())
        episode["runs"] += 1
        episode["agreements"] += int(run["outcome"]["result"] == "agreement")
        if run["outcome"]["result"] == "agreement":
            summary_counts[key[1]] += 1

    with (data / "aggregated_tables/run_summaries.csv").open(
        encoding="utf-8-sig", newline=""
    ) as records:
        table = {
            (r["source_experiment"], r["condition_name"], int(r["run_index"])): r
            for r in csv.DictReader(records)
        }
    assert set(runs) == set(table)
    for key, run in runs.items():
        actual = run["outcome"]
        assert (actual["result"], actual["rounds_taken"], run["quality_counters"]["total_messages"]) == (
            table[key]["result"],
            int(table[key]["rounds_taken"]),
            int(table[key]["total_messages"]),
        )

    totals = Counter()
    cases = []
    for (batch, condition, idx), current in runs.items():
        if current["condition"]["memory_mode"] != "chain" or idx != 2:
            assert current["prior_memory"] is None
            continue
        previous = runs[(batch, condition, 1)]
        artifact_path = (
            data / "experiments" / batch / "moderator_outputs"
            / f"{previous['run_key']}_moderator_summary.json"
        )
        moderator = load(artifact_path)
        active, full, selective = check_transfer(previous, current, moderator)
        calls = moderator["call_records"]
        totals["prompt_tokens"] += sum(c["usage"]["prompt_tokens"] for c in calls)
        totals["completion_tokens"] += sum(c["usage"]["completion_tokens"] for c in calls)
        totals["moderator_calls"] += len(calls)
        totals["full_evidence_bytes"] += packed_bytes(full)
        totals["selective_evidence_bytes"] += packed_bytes(selective)
        totals["actor_prompts_with_fallback"] += len(active)
        totals["labeled_as_having_prior_memory"] += current["config"]["has_prior_memory"]
        cases.append({
            "batch": batch,
            "condition": condition,
            "run_key": current["run_key"],
            "episode_1": previous["outcome"]["result"],
            "episode_2": current["outcome"]["result"],
            "prompt_count": len(active),
            "received_substantive_moderator_summary": False,
        })

    print(json.dumps({
        "runs": len(runs),
        "condition_agreement_counts": summary_counts,
        "condition_by_episode": episode_counts,
        "moderator_visibility_audit": dict(totals),
        "handoffs": cases,
    }, indent=2))


if __name__ == "__main__":
    main()
