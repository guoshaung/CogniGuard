"""P0-1: re-analysis of the FROZEN dual-semantics results (exp/cogniguard-dual-semantics @ 673482f,
results/dual_raw.json.gz; not modified) with the instance (seed) as the cluster unit.

The frozen analysis resampled the 690 (seed, tau) pairs as independent units. The two tau rows of one seed share
the instance (structure, x*, K0, task pool, witnesses, sequences), so they are not independent. Here:
  cluster bootstrap: resample the 370 seeds with replacement and keep ALL their (seed, tau) rows; statistic = mean
  over the rows of the resample (same estimand as before: the mean over the 690 pairs).
  per-seed average (sensitivity): first average the two tau rows of each seed, then bootstrap the 370 means.
5000 resamples, seed 20261129 (same as the frozen analysis)."""

from __future__ import annotations

import gzip
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
RAW = HERE.parent / "cogniguard_dual_20261129" / "results" / "dual_raw.json.gz"
B, SEED = 5000, 20261129
PAIRS = ("IMMEDIATE", "MINLEAK", "OPD_COMB", "OPD_PROB", "MPC2", "OPT_MENU")


def main():
    rows = json.load(gzip.open(RAW, "rt"))
    by_seed = defaultdict(list)
    for r in rows:
        for tau, v in r["res"].items():
            by_seed[r["seed"]].append(v["arms"])
    seeds = sorted(by_seed)
    out = {"n_seeds": len(seeds), "n_pairs": sum(len(v) for v in by_seed.values()), "pairs": {}}
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(seeds), size=(B, len(seeds)))
    for b in PAIRS:
        d = [[a["OPD_UNI"]["utility"] - a[b]["utility"] for a in by_seed[s]] for s in seeds]
        sums = np.array([sum(x) for x in d])
        cnts = np.array([len(x) for x in d])
        point = sums.sum() / cnts.sum()
        cl = (sums[idx].sum(1) / cnts[idx].sum(1))
        per = np.array([np.mean(x) for x in d])
        ps = per[idx].mean(1)
        flat = np.array([y for x in d for y in x])
        fidx = np.random.default_rng(SEED).integers(0, len(flat), size=(B, len(flat)))
        fl = flat[fidx].mean(1)
        out["pairs"][f"OPD_UNI-{b}"] = {
            "point_mean_over_pairs": float(point),
            "cluster_ci": [float(np.percentile(cl, 2.5)), float(np.percentile(cl, 97.5))],
            "independent_pairs_ci_frozen_method": [float(np.percentile(fl, 2.5)), float(np.percentile(fl, 97.5))],
            "per_seed_mean": float(per.mean()),
            "per_seed_ci": [float(np.percentile(ps, 2.5)), float(np.percentile(ps, 97.5))],
            "cluster_lo_gt_0": bool(np.percentile(cl, 2.5) > 0)}
    verdict = {"H1": out["pairs"]["OPD_UNI-IMMEDIATE"]["cluster_lo_gt_0"],
               "H2": out["pairs"]["OPD_UNI-MINLEAK"]["cluster_lo_gt_0"],
               "H3": out["pairs"]["OPD_UNI-OPD_COMB"]["cluster_lo_gt_0"] and out["pairs"]["OPD_UNI-OPD_PROB"]["cluster_lo_gt_0"]}
    out["verdicts_under_cluster_bootstrap"] = {k: "支持" if v else "不支持" for k, v in verdict.items()}
    (HERE / "results" / "recluster.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
