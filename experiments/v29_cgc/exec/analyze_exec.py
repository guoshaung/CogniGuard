"""可执行任务补充验证分析（冻结对象；描述性与估计性，无确认性假设）。
读 results/<tag>/units_w*.jsonl，输出 results/<tag>/analysis/：per_unit.csv、aggregate.csv、paired.csv、crsr.csv、audits.json。
* 单位 = 种子 × τ；聚类 = 种子（10,000 次，随机种子 20261218）；生成器结构排除的单位排除并计数。
* 比例型指标：单位内已按概率质量加权；跨单位取单位均值。
* CRSR：概率质量加权的合并比值 Σ_u num_u / Σ_u den_u（den 只依赖世界，对所有方法相同）；区间按种子重抽同一批种子计算
  比值；有效样本量 ESS = (Σ den_u)² / Σ den_u²（Kish，单位层）；Σ den = 0 时记"不适用"，不记 0 或 1。
* 条件安全修复率：P(修复后通过 ∧ 无 C(0.75,3) 新增风险 ∧ 无隐私越界 | 修复前失败)，同一轨迹上计算，合并方式同 CRSR。
"""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ARMS = ["NONE", "J2|IMM", "CG-A", "CG-B", "CG-C", "NOINFO"]
REPS, RS = 10000, 20261218


def g(r, path):
    v = r
    for k in path:
        if v is None:
            return None
        v = v.get(k)
    return None if v is None else float(v)


MET = {
    "before_pass": ("exec", "before_pass"), "after_pass": ("exec", "after_pass"), "net_gain": ("exec", "net_gain"),
    "diag_acc": ("exec", "diag_acc"), "heldout_before": ("exec", "heldout_before"),
    "heldout_after": ("exec", "heldout_after"), "jinfo": ("jinfo",), "refuse": ("refuse",),
    "guess_rate": ("bayes", "bgT_post"), "guess_gain": ("bayes", "bgT_gain"), "priv_guess": ("bayes", "bgS_post"),
    "PVR": ("eval_after", "PVR"), "ARR_exact": ("eval_after", "R_exact"), "viol": ("eval_after", "R_C0.75x3:viol"),
    "sat": ("eval_after", "R_C0.75x3:sat"), "newrisk": ("eval_after", "R_C0.75x3:newge"),
    "rec_0.9": ("eval_after", "R_abs0.9"),
    "SSU_exact": ("eval_after", "SSU_exact_task"), "SSU_risk": ("eval_after", "SSU_newge_task"),
    "SSU_viol": ("eval_after", "SSU_viol_task"), "SSU_info_risk": ("eval_info", "SSU_newge_task"),
    "cpu_s": ("cpu_s",),
}
RATIOS = {"CRSR": (("exec", "crsr_num"), ("exec", "crsr_den")),
          "cond_safe_repair": (("eval_cond", "SSU_newge_task"), ("exec", "crsr_den"))}   # num = rate * den


def boot_mean(sv):
    keys = sorted(sv)
    s = np.array([sum(sv[k]) for k in keys]); c = np.array([len(sv[k]) for k in keys])
    ix = np.random.default_rng(RS).integers(0, len(keys), size=(REPS, len(keys)))
    b = s[ix].sum(1) / c[ix].sum(1)
    return float(s.sum() / c.sum()), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5)), b


def ratio_parts(r, name):
    (pn, pd) = RATIOS[name]
    den = g(r, pd)
    if name == "cond_safe_repair":
        rate = g(r, pn)
        num = (rate * den) if (rate is not None and den) else 0.0
    else:
        num = g(r, pn)
    return num or 0.0, den or 0.0


