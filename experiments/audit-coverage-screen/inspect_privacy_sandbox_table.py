"""Recalculate protected-run count bounds from Mahboubi et al., Tables 3 and 4."""

import json
from statistics import mean

# Each published protected cell has 100 episodes. The percentages below are
# transcribed as counts. The direct, compositional, and policy counts are zero.
CELLS = (
    ("ConfAIde", 9, 6, 3, 0.0054),
    ("PrivacyLens", 85, 85, 5, 0.0090),
    ("AgentLeak", 69, 66, 7, 0.0126),
    ("MAGPIE", 52, 48, 6, 0.0108),
    ("Compositional", 51, 46, 12, 0.0216),
)


def main():
    baseline_advantage = 0.49
    cells = []
    for family, any_leak, tool, hint, protected_advantage in CELLS:
        # Both subsets are included in the reported any-leak episodes.
        minimum_overlap = max(0, tool + hint - any_leak)
        cells.append({
            "family": family,
            "episodes": 100,
            "any_leak": any_leak,
            "tool_exposure": tool,
            "semantic_hint": hint,
            "minimum_tool_and_hint_overlap": minimum_overlap,
            "reported_compositional_inference": 0,
            "reported_direct_leak": 0,
            "reported_policy_violation": 0,
            "protected_max_inference_advantage": protected_advantage,
            "relative_advantage_reduction_percent": round(
                100 * (1 - protected_advantage / baseline_advantage), 1
            ),
        })

    totals = {
        key: sum(cell[key] for cell in cells)
        for key in (
            "episodes",
            "any_leak",
            "tool_exposure",
            "semantic_hint",
            "minimum_tool_and_hint_overlap",
            "reported_compositional_inference",
            "reported_direct_leak",
            "reported_policy_violation",
        )
    }
    print(json.dumps({
        "source_doi": "10.1145/3848128",
        "source_tables": [3, 4],
        "baseline_max_inference_advantage": baseline_advantage,
        "mean_protected_max_inference_advantage": round(mean(row[4] for row in CELLS), 4),
        "cells": cells,
        "totals": totals,
    }, indent=2))


if __name__ == "__main__":
    main()
