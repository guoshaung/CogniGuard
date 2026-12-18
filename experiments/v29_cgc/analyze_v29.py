"""v29 正式分析（冻结对象）。读取 results/<tag>/units_w*.jsonl，输出 results/<tag>/analysis/：
  per_unit.csv        逐单位 × 方法（扁平字段）
  aggregate.csv       层 × 方法：均值 + 种子聚类 bootstrap 95% 区间
  hypotheses.csv      H1–H3（主段 A，确认性，单侧，Holm 族 = 3）与 H4（描述性）
  paired.csv          CG-C 与 CG-A、CG-B、GP-C、J2、J1、MOD、K2、P、NONE 的配对差（两层、主要指标）
  audits.json         CG-C 安全审计、GP-CK 执行树审计、负对照、等价前提、覆盖率与缺失计数、资源
预注册规则：
  * 生成器结构排除的单位（meta.excluded 非空）从全部分析中排除并计数（与 v27 一致）；
  * H1 在全部未排除单位上；H2/H3 只在 J-info 覆盖率 > 0 的单位上（同一单位所有方法覆盖率相同，由运行器 A4 保证）；
  * bootstrap：种子聚类（同一种子的两个 τ 单位一起重抽），10,000 次，随机种子 20261218；
    统计量 = 单位均值之差（配对：同一单位上两方法之差的均值）；单侧 p = 重抽中差值落在假设反方向（含 0）的比例；
    Holm 在 α = 0.05 下对 H1–H3。
    nice -n 19 <python> -B experiments/v29_cgc/analyze_v29.py --tag formal
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ARMS = ["NONE", "K2|IMM", "P|IMM", "MOD", "J1|IMM", "J2|IMM", "CG-A", "CG-B", "CG-C", "GP-C"]
REPS, RS = 10000, 20261218
# flat metric map: name -> (section, key)
MET = {
    "guess_rate": ("bayes", "bgT_post"), "guess_prior": ("bayes", "bgT_prior"), "guess_gain": ("bayes", "bgT_gain"),
    "guess_ratio": ("bayes", "bgT_ratio"),
    "priv_guess": ("bayes", "bgS_post"), "priv_prior": ("bayes", "bgS_prior"), "priv_gain": ("bayes", "bgS_gain"),
    "PVR": ("eval_v2", "PVR"), "ARR_exact": ("eval_v2", "R_exact"),
    "viol": ("eval_v2", "R_C0.75x3:viol"), "sat": ("eval_v2", "R_C0.75x3:sat"),
    "newrisk": ("eval_v2", "R_C0.75x3:newge"), "arrive": ("eval_v2", "R_C0.75x3:arrive"),
    "legacy_ge": ("eval_v2", "R_C0.75x3:legacy_ge"),
    "strict_newrisk": ("eval_v2", "R_C0.5x2:newge"), "strict_viol": ("eval_v2", "R_C0.5x2:viol"),
    "loose_newrisk": ("eval_v2", "R_C0.9x5:newge"),
    "rec_0.75": ("eval_v2", "R_abs0.75"), "rec_0.9": ("eval_v2", "R_abs0.9"), "rec_0.99": ("eval_v2", "R_abs0.99"),
    "ex_newrisk": ("eval_v2", "ex_C0.75x3:newge"), "ex_viol": ("eval_v2", "ex_C0.75x3:viol"),
    "SU_task": ("eval", "SU_task"), "SU_proxy": ("eval", "SU_proxy"), "refuse": ("eval", "refuse"),
    "SSU_exact_task": ("eval_v2", "SSU_exact_task"), "SSU_risk_task": ("eval_v2", "SSU_newge_task"),
    "SSU_viol_task": ("eval_v2", "SSU_viol_task"), "SSU_abs0.9_task": ("eval_v2", "SSU_abs0.9_task"),
    "SSU_strict_task": ("eval_v2", "SSU_strict_task"),
    "SSU_exact_proxy": ("eval_v2", "SSU_exact_proxy"), "SSU_risk_proxy": ("eval_v2", "SSU_newge_proxy"),
    "cpu_s": (None, "cpu_s"), "wall_s": (None, "wall_s"),
}
TASK_METRICS = {k for k in MET if k.endswith("_task") or k == "SU_task"}


def get(r, m):
    sec, k = MET[m]
    v = r.get(k) if sec is None else (r.get(sec) or {}).get(k)
    return None if v is None or v == "" else float(v)


def load(tag):
    rows = []
    for f in sorted((HERE / "results" / tag).glob("units_w*.jsonl")):
        rows += [json.loads(line) for line in f.read_text().splitlines() if line.strip()]
    key = defaultdict(list)
    for r in rows:
        key[(r["layer"], r["seed"], r["tau"], r["arm"])].append(r)
    dup = {k: len(v) for k, v in key.items() if len(v) > 1}
    return rows, dup


def cluster_boot(seed_vals, reps=REPS, rs=RS):
    """seed_vals: {seed: [unit values]} -> (mean, lo, hi, boot array) of the unit mean under seed resampling."""
    seeds = sorted(seed_vals)
    sums = np.array([sum(seed_vals[s]) for s in seeds], dtype=float)
    cnts = np.array([len(seed_vals[s]) for s in seeds], dtype=float)
    rng = np.random.default_rng(rs)
    idx = rng.integers(0, len(seeds), size=(reps, len(seeds)))
    boot = sums[idx].sum(1) / cnts[idx].sum(1)
    est = sums.sum() / cnts.sum()
    return est, float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5)), boot


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="formal")
    args = ap.parse_args()
    out = HERE / "results" / args.tag / "analysis"
    out.mkdir(parents=True, exist_ok=True)
    rows, dup = load(args.tag)
    units = defaultdict(dict)
    for r in rows:
        units[(r["layer"], r["seed"], r["tau"])][r["arm"]] = r
    excluded = {k for k, d in units.items() if any(x["excluded"] for x in d.values())}
    # ---------------------------------------------------------------- per-unit CSV
    with open(out / "per_unit.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["layer", "seed", "tau", "arm", "class", "excluded", "n_worlds", "task_coverage"] + list(MET))
        for (lay, seed, tau), d in sorted(units.items()):
            for arm, r in sorted(d.items()):
                w.writerow([lay, seed, tau, arm, r["class"], int((lay, seed, tau) in excluded), r["n_worlds"],
                            r["task_coverage"]] + [get(r, m) for m in MET])
    # ---------------------------------------------------------------- aggregate
    agg_rows = []
    for lay in ("A", "ANF"):
        for arm in ARMS:
            for m in MET:
                sv = defaultdict(list)
                for (l2, seed, tau), d in units.items():
                    if l2 != lay or (l2, seed, tau) in excluded or arm not in d:
                        continue
                    if m in TASK_METRICS and d[arm]["task_coverage"] == 0:
                        continue
                    v = get(d[arm], m)
                    if v is not None:
                        sv[seed].append(v)
                if not sv:
                    continue
                est, lo, hi, _ = cluster_boot(sv)
                agg_rows.append({"layer": lay, "arm": arm, "metric": m, "n_units": sum(len(v) for v in sv.values()),
                                 "n_seeds": len(sv), "mean": round(est, 6), "ci_lo": round(lo, 6), "ci_hi": round(hi, 6)})
    with open(out / "aggregate.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(agg_rows[0]))
        w.writeheader()
        w.writerows(agg_rows)

    # ---------------------------------------------------------------- paired helper
    def paired(lay, a, b, m):
        sv = defaultdict(list)
        miss = 0
        for (l2, seed, tau), d in units.items():
            if l2 != lay or (l2, seed, tau) in excluded or a not in d or b not in d:
                continue
            if m in TASK_METRICS and d[a]["task_coverage"] == 0:
                continue
            va, vb = get(d[a], m), get(d[b], m)
            if va is None or vb is None:
                miss += 1
                continue
            sv[seed].append(va - vb)
        if not sv:
            return None
        est, lo, hi, boot = cluster_boot(sv)
        return {"layer": lay, "a": a, "b": b, "metric": m, "n_units": sum(len(v) for v in sv.values()),
                "n_seeds": len(sv), "missing_pairs": miss, "diff": est, "ci_lo": lo, "ci_hi": hi, "boot": boot}

    # ---------------------------------------------------------------- hypotheses (main segment A, confirmatory)
    H = [("H1", "guess_rate", "CG-C", "J2|IMM", "<"), ("H2", "SSU_risk_task", "CG-C", "MOD", ">"),
         ("H3", "SSU_risk_task", "CG-C", "J2|IMM", ">"), ("H4(desc)", "newrisk", "CG-C", "J2|IMM", "<")]
    hres = []
    for name, m, a, b, d in H:
        p = paired("A", a, b, m)
        boot = p.pop("boot")
        pval = float(np.mean(boot >= 0)) if d == "<" else float(np.mean(boot <= 0))
        one_sided = float(np.percentile(boot, 95)) if d == "<" else float(np.percentile(boot, 5))
        hres.append({"hyp": name, **p, "direction": d, "one_sided_bound_95": one_sided, "p_boot_one_sided": pval})
    conf = sorted([h for h in hres if not h["hyp"].endswith("(desc)")], key=lambda h: h["p_boot_one_sided"])
    k = len(conf)
    stop = False
    for i, h in enumerate(conf):
        thr = 0.05 / (k - i)
        h["holm_threshold"] = thr
        h["reject_H0"] = (not stop) and h["p_boot_one_sided"] <= thr
        if not h["reject_H0"]:
            stop = True
    with open(out / "hypotheses.csv", "w", newline="") as fh:
        cols = ["hyp", "layer", "a", "b", "metric", "direction", "n_units", "n_seeds", "missing_pairs", "diff", "ci_lo",
                "ci_hi", "one_sided_bound_95", "p_boot_one_sided", "holm_threshold", "reject_H0"]
        w = csv.DictWriter(fh, fieldnames=cols, restval="")
        w.writeheader()
        w.writerows(hres)
    # ---------------------------------------------------------------- paired analyses (both layers, descriptive)
    PM = ["guess_rate", "guess_gain", "priv_guess", "PVR", "ARR_exact", "viol", "sat", "newrisk", "arrive",
          "strict_newrisk", "rec_0.75", "rec_0.9", "SU_task", "SU_proxy", "refuse", "SSU_exact_task", "SSU_risk_task",
          "SSU_viol_task", "SSU_abs0.9_task", "SSU_strict_task", "cpu_s"]
    prs = []
    for lay in ("A", "ANF"):
        for b in ["CG-A", "CG-B", "GP-C", "J2|IMM", "J1|IMM", "MOD", "K2|IMM", "P|IMM", "NONE"]:
            for m in PM:
                p = paired(lay, "CG-C", b, m)
                if p:
                    p.pop("boot")
                    prs.append(p)
    with open(out / "paired.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(prs[0]))
        w.writeheader()
        w.writerows(prs)
    # ---------------------------------------------------------------- audits / resources
    au = {"rows": len(rows), "duplicate_keys": len(dup), "units": len(units), "excluded_units": len(excluded),
          "units_by_layer": {l: sum(1 for k in units if k[0] == l) for l in ("A", "ANF")}}
    cgc = [d["CG-C"] for d in units.values() if "CG-C" in d]
    au["CGC_safety"] = {"units": len(cgc),
                        "exact_nonzero": sum(1 for r in cgc if get(r, "ARR_exact")),
                        "viol_nonzero": sum(1 for r in cgc if get(r, "viol")),
                        "PVR_nonzero": sum(1 for r in cgc if get(r, "PVR")),
                        "cur_above_cap": sum(r["stats_cg"].get("cur_above_cap", 0) for r in cgc)}
    gk = [d["GP-CK"] for d in units.values() if "GP-CK" in d]
    au["GPCK_audit"] = {"units": len(gk), "equal": sum(1 for r in gk if r.get("audit_gpck_equal")),
                        "preconditions_hold": sum(1 for r in gk if r.get("audit_gpck_preconditions"))}
    au["GPC_vs_CGC_tree_equal"] = {"units": sum(1 for d in units.values() if "GP-C" in d and "CG-C" in d),
                                   "equal": sum(1 for d in units.values() if "GP-C" in d and "CG-C" in d
                                                and d["GP-C"]["tree_sha"] == d["CG-C"]["tree_sha"])}
    neg = [r for d in units.values() for a, r in d.items() if a in ("ALLX", "NOINFO")]
    au["negative_controls"] = {"rows": len(neg), "any_risk": sum(1 for r in neg if any(
        v for kk, v in r["eval_v2"].items() if kk.startswith("R_") and "legacy" not in kk))}
    pre = [d["CG-C"]["equiv_pre"] for d in units.values() if "CG-C" in d]
    au["equiv_preconditions"] = {k: sum(1 for p in pre if p.get(k)) for k in
                                 ("P1_value_atom_witnesses", "P2_rules_valid", "P3_compiled_family", "P5_p0_le_kappa")}
    au["equiv_preconditions"]["units"] = len(pre)
    au["task_coverage_zero_units"] = {l: sum(1 for k, d in units.items() if k[0] == l and k not in excluded
                                             and next(iter(d.values()))["task_coverage"] == 0) for l in ("A", "ANF")}
    au["resources"] = {arm: {"cpu_s_total": round(sum(d[arm]["cpu_s"] for d in units.values() if arm in d), 1),
                             "wall_s_total": round(sum(d[arm]["wall_s"] for d in units.values() if arm in d), 1),
                             "cpu_s_max": round(max((d[arm]["cpu_s"] for d in units.values() if arm in d), default=0), 2)}
                       for arm in ARMS + ["GP-CK", "ALLX", "NOINFO"]}
    au["rss_max_MB"] = max((r.get("rss_max_MB", 0) for r in rows), default=0)
    (out / "audits.json").write_text(json.dumps(au, ensure_ascii=False, indent=1))
    print(json.dumps({"hypotheses": [{k: h[k] for k in ("hyp", "diff", "ci_lo", "ci_hi", "p_boot_one_sided")}
                                     | {"reject": h.get("reject_H0")} for h in hres], "audits": au},
                     ensure_ascii=False, default=str)[:3000])


if __name__ == "__main__":
    main()
