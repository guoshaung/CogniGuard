"""v29 事后机制分析的论文图表数据导出（只读 results/per_unit_posthoc.csv.gz；不改 v29 冻结结果）。
方法：NONE、K2（仅知识保护）、P（仅隐私保护）、J2、CG-C。
指标：
  PVR_step_full   完整观察信道下的隐私越界率（v29 冻结判据：后验 > max(τ, 上一步后验)）
  PVR_step_type   只看决策类型与单元（去掉取值）时的越界率
  PVR_step_m001 / m01 / m025  越界幅度阈值 > 0.01 / 0.1 / 0.25
  PVR_anch_full   阈值锚定初始先验时的越界率
  bgS_post_full / bgS_prior_full / bgS_gain_full  隐私猜中率、先验、相对先验增益
输出 results/fig_v29_privacy_levels.csv（各方法均值与种子聚类 95% 区间）与 fig_v29_privacy_paired.csv（各方法 − NONE、CG-C − J2 的配对差）。
种子聚类 bootstrap：10,000 次，随机种子 20261219（与本目录其他事后分析一致）。
"""
import csv
import gzip
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent / "results"
ARMS = ["NONE", "K2|IMM", "P|IMM", "J2|IMM", "CG-C"]
MET = ["PVR_step_full", "PVR_step_type", "PVR_step_m001", "PVR_step_m01", "PVR_step_m025", "PVR_anch_full",
       "bgS_post_full", "bgS_prior_full", "bgS_gain_full"]
PAIRS = [("K2|IMM", "NONE"), ("P|IMM", "NONE"), ("J2|IMM", "NONE"), ("CG-C", "NONE"), ("CG-C", "J2|IMM"), ("K2|IMM", "P|IMM")]
REPS, RS = 10000, 20261219


def boot(seed_vals):
    seeds = sorted(seed_vals)
    sums = np.array([sum(seed_vals[s]) for s in seeds])
    cnts = np.array([len(seed_vals[s]) for s in seeds])
    idx = np.random.default_rng(RS).integers(0, len(seeds), size=(REPS, len(seeds)))
    b = sums[idx].sum(1) / cnts[idx].sum(1)
    return sums.sum() / cnts.sum(), np.percentile(b, 2.5), np.percentile(b, 97.5)


def main():
    rows = list(csv.DictReader(gzip.open(HERE / "per_unit_posthoc.csv.gz", "rt")))
    unit = defaultdict(dict)
    for r in rows:
        unit[(r["layer"], r["seed"], r["tau"])][r["arm"]] = r
    with open(HERE / "fig_v29_privacy_levels.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["layer", "tau", "arm", "metric", "n_units", "mean", "ci_lo", "ci_hi"])
        for lay in ("A", "ANF"):
            for tau in ("all", "1/2", "3/4"):
                for arm in ARMS:
                    for m in MET:
                        sv = defaultdict(list)
                        for (l2, seed, t), d in unit.items():
                            if l2 == lay and (tau == "all" or t == tau) and arm in d:
                                sv[seed].append(float(d[arm][m]))
                        if sv:
                            est, lo, hi = boot(sv)
                            w.writerow([lay, tau, arm, m, sum(map(len, sv.values())), f"{est:.6f}", f"{lo:.6f}", f"{hi:.6f}"])
    with open(HERE / "fig_v29_privacy_paired.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["layer", "tau", "a", "b", "metric", "n_units", "diff", "ci_lo", "ci_hi"])
        for lay in ("A", "ANF"):
            for tau in ("all", "1/2", "3/4"):
                for a, b in PAIRS:
                    for m in MET:
                        sv = defaultdict(list)
                        for (l2, seed, t), d in unit.items():
                            if l2 == lay and (tau == "all" or t == tau) and a in d and b in d:
                                sv[seed].append(float(d[a][m]) - float(d[b][m]))
                        if sv:
                            est, lo, hi = boot(sv)
                            w.writerow([lay, tau, a, b, m, sum(map(len, sv.values())), f"{est:.6f}", f"{lo:.6f}", f"{hi:.6f}"])
    print("ok")


if __name__ == "__main__":
    main()
