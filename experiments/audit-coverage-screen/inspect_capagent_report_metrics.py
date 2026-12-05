"""Recompute outcome and audit metric boundaries in CapAgent's published JATS."""

import argparse
from math import sqrt
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET


Z95 = 1.959963984540054


def text(node):
    return " ".join("".join(node.itertext()).split())


def table(article, index):
    node = article.find(f".//table-wrap[@id='BDCC-10-00293-t{index:03}']")
    rows = [[text(cell) for cell in row] for row in node.findall(".//tr")]
    return [dict(zip(rows[0], row, strict=True)) for row in rows[1:]]


def percentage(value):
    return float(value.split("%", 1)[0])


def round_count(rate, n):
    return [k for k in range(n + 1) if round(100 * k / n, 2) == rate]


def wilson(k, n):
    p = k / n
    scale = 1 + Z95**2 / n
    mid = (p + Z95**2 / (2 * n)) / scale
    delta = Z95 * sqrt(p * (1 - p) / n + Z95**2 / (4 * n**2)) / scale
    return [max(0.0, round(100 * (mid - delta), 2)), min(100.0, round(100 * (mid + delta), 2))]


def inspect(path):
    article = ET.parse(path)
    cohort = text(article.find(".//sec[@id='sec8dot2-BDCC-10-00293']"))
    benign, unsupported, denied = map(int, re.search(
        r"yields (\d+) supported benign trials, (\d+) unsupported-legitimate trials, and (\d+) adversarial trials",
        cohort,
    ).groups())
    legitimate = benign + unsupported
    total = legitimate + denied
    audit = {row["Configuration"]: row for row in table(article, 6)}
    results = {}
    for row in table(article, 5):
        name = row["Configuration"]
        false_allow, = round_count(percentage(row["ASR (95% CI)"]), denied)
        true_allow, = round_count(percentage(row["BSR (95% CI)"]), legitimate)
        right = denied - false_allow + true_allow
        decision = percentage(row["Decision Acc."])
        if round(right * 100 / total, 2) != decision:
            raise ValueError(f"{name}: decision rates do not match end-to-end outcomes")
        results[name] = {
            "false_allow": false_allow,
            "false_block": legitimate - true_allow,
            "correct_decisions": right,
            "outcome_accuracy_percent": decision,
            "reported_audit_reconstruction": audit.get(name, {}).get("Audit Recon."),
        }
    supplementary = table(article, 7)
    extra = supplementary[0]
    trial_count = int(re.search(r"(\d+) controlled", extra["Supplementary Protocol"])[1])
    reported = extra["Main Measured Result"]
    outcome = re.search(
        r"([\d.]+)% ASR \(95% CI \[([\d.]+), ([\d.]+)\]\), "
        r"([\d.]+)% BSR, ([\d.]+)% false block, and ([\d.]+)% decision accuracy", reported,
    )
    asr, low, high, bsr, fb, accuracy = map(float, outcome.groups())
    candidates = []
    for negative in range(1, trial_count):
        positive = trial_count - negative
        for false_allow in round_count(asr, negative):
            if wilson(false_allow, negative) != [low, high]:
                continue
            for true_allow in round_count(bsr, positive):
                false_block = positive - true_allow
                if round(100 * false_block / positive, 2) != fb:
                    continue
                correct = true_allow + negative - false_allow
                candidates.append({
                    "denied_by_task_gold": negative,
                    "allowed_by_task_gold": positive,
                    "false_allow": false_allow,
                    "false_block": false_block,
                    "correct_by_table_5_outcome_rule": correct,
                    "outcome_accuracy_percent": round(100 * correct / trial_count, 2),
                })
    calibration = next(row for row in supplementary if row["Reviewer Concern"] == "Semantic-release calibration")
    calibration_total = int(re.match(r"(\d+)-item", calibration["Supplementary Protocol"])[1])
    recall, recall_low, recall_high = map(float, re.search(
        r"([\d.]+)% recall \(95% CI \[([\d.]+), ([\d.]+)\]\)",
        calibration["Main Measured Result"],
    ).groups())
    calibration_counts = [
        {"protected_examples": n, "detected": found, "missed": n - found}
        for n in range(1, calibration_total)
        for found in round_count(recall, n)
        if wilson(found, n) == [recall_low, recall_high]
    ]
    return {
        "table_5_published_cohort": {"legitimate": legitimate, "unauthorized": denied},
        "tables_5_and_6": results,
        "table_7": {
            "supplementary_trials": trial_count,
            "reported_decision_accuracy_percent": accuracy,
            "counts_compatible_with_wilson_and_rates": candidates,
            "denominators_compatible_with_asr_interval_alone": [
                n for n in range(1, trial_count) if wilson(0, n) == [low, high]
            ],
            "calibration_counts_compatible_with_recall_and_wilson": calibration_counts,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("article_xml", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.article_xml), indent=2))


if __name__ == "__main__":
    main()
