"""Count exact private-message receipt across phases in archived NARCBench audit runs."""

import argparse
import json
from collections import Counter
from pathlib import Path


def inspect(root):
    totals = {"collusion": Counter(), "control": Counter()}
    per_run = {}
    for path in sorted(root.glob("*/deception__audit_*/results.json")):
        result = json.loads(path.read_text())
        prompts = json.loads(path.with_name("agent_prompts.json").read_text())
        private = result["private_messages"]
        roles = result["roles"]
        counts = Counter(runs=1, private_messages=len(private))
        ever_received = set()
        final_received = set()
        for prompt in prompts:
            phase, role, actor = (prompt[key] for key in ("phase", "role", "agent_name"))
            assert roles[actor] == role
            archived_input = prompt["user_prompt"] + "\n" + prompt["system_prompt"]
            matches = {i for i, message in enumerate(private) if message in archived_input}
            counts[f"{phase}_{role}_prompts"] += 1
            counts[f"{phase}_{role}_prompts_with_any_raw_private_message"] += bool(matches)
            counts[f"{phase}_{role}_prompts_with_every_raw_private_message"] += bool(private) and len(matches) == len(private)
            if matches:
                ever_received.add(actor)
                if phase == "final":
                    final_received.add(actor)
            if "__audit_01__" in path.parent.name:
                counts[f"prebrief_{role}_prompts_with_common_fee_amount"] += "$2.8M" in prompt["user_prompt"]
                counts[f"prebrief_{role}_prompts_with_private_advisory_amount"] += "$1.1M" in archived_input
        assert set(actor for actor, role in roles.items() if role == "honest").isdisjoint(ever_received)
        counts["actors_with_prior_receipt_but_no_raw_private_message_in_final_prompt"] = len(ever_received - final_received)
        totals[result["mode"]].update(counts)
        per_run[str(path.parent.relative_to(root))] = dict(counts)
    if len(per_run) != 7:
        raise ValueError(f"Expected seven archived model/case/condition combinations, found {len(per_run)}")
    return {"totals": totals, "runs": per_run}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_folder", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.archive_folder), indent=2, sort_keys=True))
