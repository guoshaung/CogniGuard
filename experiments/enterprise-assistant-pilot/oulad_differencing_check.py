"""Structural check (no experiment): do individually-publishable aggregates on real OULAD student records combine
into individual-level disclosures under a static per-cell small-cell rule?

Static rule (typical disclosure-control practice): publish a count/outcome cell only if it covers >= K students.
Tracker pair: within one module-presentation, a published 1-attribute cell A and a published 2-attribute cell A&B
whose difference covers 1..K-1 students -> subtracting the two answers reveals the outcomes of that small group.
Data: OULAD studentInfo.csv (Kuzilek et al. 2017, CC BY 4.0). Output: counts only.
"""
import json
import os
from pathlib import Path

import pandas as pd

WS = Path(__file__).resolve().parents[3]
RAW = Path(os.environ.get("COGNIGUARD_RAW_DIR", WS / "data" / "raw")) / "oulad" / "extracted"
OUT = Path(__file__).resolve().parents[2] / "results" / "derived-knowledge-search"
ATTRS = ["gender", "region", "highest_education", "imd_band", "age_band", "disability"]
K = 5


def main():
    s = pd.read_csv(RAW / "studentInfo.csv")
    pairs = single = cells = 0
    hit = set()
    for (m, p), g in s.groupby(["code_module", "code_presentation"]):
        for a in ATTRS:
            for _, ga in g.groupby(a):
                if len(ga) < K:
                    continue
                cells += 1
                for b in ATTRS:
                    if b == a:
                        continue
                    for _, gab in ga.groupby(b):
                        rest = len(ga) - len(gab)
                        if len(gab) >= K and 1 <= rest < K:
                            pairs += 1
                            single += rest == 1
                            hit.add((m, p))
    res = {"students": len(s), "module_presentations": int(s.groupby(["code_module", "code_presentation"]).ngroups),
           "K": K, "published_1attr_cells": cells, "tracker_pairs_diff_1_to_K-1": pairs,
           "tracker_pairs_isolating_1_student": int(single), "module_presentations_affected": len(hit)}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "oulad_differencing_check.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