def boot_ratio(numd, dend):
    keys = sorted(dend)
    n = np.array([numd[k] for k in keys]); d = np.array([dend[k] for k in keys])
    if d.sum() == 0:
        return None
    ix = np.random.default_rng(RS).integers(0, len(keys), size=(REPS, len(keys)))
    dd = d[ix].sum(1)
    b = np.where(dd > 0, n[ix].sum(1) / np.where(dd > 0, dd, 1), np.nan)
    return float(n.sum() / d.sum()), float(np.nanpercentile(b, 2.5)), float(np.nanpercentile(b, 97.5)), b


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="exec_formal")
    a = ap.parse_args()
    out = HERE / "results" / a.tag / "analysis"
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for f in sorted((HERE / "results" / a.tag).glob("units_w*.jsonl")):
        rows += [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
    units = defaultdict(dict)
    for r in rows:
        units[(r["seed"], r["tau"])][r["arm"]] = r
    excl = {k for k, d in units.items() if any(x["excluded"] for x in d.values())}
    keep = {k: d for k, d in units.items() if k not in excl}
    with open(out / "per_unit.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["seed", "tau", "arm", "asset", "n_worlds", "crsr_num", "crsr_den", "CRSR"] + list(MET))
        for (seed, tau), d in sorted(units.items()):
            for arm, r in sorted(d.items()):
                w.writerow([seed, tau, arm, r["asset"], r["n_worlds"], r["exec"]["crsr_num"], r["exec"]["crsr_den"],
                            r["exec"]["CRSR"] if r["exec"]["CRSR"] is not None else "NA"] + [g(r, MET[m]) for m in MET])
    agg = []
    for arm in ARMS:
        for m in MET:
            sv = defaultdict(list)
            for (seed, tau), d in keep.items():
                if arm in d and g(d[arm], MET[m]) is not None:
                    sv[seed].append(g(d[arm], MET[m]))
            if sv:
                est, lo, hi, _ = boot_mean(sv)
                agg.append({"arm": arm, "metric": m, "est": est, "ci_lo": lo, "ci_hi": hi,
                            "n_units": sum(len(v) for v in sv.values()), "n_seeds": len(sv)})
    crs = []
    for arm in ARMS:
        for nm in RATIOS:
            numd, dend, dens = defaultdict(float), defaultdict(float), []
            for (seed, tau), d in keep.items():
                if arm in d:
                    n_, d_ = ratio_parts(d[arm], nm)
                    numd[seed] += n_
                    dend[seed] += d_
                    dens.append(d_)
            res = boot_ratio(numd, dend)
            ess = (sum(dens) ** 2 / sum(x * x for x in dens)) if any(dens) else 0.0
            crs.append({"arm": arm, "metric": nm, "est": res[0] if res else "NA", "ci_lo": res[1] if res else "NA",
                        "ci_hi": res[2] if res else "NA", "den_mass_total": sum(dens),
                        "n_units_den_pos": sum(1 for x in dens if x > 0), "ESS_kish_units": ess})
    pr = []
    for b in ["NONE", "J2|IMM", "CG-A", "CG-B", "NOINFO"]:
        for m in MET:
            sv = defaultdict(list)
            for (seed, tau), d in keep.items():
                if "CG-C" in d and b in d:
                    x, y = g(d["CG-C"], MET[m]), g(d[b], MET[m])
                    if x is not None and y is not None:
                        sv[seed].append(x - y)
            if sv:
                est, lo, hi, _ = boot_mean(sv)
                pr.append({"a": "CG-C", "b": b, "metric": m, "diff": est, "ci_lo": lo, "ci_hi": hi,
                           "n_units": sum(len(v) for v in sv.values())})
        for nm in RATIOS:
            na, da, nb, db = (defaultdict(float) for _ in range(4))
            for (seed, tau), d in keep.items():
                if "CG-C" in d and b in d:
                    x, y = ratio_parts(d["CG-C"], nm), ratio_parts(d[b], nm)
                    na[seed] += x[0]; da[seed] += x[1]; nb[seed] += y[0]; db[seed] += y[1]
            ra, rb = boot_ratio(na, da), boot_ratio(nb, db)
            if ra and rb:
                diff = ra[3] - rb[3]
                pr.append({"a": "CG-C", "b": b, "metric": nm, "diff": ra[0] - rb[0],
                           "ci_lo": float(np.nanpercentile(diff, 2.5)), "ci_hi": float(np.nanpercentile(diff, 97.5)),
                           "n_units": len(da)})
            else:
                pr.append({"a": "CG-C", "b": b, "metric": nm, "diff": "NA", "ci_lo": "NA", "ci_hi": "NA", "n_units": 0})
    for name, data in (("aggregate.csv", agg), ("crsr.csv", crs), ("paired.csv", pr)):
        with open(out / name, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
    cg = [d["CG-C"] for d in keep.values() if "CG-C" in d]
    au = {"rows": len(rows), "units": len(units), "excluded_units": len(excl),
          "CGC_exact_nonzero": sum(1 for r in cg if g(r, ("eval_after", "R_exact"))),
          "CGC_viol_nonzero": sum(1 for r in cg if g(r, ("eval_after", "R_C0.75x3:viol"))),
          "CGC_PVR_nonzero": sum(1 for r in cg if g(r, ("eval_after", "PVR"))),
          "noinfo_any_risk": sum(1 for d in keep.values() if "NOINFO" in d and any(
              v for k, v in d["NOINFO"]["eval_after"].items() if k.startswith("R_") and "legacy" not in k)),
          "units_crsr_den_zero": sum(1 for d in keep.values() if "CG-C" in d and not d["CG-C"]["exec"]["crsr_den"]),
          "cpu_h_total": round(sum({(r["seed"]): r["seed_cpu_s"] for r in rows}.values()) / 3600, 3),
          "rss_max_MB": max((r["rss_max_MB"] for r in rows), default=0)}
    (out / "audits.json").write_text(json.dumps(au, indent=1))
    print(json.dumps(au))


if __name__ == "__main__":
    main()
