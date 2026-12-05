"""Recalculate ContextGuard-RAG's published comparison and inspect its release rule."""

import argparse
from decimal import Decimal
import json
from pathlib import Path
import re


DATASETS = ("PrivacyQA", "MedQA", "LegalBench")
METHODS = ("Vanilla RAG", "Self-RAG", "DP-RAG", "Synth-RAG", "LPRAG",
           "AirGapAgent", "1-2-3 Check", "CG-RAG")


def section(text, first, last):
    return text.split(first, 1)[1].split(last, 1)[0]


def read_rows(text, decimals):
    numbers = re.compile(r"(?<!\S)\d+\.\d+(?!\S)")
    return [values for line in text.splitlines()
            if len(values := numbers.findall(line)) == decimals]


def comparison(text):
    main_table = section(text, "\nTable 3. Main results", "\nvs. Vanilla")
    cells = read_rows(main_table, 12)
    if len(cells) != len(METHODS):
        raise ValueError("Expected eight methods in PDF text extraction of Table 3")
    by_method = {method: list(map(Decimal, row)) for method, row in zip(METHODS, cells, strict=True)}
    ours = by_method["CG-RAG"]
    rows = {}
    reductions = {}
    for dataset_index, dataset in enumerate(DATASETS):
        index = 4 * dataset_index
        strongest_utility = max(values[index + 2] for method, values in by_method.items()
                                if method != "CG-RAG")
        rows[dataset] = {
            "ours_has_lowest_civr": all(ours[index] < values[index] for method, values in by_method.items()
                                       if method != "CG-RAG"),
            "baseline_methods_with_higher_rouge_l": [
                method for method, values in by_method.items() if values[index + 2] > ours[index + 2]
            ],
            "rouge_l_gap_to_best_baseline_points": str(strongest_utility - ours[index + 2]),
        }
        reductions[dataset] = {
            method: str(((baseline[index] - ours[index]) * 100 / baseline[index]).quantize(Decimal("0.1")))
            for method, baseline in by_method.items() if method in ("Vanilla RAG", "AirGapAgent", "1-2-3 Check")
        }

    domains_table = section(text, "\nTable 4. Per-domain", "\n6.3. Cross-LLM Generalization")
    domain_records = []
    for line in domains_table.splitlines():
        found = re.fullmatch(r"(.+? \([^)]+\))\s+((?:\d+\.\d+\s*){4})", line.strip())
        if found is None:
            continue
        domain = found.group(1)
        *baselines, ours_domain = [Decimal(n) for n in found.group(2).split()]
        gap = min(baselines) - ours_domain
        domain_records.append({
            "domain": domain, "best_baseline_minus_ours_percentage_points": str(gap),
            "compatible_with_at_least_four_points_after_rounding": gap + Decimal("0.1") >= 4,
        })
    if len(domain_records) != 6:
        raise ValueError("Expected six domains in Table 4")
    return rows, reductions, domain_records


def release_rule(text):
    algorithms = section(text, "\nAlgorithm 2 ContextGuard generation with firewall.",
                         "\n4.6. Training Pipeline")
    statements = {i: line for i, line in re.findall(r"^(\d+):\s+(.*)$", algorithms, re.MULTILINE)}
    if set(statements) != {str(i) for i in range(1, 11)}:
        raise ValueError("Expected ten lines in Algorithm 2")
    max_regen = re.search(r"^Max regen\. T (\d+)$", text, re.MULTILINE)
    return {
        "loop_guard_contains_both_score_and_retry_limit": (
            "while Vt > τ and t < T do" in statements["4"]
        ),
        "published_return_after_loop_is_unconditional": statements["10"].strip() == "return at",
        "max_regenerations_in_table_2": int(max_regen.group(1)),
    }


def inspect(text):
    tradeoff, reductions, domains = comparison(text)
    return {
        "table_3_civr_and_rouge_l_tradeoff": tradeoff,
        "table_3_civr_relative_reductions_recalculated_percent": reductions,
        "table_4_strongest_civr_baseline": domains,
        "algorithm_2_release_rule": release_rule(text),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paper_text", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.paper_text.read_text()), indent=2, sort_keys=True))
