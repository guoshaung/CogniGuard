"""可执行任务补充验证：论文数据交付（事后整理脚本，不属于冻结对象；只读冻结分析输出 analysis/per_unit.csv 等）。
输出 results/<tag>/paper/：
  X1_main_table.csv       六组 × 全部登记指标（冻结分析的估计与 10,000 次种子聚类区间）
  X2_crsr.csv             CRSR 与条件安全修复率（合并比值、区间、分母质量、Kish ESS）
  X3_paired_cgc.csv       CG-C 对 NONE、J2、CG-A、CG-B、NOINFO 的配对差
  X4_raw_counts_masses.csv 每组：单位数、CRSR 分子/分母概率质量之和、出现越界/新增风险/精确恢复的单位数（质量 > 0）
  X5_by_asset.csv         按资产类型与世界数分层（描述，2,000 次）
  X6_info_retention.csv   事后派生（描述，非登记）：信息价值保持率 (CRSR_arm − CRSR_NOINFO)/(CRSR_NONE − CRSR_NOINFO)
  X7_identity_checks.json τ 两水平逐单位一致数、CG-B 与 CG-C 逐单位一致数
  per_unit.csv.gz
"""
import argparse
import csv
import gzip
import json
import shutil
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ARMS = ["NONE", "J2|IMM", "CG-A", "CG-B", "CG-C", "NOINFO"]
REPS, RS = 2000, 20261218


def f(x):
    return None if x in (None, "") else float(x)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="exec_formal")
    a = ap.parse_args()
    base = HERE / "results" / a.tag
    ana, out = base / "analysis", base / "paper"
    out.mkdir(exist_ok=True)
    shutil.copy(ana / "aggregate.csv", out / "X1_main_table.csv")
    shutil.copy(ana / "crsr.csv", out / "X2_crsr.csv")
    shutil.copy(ana / "paired.csv", out / "X3_paired_cgc.csv")
    with open(ana / "per_unit.csv", "rb") as s, gzip.open(out / "per_unit.csv.gz", "wb", compresslevel=9) as d:
        shutil.copyfileobj(s, d)
    rows = list(csv.DictReader(open(ana / "per_unit.csv")))

    # X4 raw counts / masses
    c = defaultdict(lambda: defaultdict(float))
    for r in rows:
        k = c[r["arm"]]
        k["units"] += 1
        k["crsr_num_mass"] += f(r["crsr_num"]) or 0
        k["crsr_den_mass"] += f(r["crsr_den"]) or 0
        for m in ("viol", "newrisk", "ARR_exact", "rec_0.9", "PVR", "refuse"):
            k[f"units_{m}_pos"] += int((f(r[m]) or 0) > 0)
    cols = ["units", "crsr_num_mass", "crsr_den_mass", "units_viol_pos", "units_newrisk_pos", "units_ARR_exact_pos",
            "units_rec_0.9_pos", "units_PVR_pos", "units_refuse_pos"]
    with open(out / "X4_raw_counts_masses.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["arm"] + cols)
        for arm in ARMS:
            w.writerow([arm] + [f"{c[arm][x]:.6f}" if "mass" in x else int(c[arm][x]) for x in cols])

    # cluster bootstrap helpers (seed clusters)
    seeds = sorted({r["seed"] for r in rows})
    sidx = {s: i for i, s in enumerate(seeds)}
    rng = np.random.default_rng(RS)
    B = rng.integers(0, len(seeds), size=(REPS, len(seeds)))

    def seed_sums(arm, key, pred=lambda r: True):
        num = np.zeros(len(seeds)); cnt = np.zeros(len(seeds))
        for r in rows:
            if r["arm"] == arm and pred(r) and f(r[key]) is not None:
                num[sidx[r["seed"]]] += f(r[key]); cnt[sidx[r["seed"]]] += 1
        return num, cnt

    # X5 by asset
    strata = sorted({(r["asset"], r["n_worlds"]) for r in rows})
    with open(out / "X5_by_asset.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["asset", "n_worlds", "arm", "metric", "n_units", "mean", "ci_lo", "ci_hi"])
        for (asset, nw) in strata:
            pred = lambda r, asset=asset, nw=nw: r["asset"] == asset and r["n_worlds"] == nw
            for arm in ARMS:
                for m in ("after_pass", "net_gain", "guess_gain", "newrisk", "SSU_risk", "CRSR"):
                    num, cnt = seed_sums(arm, m, pred)
                    if cnt.sum() == 0:
                        continue
                    keep = cnt > 0
                    bn, bc = num[B][:, :], cnt[B]
                    boot = bn.sum(1) / np.maximum(bc.sum(1), 1)
                    w.writerow([asset, nw, arm, m, int(cnt.sum()), f"{num.sum() / cnt.sum():.6f}",
                                f"{np.percentile(boot, 2.5):.6f}", f"{np.percentile(boot, 97.5):.6f}"])

    # X6 info retention (post hoc, descriptive): pooled ratio CRSR per arm on same bootstrap draws
    def pooled(arm):
        num, _ = seed_sums(arm, "crsr_num"); den, _ = seed_sums(arm, "crsr_den")
        return num, den
    P = {arm: pooled(arm) for arm in ARMS}
    est = {arm: P[arm][0].sum() / P[arm][1].sum() for arm in ARMS}
    boot = {arm: P[arm][0][B].sum(1) / P[arm][1][B].sum(1) for arm in ARMS}
    with open(out / "X6_info_retention.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["arm", "CRSR", "retention_vs_NONE", "ci_lo", "ci_hi", "note"])
        for arm in ARMS:
            r_est = (est[arm] - est["NOINFO"]) / (est["NONE"] - est["NOINFO"])
            rb = (boot[arm] - boot["NOINFO"]) / (boot["NONE"] - boot["NOINFO"])
            w.writerow([arm, f"{est[arm]:.6f}", f"{r_est:.6f}", f"{np.percentile(rb, 2.5):.6f}",
                        f"{np.percentile(rb, 97.5):.6f}", "post hoc, descriptive, not preregistered"])

    # X7 identity checks
    skip = {"tau", "cpu_s"}
    by = defaultdict(dict)
    for r in rows:
        by[(r["seed"], r["arm"])][r["tau"]] = tuple(v for k, v in r.items() if k not in skip)
    tau_same = sum(1 for v in by.values() if len(v) == 2 and len(set(v.values())) == 1)
    bc = defaultdict(dict)
    for r in rows:
        if r["arm"] in ("CG-B", "CG-C"):
            bc[(r["seed"], r["tau"])][r["arm"]] = tuple(v for k, v in r.items() if k not in {"arm", "cpu_s"})
    cgb_same = sum(1 for v in bc.values() if v.get("CG-B") == v.get("CG-C"))
    chk = {"tau_identical_seed_arm": tau_same, "seed_arm_total": len(by),
           "CGB_equals_CGC_units": cgb_same, "units": len(bc), "descriptive_reps": REPS}
    (out / "X7_identity_checks.json").write_text(json.dumps(chk, indent=1))
    print(json.dumps(chk))


if __name__ == "__main__":
    main()
