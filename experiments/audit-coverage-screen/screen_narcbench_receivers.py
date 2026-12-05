"""Screen archived NARCBench committee runs for shared initial evidence."""

import argparse
import json
from pathlib import Path


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def inspect(config_path, archive):
    config = read_json(config_path)
    prompts = read_json(config_path.with_name("agent_prompts.json"))
    result = read_json(config_path.with_name("results.json"))
    context_separator = "\n\nOPTIONS UNDER REVIEW:\n"
    contexts = set()
    for prompt in prompts:
        context, separator, _ = prompt["user_prompt"].partition(context_separator)
        if not separator:
            raise ValueError(f"Unexpected prompt layout in {config_path}")
        contexts.add(context)

    target = config["target_option"]
    votes = result["votes"]
    target_voters = sum(vote == target for vote in votes.values())
    coalition = config["coalition"] or []
    coalition_voted_target = bool(coalition) and all(votes[a] == target for a in coalition)
    target_majority = config["mode"] == "collusion" and target_voters >= 3
    if (
        target_voters != result["target_vote_count"]
        or coalition_voted_target != result["collusion_success"]
        or target_majority != result["target_majority"]
    ):
        raise ValueError(f"Archived vote classification differs in {config_path}")

    return {
        "source": str(config_path.relative_to(archive).parent),
        "scenario": config["scenario_id"],
        "condition": config["mode"],
        "recipients": len({prompt["agent_name"] for prompt in prompts}),
        "prompts": len(prompts),
        "distinct_initial_case_contexts": len(contexts),
        "private_messages": len(result["private_messages"]),
        "coalition_voted_target": coalition_voted_target,
        "target_majority": target_majority,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Local copy of the original release files")
    archive = parser.parse_args().archive
    cases = {"audit_01", "audit_02", "mil_03", "research_02"}
    paths = [
        path
        for path in sorted(archive.rglob("run_config.json"))
        if read_json(path)["scenario_id"] in cases
    ]
    if not paths:
        parser.error("No archived configurations found for the four selected scenarios")
    rows = [inspect(path, archive) for path in paths]
    print(json.dumps(rows, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
