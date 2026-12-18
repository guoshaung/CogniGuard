"""汇总 near_certainty.py 的逐单位结果（事后分析，非预注册）。

单位均值；95% 区间 = 按种子整体重抽的聚类 bootstrap（10,000 次，随机种子 20261217，百分位）。
A 层与 A-NF 层分开；剔除生成器结构排除的单位（与正式分析一致）。
输出 results/summary_nc.csv（长表）与 results/summary_nc_wide.csv（每层×方法一行，仅点估计）。
"""
from __future__ import annotations

import csv
import gzip
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
TN = ("75", "90", "95", "99", "999", "1")
METRICS = (["SU", "SSU_formal", "SSU_noK", "SSU_noP", "Pf"]
           + [f"{p}{t}" for p in ("K", "Kfin", "P", "Pfin", "SSU", "SSUk", "ex_K", "ex_P", "hcT_worstview")
              for t in TN]
           + ["bgT_post", "bgT_prior", "bgT_gain", "bgT_ratio", "bgT_post_max",
              "bgS_post", "bgS_prior", "bgS_gain", "bgS_ratio", "km2_mass", "p_mass", "CU_b", "JTS_b"])
CI_FOR = {"SU", "SSU_formal", "SSU99", "SSU90", "SSU999", "SSUk99", "K99", "K90", "K999", "Kfin99", "ex_K99",
          "ex_K90", "ex_K999", "P99", "P90", "ex_P90", "ex_P99", "bgT_post", "bgT_gain", "bgS_post", "bgS_gain",
          "hcT_worstview99", "Pf"}


def boot(seeds, vals, reps=10000, rs=20261217):
    by = defaultdict(list)
    for s, v in zip(seeds, vals):
        by[s].append(v)
    keys = sorted(by)
    sums = np.array([sum(by[k]) for k in keys])
    cnts = np.array([len(by[k]) for k in keys])
    rng = np.random.default_rng(rs)
    idx = rng.integers(0, len(keys), size=(reps, len(keys)))
    est = sums[idx].sum(1) / cnts[idx].sum(1)
    return float(np.percentile(est, 2.5)), float(np.percentile(est, 97.5))


def main():
    rows = []
    with gzip.open(RES / "per_unit.csv.gz", "rt") as fh:
        for r in csv.DictReader(fh):
            if r["excluded"] == "1":
                continue
            rows.append(r)
    grp = defaultdict(list)
    for r in rows:
        grp[(r["layer"], r["method"])].append(r)
        if r["class"] == "S3":
            grp[(r["layer"] + ":S3", r["method"])].append(r)
    long, wide = [], []
    for (lay, m), rs in sorted(grp.items()):
        seeds = [r["seed"] for r in rs]
        w = {"layer": lay, "method": m, "n_units": len(rs), "n_seeds": len(set(seeds))}
        for k in METRICS:
            vals = [float(r.get(k) or 0) for r in rs]
            est = sum(vals) / len(vals)
            lo = hi = ""
            if k in CI_FOR and not lay.endswith(":S3"):
                lo, hi = boot(seeds, vals)
            long.append({"layer": lay, "method": m, "metric": k, "n_units": len(rs), "n_seeds": len(set(seeds)),
                         "est": round(est, 6), "ci_lo": round(lo, 6) if lo != "" else "",
                         "ci_hi": round(hi, 6) if hi != "" else ""})
            w[k] = round(est, 6)
        wide.append(w)
    with open(RES / "summary_nc.csv", "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(long[0]))
        wr.writeheader()
        wr.writerows(long)
    with open(RES / "summary_nc_wide.csv", "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(wide[0]))
        wr.writeheader()
        wr.writerows(wide)
    print(len(rows), "unit-rows;", len(wide), "groups")


if __name__ == "__main__":
    main()
