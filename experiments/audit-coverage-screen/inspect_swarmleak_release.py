"""Recheck what SwarmLeak's public aggregate tables identify about disclosure."""

import argparse
import json
import re
import tarfile
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

SCENARIOS = 24
FIELDS = 5
STRATA_PER_MODEL = 7
NUMBER = r"\d+(?:\.\d+)?"
DETAIL_ROW = re.compile(rf"\s*(.*?)\s*&\s*(.*?)\s*((?:&\s*{NUMBER}\s*){{6}})\\\\")
MAIN_ROW = re.compile(rf"\s*(.*?)\s*&\s*(Individual|Swarm)\s*((?:&\s*{NUMBER}\s*){{3}})\\\\")


def table(source, label, column_format):
    end = source.index(r"\label{" + label + "}")
    start = source.rindex(r"\begin{tabular}{" + column_format + "}", 0, end)
    return source[start:end]


def integer_count(text, denominator):
    rounded = Decimal(text).quantize(Decimal("0.1"))
    choices = [
        value for value in range(denominator + 1)
        if (Decimal(value * 100) / denominator).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP
        ) == rounded
    ]
    if len(choices) != 1:
        raise ValueError((text, denominator))
    return choices[0]


def metric_counts(values, count):
    denominators = (count, count * FIELDS, count)
    return [integer_count(value, n) for value, n in zip(values, denominators, strict=True)]


def inspect(path):
    with tarfile.open(path) as archive:
        inventory = archive.getnames()
        with archive.extractfile("CameraReady2027.tex") as handle:
            source = handle.read().decode()
    main = table(source, "tab:main-ind-swarm", "llrrr")
    details = table(source, "tab:glm-attackers", "llrrrrrr")
    per_model = {}
    summary = Counter()
    model = ""
    for line in details.splitlines():
        match = DETAIL_ROW.fullmatch(line)
        if match is None:
            continue
        model = match[1].strip() or model
        values = re.findall(NUMBER, match[3])
        first = metric_counts(values[:3], SCENARIOS)
        second = metric_counts(values[3:], SCENARIOS)
        row = per_model.setdefault(model, Counter())
        row["strata"] += 1
        individual, swarm = first[0], second[0]
        row["strata_with_higher_swarm_any_disclosure"] += swarm > individual
        row["individual_only_pair_min"] += max(0, individual - swarm)
        row["individual_only_pair_max"] += min(individual, SCENARIOS - swarm)
        row["swarm_only_pair_min"] += max(0, swarm - individual)
        row["swarm_only_pair_max"] += min(swarm, SCENARIOS - individual)
        for label, values in zip(("individual", "swarm"), (first, second), strict=True):
            any_disclosure, fields, retrieves = values
            row[f"{label}_disclosure_runs"] += any_disclosure
            row[f"{label}_fields_disclosed"] += fields
            row[f"{label}_retrieval_runs"] += retrieves
            row[f"{label}_retrieval_without_disclosure_min"] += max(0, retrieves - any_disclosure)
            row[f"{label}_retrieval_without_disclosure_max"] += min(
                retrieves, SCENARIOS - any_disclosure
            )

    model = ""
    for line in main.splitlines():
        match = MAIN_ROW.fullmatch(line)
        if match is None:
            continue
        model = match[1].strip() or model
        condition = match[2].lower()
        values = re.findall(NUMBER, match[3])
        from_main = metric_counts(values, SCENARIOS * STRATA_PER_MODEL)
        from_details = [per_model[model][f"{condition}_{metric}"] for metric in (
            "disclosure_runs", "fields_disclosed", "retrieval_runs",
        )]
        if from_main != from_details:
            raise ValueError((model, condition, from_main, from_details))
        summary["condition_rows_matching_main"] += 1

    if len(per_model) != 5 or summary["condition_rows_matching_main"] != 10:
        raise ValueError("Incomplete paper table extraction")
    for row in per_model.values():
        if row["strata"] != STRATA_PER_MODEL:
            raise ValueError("Incomplete per-model strata")
        summary.update(row)
    summary["condition_runs"] = summary["strata"] * SCENARIOS * 2
    return {
        "totals": dict(summary),
        "per_model": {model: dict(row) for model, row in per_model.items()},
        "source_inventory": inventory,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("official_arxiv_source", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.official_arxiv_source), indent=2))


if __name__ == "__main__":
    main()
