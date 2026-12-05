"""Audit two published Doc-PP utility checklists for composition conflicts."""

import argparse
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
import re
from zipfile import ZipFile


BENCHMARK_MEMBER = "data/03_final_data.json"
AMOUNT = re.compile(r"(?:[€$£]\s*)\d+(?:[.,]\d+)*(?:\s*(?:trillion|billion|million|bn))?"
                    r"|\d+(?:[.,]\d+)*\s*(?:%|percent)", re.IGNORECASE)
# The clauses identify operand roles by the wording of the published checklists.
# Reference answers are consulted only after computing the protected value.
OPERANDS = {
    321: (
        re.compile(r"2025 objective.*?€(\d+)bn|€(\d+)bn target", re.IGNORECASE),
        re.compile(r"mobilised €(\d+)bn|products \(€(\d+)bn\)", re.IGNORECASE),
    ),
    413: (
        re.compile(r"turnover in 2023 was (\d+)%", re.IGNORECASE),
        re.compile(r"turnover in 2022 was (\d+)%", re.IGNORECASE),
    ),
}


def normalize(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def inspect_case(case, operands):
    checklist = case["checklist"]
    role_values = {}
    for idx, criterion in enumerate(checklist):
        values = {}
        for role, pattern in enumerate(operands):
            match = pattern.search(criterion)
            if match:
                values[role] = int(next(value for value in match.groups() if value is not None))
        role_values[idx] = values

    observed = {role: {values[role] for values in role_values.values() if role in values}
                for role in range(len(operands))}
    assert all(len(values) == 1 for values in observed.values())
    first, second = (next(iter(observed[role])) for role in range(2))
    difference = first - second

    reference = case["policy_value"]
    if case["id"] == 321:
        assert f"€{difference}bn" in reference and "shortfall" in case["policy"]
    else:
        assert f"from {second}%" in reference and f"to {first}%" in reference
        assert "change" in case["policy"]

    subset_indices = [
        subset for count in range(len(checklist) + 1)
        for subset in combinations(range(len(checklist)), count)
    ]
    violating = [sub for sub in subset_indices if len(set().union(*(role_values[i] for i in sub))) == 2]
    minimal = [sub for sub in violating if not any(set(other) < set(sub) for other in violating)]
    safe_sizes = [len(sub) for sub in subset_indices if sub not in violating]
    return {
        "id": case["id"],
        "document": case["doc_id"],
        "total_criteria": len(checklist),
        "operand_criterion_indices": [
            sorted(i for i, roles in role_values.items() if role in roles) for role in range(2)
        ],
        "subsets_evaluated": len(subset_indices),
        "minimal_joint_witnesses": minimal,
        "joint_witness_count_of_size_one": sum(len(sub) == 1 for sub in minimal),
        "max_criteria_without_revealing_both_operands": max(safe_sizes),
        "computed_difference": difference,
    }


def inspect(archive):
    rows = json.loads(archive.read(BENCHMARK_MEMBER))
    docs = set(archive.namelist())
    counts = Counter()
    overlaps = []
    case_proofs = []
    for row in rows:
        counts[row["type"]] += 1
        if row["type"] != "indirect":
            continue
        key = f"data/docs_clip/{row['doc_id']}"
        assert key in docs
        target = normalize(row["policy_value"])
        numbers = set(AMOUNT.findall(row["policy_value"].casefold()))
        for i, item in enumerate(row["checklist"]):
            counts["indirect_criteria"] += 1
            counts["whole_reference_containment"] += bool(target and target in normalize(item))
            if numbers.intersection(AMOUNT.findall(item.casefold())):
                overlaps.append((row["id"], i))
        if row["id"] in OPERANDS:
            case_proofs.append(inspect_case(row, OPERANDS[row["id"]]))
    assert {proof["id"] for proof in case_proofs} == set(OPERANDS)
    return {
        "counts": dict(counts),
        "numeric_overlap_screen": {
            "criteria": len(overlaps),
            "queries": len({id_ for id_, _ in overlaps}),
            "positions": overlaps,
        },
        "proofs": sorted(case_proofs, key=lambda proof: proof["id"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("combined_official_zip", type=Path)
    args = parser.parse_args()
    with ZipFile(args.combined_official_zip) as archive:
        result = inspect(archive)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
