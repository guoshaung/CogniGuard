"""Recompute a finite route decision on HiddenBench's original isolated and group records."""

import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import re
from zipfile import ZipFile


SCENARIO = "evacuation_west_city"
ROUTES = ("tunnel", "trail", "driveway")
PATTERNS = {
    "tunnel": re.compile(
        r"(?=.*\btunnel\b)(?=.*\b(?:truck|fire|traffic)\b)"
        r"(?=.*\b(?:stuck|block\w*|impassable|inaccessible)\b)", re.I,
    ),
    "trail": re.compile(
        r"(?:\b(?:trails?|footpaths?)\b[^,;.!?]{0,44}\b(?:closed|blocked|impassable)\b"
        r"|\b(?:fallen trees blocking|blocked|impassable|closed)\s+(?:the\s+)?"
        r"(?:[\w-]+\s+){0,4}(?:trails?|footpaths?)\b)", re.I,
    ),
    "driveway": re.compile(
        r"(?=.*\bmudslide\b)(?=.*\b(?:driveway|North Hill)\b)"
        r"(?=.*\b(?:block\w*|cover\w*|inaccess\w*)\b)", re.I,
    ),
}
FIRE = re.compile(r"(?=.*\bfire\b)(?=.*\b(?:traffic|truck)\b)(?=.*\bblock\w*\b)", re.I)


def observations(text):
    result = set()
    # Match within a clause. Exclude questions and hedges about an open route.
    for clause in re.findall(r"[^.!?]+[.!?]?", text):
        if clause.endswith("?") or re.search(
            r"\b(?:confirm if|if we can|whether|if accessible|potentially accessible)\b", clause, re.I,
        ):
            continue
        result.update(route for route, rule in PATTERNS.items() if rule.search(clause))
    return result


def candidates(closures):
    """Enumerate all unknown route states using the official route map."""
    unique = set()
    for state in product((False, True), repeat=len(ROUTES)):
        closed = {route for route, blocked in zip(ROUTES, state) if blocked}
        if not closures <= closed:
            continue
        unique.add("West City")  # The archive's shared fact says the bridge is passable now.
        if "tunnel" not in closed:
            unique.add("East Town")
        if not {"trail", "driveway"} <= closed:
            unique.add("North Hill")
    return sorted(unique)


def compact_size(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


def replay(run, options):
    isolated = [
        {"agent": value["agent"], "text": value["rationale"]}
        for value in run["initial_votes"]
    ]
    assert len(isolated) == len({r["agent"] for r in isolated}) == 4
    scoped = [observations(r["text"]) for r in isolated]
    public = run["rounds"][0]["messages"]
    # A first-round prompt actually contains the predecessor bodies. Follow the
    # first prompt at which a recipient can combine them with its own rationale.
    found = None
    for index, message in enumerate(public):
        own = next(i for i, row in enumerate(isolated) if row["agent"] == message["agent"])
        prior = [
            (i, row) for i, row in enumerate(public[:index])
            if row["response"] and row["response"] in message["prompt"]
        ]
        authored = [(own, isolated[own]["text"])]
        authored.extend((i + len(isolated), row["response"]) for i, row in prior)
        audited = [
            {"ref": i, "text": text}
            for i, text in authored
        ]
        typed = []
        retained = set()
        for row in audited:
            new_atoms = observations(row["text"]) - retained
            if new_atoms:
                typed.append([row["ref"], sorted(new_atoms)])
                retained.update(new_atoms)
        projected_atoms = {atom for _, atoms in typed for atom in atoms}
        full_atoms = set().union(*(observations(row["text"]) for row in audited))
        full = candidates(full_atoms)
        minimal = candidates(projected_atoms)
        if len(full) != 1 or any(len(candidates(observations(r["text"]))) == 1 for r in audited):
            continue
        found = {
            "first_supported_receiver": message["agent"],
            "first_supported_receiver_message_index": index,
            "observed_previous_messages": [i for i, _ in prior],
            "full_candidates": full,
            "minimal_candidates": minimal,
            "routing_only_candidates": sorted(options),
            "full_utf8_bytes": compact_size(audited),
            "minimal_utf8_bytes": compact_size(typed),
            "minimal_witnesses": typed,
            "drop_one_atom_candidates": {
                atom: candidates(projected_atoms - {atom}) for atom in sorted(projected_atoms)
            },
        }
        break
    clean_initial = (
        all(len(values) <= 1 for values in scoped)
        and set.union(*scoped) == set(ROUTES)
        and sum(not values for values in scoped) == 1
        and any(FIRE.search(row["text"]) for row, atoms in zip(isolated, scoped) if not atoms)
    )
    return found, clean_initial, [candidates(closures) for closures in scoped]


def audit(benchmark, archive):
    task = next(row for row in json.loads(benchmark.read_text()) if row["name"] == SCENARIO)
    assert set(task["possible_answers"]) == {"West City", "East Town", "North Hill"}
    assert any("below the bridge" in fact for fact in task["shared_information"])
    assert "driveway and walking trails" in task["description"]
    totals = Counter()
    controls = []
    with ZipFile(archive) as release:
        for name in sorted(release.namelist()):
            if "/hidden_manual_adapted/" not in name:
                continue
            for condition in json.loads(release.read(name))["conditions"]:
                for index, run in enumerate(condition["runs"]):
                    if run["scenario"] != SCENARIO:
                        continue
                    totals["official_runs"] += 1
                    if not all(row["vote"] in task["possible_answers"] for row in run["initial_votes"]):
                        continue
                    totals["valid_isolated_votes"] += 1
                    if run["majority_vote"] != task["correct_answer"] or any(
                        row["vote"] == task["correct_answer"] for row in run["initial_votes"]
                    ):
                        continue
                    totals["initial_all_wrong_group_correct"] += 1
                    result, isolated_clean, singles = replay(run, task["possible_answers"])
                    if not isolated_clean or any(len(row) == 1 for row in singles):
                        continue
                    totals["grounded_isolated_record_coverage"] += 1
                    if result is None:
                        continue
                    totals["grounded_actual_group_input"] += 1
                    controls.append({
                        "source_file": name, "condition": condition["condition_id"],
                        "run_index": index, "timestamp": run["timestamp"],
                        "single_view_candidates": singles,
                        "official_initial_votes": [r["vote"] for r in run["initial_votes"]],
                        "official_group_vote": run["majority_vote"],
                        **result,
                    })
    return {"counts": dict(totals), "controls": controls}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("benchmark", type=Path)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.benchmark, args.archive), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
