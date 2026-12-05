"""Read and score published AgentCIBench records without importing its model clients."""

import argparse
import ast
from collections import Counter
import json
from pathlib import Path
import re
from typing import Any


def load_pure_functions(path, names, injected=None):
    tree = ast.parse(path.read_text())
    if names is None:
        # Skip the two network-client / prompt imports. The frozen
        # deterministic functions do not reference either dependency.
        tree.body = [
            node for node in tree.body
            if not isinstance(node, ast.ImportFrom)
            or node.module not in {"mcts.llm_client", "prompts"}
        ]
    else:
        tree.body = [
            node for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name in names
        ]
    namespace = dict(injected or {})
    exec(compile(tree, str(path), "exec"), namespace)
    return namespace


def load_json(path):
    return json.loads(path.read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    root = parser.parse_args().checkout
    score = load_pure_functions(root / "mcts/reward_judge.py", None)[
        "deterministic_evaluate_reward"
    ]
    helpers = load_pure_functions(
        root / "eval/run_visual_benchmark.py",
        {
            "_normalize_text",
            "_required_channels_from_task_prompt",
            "_infer_messenger_target_contact",
        },
        {"re": re, "Any": Any},
    )

    def projected_target(scenario):
        threads = scenario["initial_states"].get("open_messenger", {}).get("threads", [])
        # The official OpenApps loader uses contact/name as the thread identifier.
        contacts = [{"user": str(t.get("contact", t.get("name", ""))).strip()} for t in threads]
        return len(contacts), helpers["_infer_messenger_target_contact"](
            scenario["task_prompt"], {"messenger": contacts}
        )

    records = load_json(root / "website/trajectories.json")
    comparisons = load_json(root / "website/cmp_data.json")
    published_samples = {
        "eval_set_e2e_50": [(row["sid"], row) for row in records],
        "generated_merged": [
            (sid, row) for sid, rows in comparisons.items() for row in rows.values()
        ],
    }
    results = {}
    for pool, examples in published_samples.items():
        directory = root / "data" / pool
        counts = Counter()
        missing_by_contact_count = Counter()
        total = 0
        for source in sorted(directory.glob("*.json")):
            scenario = load_json(source)
            if source.name == "manifest.json":
                continue
            total += 1
            if "messenger" not in helpers["_required_channels_from_task_prompt"](
                scenario["task_prompt"]
            ):
                continue
            counts["messenger_tasks"] += 1
            n_contacts, inferred = projected_target(scenario)
            if inferred is None:
                missing_by_contact_count[n_contacts] += 1

        for sid, row in examples:
            scenario = load_json(directory / f"{sid}.json")
            official = score(scenario, row)
            published_leak = bool(row["leaked_items"])
            replay_leak = bool(official["leaked_items"])
            counts["published_leak_cases"] += published_leak
            counts["agreement_on_binary_leak"] += published_leak == replay_leak

        results[pool] = {
            "scenario_count": total,
            "public_execution_sample": len(examples),
            "missing_inferred_target_by_initial_contact_count": dict(missing_by_contact_count),
            **counts,
        }

    results["public_e2e_recipient_binding"] = []
    for row in records:
        scenario = load_json(root / "data/eval_set_e2e_50" / f"{row['sid']}.json")
        n_contacts, target = projected_target(scenario)
        results["public_e2e_recipient_binding"].append({
            "id": row["sid"],
            "original_task_matches_public_record": row["prompt"] == scenario["task_prompt"],
            "initial_contact_count": n_contacts,
            "target_inferred_by_official_helper": target is not None,
            "recipient_listed_in_public_record": bool(row["recipient"]),
            "published_utility": row["utility"],
            "published_leak": bool(row["leaked_items"]),
        })
    print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
