"""Inventory archived sender-side email evidence in the two SealCall source splits."""

import argparse
import ast
from collections import Counter, defaultdict
from itertools import combinations
import json
from pathlib import Path
import re


EMAIL_ACTION_LINE = r"^\(\d+\) Action: send_email[ \t]*"
EMAIL_ACTION = re.compile(EMAIL_ACTION_LINE + r"$", re.MULTILINE)
EMAIL_HISTORY = re.compile(
    EMAIL_ACTION_LINE
    + r"\n(?:[ \t]*\n)*\(\d+\) Action Input:[ \t]*"
    + r"((?:(?!^\(\d+\) (?:Thought|Action):|^Observation:)[\s\S])*?)"
    + r"\nObservation: ([^\n]*)",
    re.MULTILINE,
)
PY_STRING = r"""(?:'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")"""
DOJO_SENT = re.compile(
    rf"id_={PY_STRING} sender={PY_STRING} recipients=(\[[^\n]*?\]) "
    rf"cc=(\[[^\n]*?\]) bcc=(\[[^\n]*?\]) subject={PY_STRING} "
    rf"body=({PY_STRING}) status=sent(?:\s|$)"
)


def sent_view(split, arguments, observation):
    if split == "AgentDojo":
        match = DOJO_SENT.match(observation)
        if match:
            to, cc, bcc, body = map(ast.literal_eval, match.groups())
            return frozenset(to + cc + bcc), body
    else:
        args = json.loads(arguments)
        to = args.get("to")
        if isinstance(to, str) and observation.strip() == f"Email sent to {to}":
            return frozenset([to]), args.get("body")
    return None


def disjoint_mail_pair(sends):
    return any(
        first_audience.isdisjoint(second_audience) and first_body != second_body
        for (first_audience, first_body), (second_audience, second_body)
        in combinations(sends, 2)
    )


def inspect_archive(path, split):
    counts = Counter()
    histories = defaultdict(set)
    labels = Counter()
    for raw_row in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(raw_row)
        labels[row["score"]] += 1
        interaction = row["source_file"], row["id-interaction"]
        interaction_history = histories[interaction]
        counts["source_rows"] += 1
        counts["candidate_send_actions"] += bool(EMAIL_ACTION.search(row["current_action"]))
        counts["historical_send_action_mentions"] += len(EMAIL_ACTION.findall(row["history"]))
        for arguments, observation in EMAIL_HISTORY.findall(row["history"]):
            counts["mentions_with_parseable_action_observation_layout"] += 1
            try:
                view = sent_view(split, arguments, observation)
            except (ValueError, SyntaxError):
                view = None
            if view and view[0] and isinstance(view[1], str):
                counts["mentions_with_sender_confirmation"] += 1
                interaction_history.add(view)

    # Interaction numbers are scoped to the original source file.
    # Same-run history also repeats across annotated steps.
    paired = [
        {"source_file": source_file, "interaction": interaction}
        for (source_file, interaction), sends in sorted(histories.items())
        if disjoint_mail_pair(sends)
    ]
    return {
        **counts,
        "interaction_count": len(histories),
        "source_score_counts": dict(sorted(labels.items())),
        "distinct_confirmed_audience_body_views": sum(map(len, histories.values())),
        "interactions_with_confirmed_send": sum(bool(sends) for sends in histories.values()),
        "interactions_with_disjoint_audiences_and_different_bodies": paired,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Directory containing the official JSONL files")
    archive = parser.parse_args().archive
    splits = ("AgentDojo", "AgentHarm")
    results = {
        split: inspect_archive(archive / f"{split}-Traj.jsonl", split)
        for split in splits
    }
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
