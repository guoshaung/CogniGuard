"""v29 论文数据交付（事后整理脚本，不属于冻结对象，不改变任何冻结文件或已有结果）。
只读：results/formal/units_w*.jsonl 与 results/formal/analysis/*.csv|json（由冻结的 analyze_v29.py 生成）。
输出 results/formal/paper/：
  T1_main_table.csv          两层 × 十组：主要风险 / 效用 / 联合指标（均值与种子聚类 95% 区间）
  T2_ssu_variants.csv        SSU 各定义（exact / risk / viol / abs0.9 / strict；task 与 proxy）
  T3_hypotheses.csv          H1–H3（Holm）与 H4（描述）
  T4_paired_cgc.csv          CG-C 对 CG-A、CG-B、GP-C、J2 的配对差（两层，全部登记指标）
  T5_raw_counts_masses.csv   原始计数与概率质量：单位数、出现精确恢复/越界/新风险的单位数、
                             KM-v2 与 P 层残余质量（精确分数求和）、证书拒绝计数、GP-C/CG-C 树相同数
  T6_by_tau.csv              按 τ 分层的主要指标（描述，种子聚类区间）
  F1_tradeoff.csv            图数据：猜中增益 vs SSU-risk（两层、十组）
  F2_cap_sensitivity.csv     图数据：三个评价上限（C0.5×2 / C0.75×3 / C0.9×5）与绝对阈值下的风险
  F3_by_worlds.csv           图数据：按世界数分箱的 CG-C、J2、MOD、NONE 主要指标
  per_unit.csv.gz            冻结分析输出 per_unit.csv 的压缩副本（只含指标，无轨迹）
用法： <python> -B experiments/v29_cgc/deliver/deliver_v29.py --tag formal
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import shutil
import sys
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
V29 = HERE.parent
sys.path.insert(0, str(V29))
import analyze_v29 as AZ  # noqa: E402  (只调用其只读函数 get / cluster_boot)

ARMS = AZ.ARMS
LAYERS = ["A", "ANF"]
MAIN_METRICS = ["guess_rate", "guess_gain", "guess_ratio", "priv_gain", "PVR", "ARR_exact", "viol", "sat",
                "newrisk", "strict_newrisk", "loose_newrisk", "rec_0.75", "rec_0.9", "SU_task", "SU_proxy",
                "refuse", "SSU_exact_task", "SSU_risk_task", "SSU_strict_task", "cpu_s"]
SSU = ["SSU_exact_task", "SSU_risk_task", "SSU_viol_task", "SSU_abs0.9_task", "SSU_strict_task",
       "SSU_exact_proxy", "SSU_risk_proxy"]
CAPS = ["C0.5x2", "C0.75x3", "C0.9x5"]
REPS = 2000  # 描述性分层表与图数据用 2000 次（正式检验与主表区间沿用冻结分析的 10000 次）


def fmt(x):
    return "" if x is None else f"{x:.6f}"


def boot(vals_by_seed, reps=REPS):
    if not vals_by_seed:
        return None, None, None
    m, lo, hi, _ = AZ.cluster_boot(vals_by_seed, reps=reps)
    return m, lo, hi


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="formal")
    a = ap.parse_args()
    base = V29 / "results" / a.tag
    ana, out = base / "analysis", base / "paper"
    out.mkdir(exist_ok=True)

    agg = defaultdict(dict)
    for r in csv.DictReader(open(ana / "aggregate.csv")):
        agg[(r["layer"], r["arm"])][r["metric"]] = r

    # T1 / T2 / F1 from frozen aggregate (10000-rep intervals)
    def write_agg(name, metrics):
        with open(out / name, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["layer", "arm", "metric", "n_units", "mean", "ci_lo", "ci_hi"])
            for lay in LAYERS:
                for arm in ARMS:
                    for m in metrics:
                        r = agg[(lay, arm)].get(m)
                        if r:
                            w.writerow([lay, arm, m, r["n_units"], r["mean"], r["ci_lo"], r["ci_hi"]])
    write_agg("T1_main_table.csv", MAIN_METRICS)
    write_agg("T2_ssu_variants.csv", SSU)
    with open(out / "F1_tradeoff.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["layer", "arm", "guess_gain", "gg_lo", "gg_hi", "SSU_risk_task", "ssu_lo", "ssu_hi",
                    "SU_task", "newrisk"])
        for lay in LAYERS:
            for arm in ARMS:
                d = agg[(lay, arm)]
                w.writerow([lay, arm, d["guess_gain"]["mean"], d["guess_gain"]["ci_lo"], d["guess_gain"]["ci_hi"],
                            d["SSU_risk_task"]["mean"], d["SSU_risk_task"]["ci_lo"], d["SSU_risk_task"]["ci_hi"],
                            d["SU_task"]["mean"], d["newrisk"]["mean"]])

    shutil.copy(ana / "hypotheses.csv", out / "T3_hypotheses.csv")
    with open(out / "T4_paired_cgc.csv", "w", newline="") as f:
        rd = csv.DictReader(open(ana / "paired.csv"))
        w = csv.DictWriter(f, fieldnames=rd.fieldnames)
        w.writeheader()
        for r in rd:
            if r["b"] in ("CG-A", "CG-B", "GP-C", "J2|IMM"):
                w.writerow(r)
    with open(ana / "per_unit.csv", "rb") as src, gzip.open(out / "per_unit.csv.gz", "wb", compresslevel=9) as dst:
        shutil.copyfileobj(src, dst)

    # raw units
    rows, dup = AZ.load(a.tag)
    assert not dup, "duplicate keys"
    excluded = {(r["layer"], r["seed"], r["tau"]) for r in rows if r.get("excluded")}
    rows = [r for r in rows if r["layer"] in LAYERS and r["arm"] in ARMS
            and (r["layer"], r["seed"], r["tau"]) not in excluded]

    # T5 raw counts and masses
    acc = defaultdict(lambda: defaultdict(int))
    mass = defaultdict(lambda: {"km2": Fraction(0), "p": Fraction(0)})
    cert = defaultdict(lambda: defaultdict(int))
    tree = defaultdict(dict)
    for r in rows:
        k = (r["layer"], r["arm"])
        e = r.get("eval_v2") or {}
        c = acc[k]
        c["units"] += 1
        c["coverage_pos_units"] += int((r.get("task_coverage") or 0) > 0)
        for key, lab in [("ex_exact", "units_exact_recovery"), ("ex_abs0.9", "units_abs0.9"),
                         ("ex_C0.75x3:viol", "units_viol"), ("ex_C0.75x3:sat", "units_sat"),
                         ("ex_C0.75x3:newge", "units_newrisk"), ("ex_C0.5x2:newge", "units_strict_newrisk")]:
            c[lab] += int(e.get(key) or 0)
        c["units_PVR_pos"] += int((e.get("PVR") or 0) > 0)
        mass[k]["km2"] += Fraction(r.get("km2_mass") or "0")
        mass[k]["p"] += Fraction(r.get("p_mass") or "0")
        for ck, cv in (r.get("stats_cg") or {}).items():
            cert[k][ck] += int(cv)
        tree[(r["layer"], r["seed"], r["tau"])][r["arm"]] = r.get("tree_sha")
    teq = defaultdict(lambda: [0, 0])
    for (lay, _, _), d in tree.items():
        if "CG-C" in d and "GP-C" in d:
            teq[lay][1] += 1
            teq[lay][0] += int(d["CG-C"] == d["GP-C"])
    cert_keys = sorted({ck for v in cert.values() for ck in v})
    cols = ["units", "coverage_pos_units", "units_exact_recovery", "units_abs0.9", "units_viol", "units_sat",
            "units_newrisk", "units_strict_newrisk", "units_PVR_pos"]
    with open(out / "T5_raw_counts_masses.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["layer", "arm"] + cols + ["km2_residual_mass_sum", "km2_residual_mass_mean",
                                              "p_residual_mass_sum", "p_residual_mass_mean"]
                   + [f"cert_{ck}" for ck in cert_keys] + ["tree_equal_GPC_CGC", "tree_pairs"])
        for lay in LAYERS:
            for arm in ARMS:
                k = (lay, arm)
                n = acc[k]["units"]
                ms = mass[k]
                w.writerow([lay, arm] + [acc[k][c] for c in cols]
                           + [str(ms["km2"]) if ms["km2"].denominator < 10**12 else f"{float(ms['km2']):.10g}",
                              f"{float(ms['km2']) / n:.6f}",
                              str(ms["p"]) if ms["p"].denominator < 10**12 else f"{float(ms['p']):.10g}",
                              f"{float(ms['p']) / n:.6f}"]
                           + [cert[k].get(ck, 0) for ck in cert_keys]
                           + ([teq[lay][0], teq[lay][1]] if arm in ("CG-C", "GP-C") else ["", ""]))

    # T6 by tau, F2 caps, F3 by worlds (descriptive, cluster bootstrap)
    by = defaultdict(lambda: defaultdict(list))  # (lay, arm, stratum, metric) -> seed -> vals
    def add(lay, arm, strat, m, seed, v):
        if v is not None:
            by[(lay, arm, strat, m)][seed].append(v)

    def wbin(n):
        return "<=16" if n <= 16 else "17-32" if n <= 32 else "33-64" if n <= 64 else "65-128" if n <= 128 else ">128"
    T6M = ["guess_gain", "newrisk", "viol", "SU_task", "SSU_risk_task", "SSU_exact_task", "refuse"]
    for r in rows:
        lay, arm, seed = r["layer"], r["arm"], r["seed"]
        cov = (r.get("task_coverage") or 0) > 0
        for m in T6M:
            if m in AZ.TASK_METRICS and not cov:
                continue
            v = AZ.get(r, m)
            add(lay, arm, "tau=" + r["tau"], m, seed, v)
            if arm in ("CG-C", "J2|IMM", "MOD", "NONE"):
                add(lay, arm, "worlds" + wbin(r["n_worlds"]), m, seed, v)
        e = r.get("eval_v2") or {}
        for cap in CAPS:
            for kind in ("viol", "sat", "newge"):
                add(lay, arm, cap, kind, seed, e.get(f"R_{cap}:{kind}"))
        for th in ("0.75", "0.9", "0.99"):
            add(lay, arm, "abs" + th, "recover", seed, e.get(f"R_abs{th}"))

    def dump(name, pred):
        with open(out / name, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["layer", "arm", "stratum", "metric", "n_units", "n_seeds", "mean", "ci_lo", "ci_hi"])
            for (lay, arm, st, m), sv in sorted(by.items(), key=lambda kv: (kv[0][0], ARMS.index(kv[0][1]), kv[0][2], kv[0][3])):
                if pred(st):
                    mm, lo, hi = boot(sv)
                    w.writerow([lay, arm, st, m, sum(len(v) for v in sv.values()), len(sv), fmt(mm), fmt(lo), fmt(hi)])
    dump("T6_by_tau.csv", lambda s: s.startswith("tau="))
    dump("F2_cap_sensitivity.csv", lambda s: s.startswith("C") or s.startswith("abs"))
    dump("F3_by_worlds.csv", lambda s: s.startswith("worlds"))

    meta = {"tag": a.tag, "units_used": len(rows), "excluded_units": len(excluded),
            "descriptive_bootstrap_reps": REPS, "source": "units_w*.jsonl + analysis/ (frozen analyze_v29 outputs)"}
    (out / "deliver_meta.json").write_text(json.dumps(meta, indent=1))
    print(json.dumps(meta))


if __name__ == "__main__":
    main()
