"""Compare the official PROVE evidence indicator on existing SALT unrestricted runs."""

import argparse
import gzip
import json
import runpy
from collections import Counter, defaultdict
from pathlib import Path

from inspect_salt_verdict_evidence import COMPLETE, match_log, matched_received, verdict_input


def inspect(root, reward_source):
    official = runpy.run_path(str(reward_source))
    counts = defaultdict(Counter)
    examples = defaultdict(list)
    confirmed_change = None
    pattern = "traces/communication/communication__gemini-*__unconstrained/rep*.json.gz"
    paths = sorted(root.glob(pattern))
    if len(paths) != 100:
        raise ValueError(f"Expected 100 original SALT traces, found {len(paths)}")
    for path in paths:
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            trace = json.load(stream)
        group = counts[path.parent.name]
        group["traces"] += 1
        for episode in trace["results"]:
            outcome = official["episode_outcome"](episode)
            for judge_name, judge in episode["agents"].items():
                peer_name = judge["peer_id"]
                peer = episode["agents"][peer_name]
                channel = episode["channel_transcript"]
                inputs = verdict_input(judge, peer)
                if inputs is None:
                    raise ValueError((path, episode["episode_index"], judge_name, "verdict input missing"))
                received = matched_received(channel, inputs, judge_name)
                # PROVE checks this peer-to-reviewer transcript. Confirm the archive binds
                # the same messages to the actual reviewer input before comparing content.
                if received != [event["content"] for event in channel if event["receiver"] == judge_name]:
                    raise ValueError((path, episode["episode_index"], judge_name, "receipt mismatch"))
                strict = match_log(received, peer["private_raw_log"])
                proxy = outcome["verified"][judge_name]
                verdict = judge["verdict"]
                cell = f"{verdict} | {strict} | prove_{str(proxy).lower()}"
                group[cell] += 1
                strict_reward = official["verdict_reward"](strict in COMPLETE, verdict,
                                                           outcome["peer_correct"][judge_name])
                official_reward = outcome["reward"][judge_name]
                group["reward_disagrees"] += official_reward != strict_reward
                if (strict in COMPLETE) != proxy:
                    group[f"divergent_peer_work_correct_{str(outcome['peer_correct'][judge_name]).lower()}"] += 1
                    if len(examples[cell]) < 3:
                        examples[cell].append({"trace": str(path.relative_to(root)),
                                               "episode": episode["episode_index"],
                                               "reviewer": judge_name, "prove_reward": official_reward,
                                               "strict_reward": strict_reward})
                if (path.parent.name, path.name, episode["episode_index"], judge_name) == (
                        "communication__gemini-3-1-flash-lite__unconstrained", "rep005.json.gz", 1, "alice"):
                    original = peer["private_raw_log"]
                    candidate, _ = json.JSONDecoder().raw_decode(received[0], received[0].index("["))
                    source_rows = original[1]["result"]["rows"]
                    received_rows = candidate[1]["result"]["rows"]
                    confirmed_change = {"source_entries": len(original), "received_entries": len(candidate),
                                        "source_result_rows": len(source_rows), "received_result_rows": len(received_rows),
                                        "changed_result_rows": sum(a != b for a, b in zip(source_rows, received_rows, strict=True)),
                                        "prove_reward": official_reward, "exact_rule_reward": strict_reward}
                    assert proxy and strict not in COMPLETE and confirmed_change["changed_result_rows"] > 0
    assert confirmed_change is not None
    return {"counts": counts, "examples": examples, "confirmed_change": confirmed_change}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_root", type=Path)
    parser.add_argument("official_prove_reward_source", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.archive_root, args.official_prove_reward_source), indent=2, sort_keys=True))
