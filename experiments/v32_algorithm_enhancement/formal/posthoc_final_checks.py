"""POST HOC final checks for the v32 paper package (not part of the frozen protocol; no method is re-run).

1. Re-runs the frozen formal_analyze.py into a scratch directory and checks that every output is byte-identical
   to results/formal/ (reproducibility of the reported numbers).
2. Statistics: t / bootstrap components, Holm inputs and Holm-adjusted p values, bootstrap resolution.
3. Meaning of the rescue mass: utility alphabet (U_eta: R = 1, D = beta, X = 0), beta > 0 on every formal
   instance (instances are rebuilt, nothing else), smallest positive logged value vs EPS, and the rescue quantity
   under four denominators (visit-probability mass, decision points, units, seeds).
4. Valid sample size per metric and arm; plot data that keeps every valid seed per metric.
5. Safety invariants per method and metric (count of units with a positive value and the maximum).
6. Combined bar-chart CSV.
Writes PAPER_FINAL_V32/data/*.  Usage: python posthoc_final_checks.py"""
from __future__ import annotations

import csv
import filecmp
import json
import math
import sys
import tempfile
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

sys.argv = [sys.argv[0]]
import formal_analyze as FAN                                                    # noqa: E402
import formal_run as FR                                                         # noqa: E402
import common  # noqa: E402,F401  (path setup)

import numpy as np                                                              # noqa: E402
from scipy.stats import t as tdist                                              # noqa: E402

HERE = Path(__file__).resolve().parent
PKG = HERE.parent / "PAPER_FINAL_V32" / "data"
PKG.mkdir(parents=True, exist_ok=True)
EPS = FAN.EPS
REPORT = {}

# ------------------------------------------------------------------------------------------- 1. reproducibility
scratch = Path(tempfile.mkdtemp(prefix="v32_reanalyse_"))
FAN.OUT = scratch
FAN.main()
ref = HERE.parent / "results" / "formal"
same = {}
for p in sorted(scratch.iterdir()):
    same[p.name] = filecmp.cmp(p, ref / p.name, shallow=False) if (ref / p.name).exists() else None
REPORT["reanalysis_byte_identical"] = same

rows = FAN.load()
tier = defaultdict(list)
for r in rows:
    tier[r["tier"]].append(r)
qj, uj = FAN.analyse_qj(tier[1])                         # bootstrap index matrices are cached per n: same draws
qa, ua = FAN.analyse_qa(tier[1])


# ------------------------------------------------------------------------------------------- 2. statistics
def components(v):
    v = np.asarray(v, dtype=float)
    n = len(v)
    mean, sd = float(v.mean()), float(v.std(ddof=1))
    se = sd / math.sqrt(n)
    bm = v[FAN.boot_idx(n)].mean(axis=1)
    return {"n": n, "mean": mean, "se": se, "df": n - 1, "t_quantile_0.975": float(tdist.ppf(0.975, n - 1)),
            "p_t_less": float(tdist.cdf(mean / se, n - 1)), "p_t_greater": float(tdist.sf(mean / se, n - 1)),
            "boot_count_mean_ge_0": int((bm >= 0).sum()), "boot_count_mean_le_0": int((bm <= 0).sum()),
            "n_boot": FAN.NBOOT}


stat = {}
prim = FAN.per_seed(uj, "dJ_B4mix-same")
stat["J1_dJ_B4mix-same"] = components(list(prim.values()))
for k in ("SU_task", "bgT_post", "bgS_post"):
    stat[f"A1-J_{k}"] = components(list(FAN.per_seed(ua, f"d_A1-J_{k}").values()))
res_boot = 1 / FAN.NBOOT
holm = {}
for side, key in (("asset", "A1-J_bgT_post"), ("privacy", "A1-J_bgS_post")):
    c = stat[key]
    p_boot = c["boot_count_mean_ge_0"] / FAN.NBOOT
    p_reg = max(c["p_t_less"], p_boot)                    # registered rule
    p_boot_bound = (c["boot_count_mean_ge_0"] + 1) / (FAN.NBOOT + 1)   # resolution-aware bound
    holm[side] = {"p_t": c["p_t_less"], "p_boot": p_boot, "p_registered_max": p_reg,
                  "p_boot_resolution_bound": p_boot_bound,
                  "p_conservative_with_resolution": max(c["p_t_less"], p_boot_bound)}
for tag in ("p_registered_max", "p_conservative_with_resolution"):
    order = sorted(holm, key=lambda s: holm[s][tag])
    m, run = len(order), 0.0
    for i, s in enumerate(order):
        run = max(run, min(1.0, (m - i) * holm[s][tag]))
        holm[s][f"holm_adjusted_{tag}"] = run
        holm[s][f"holm_step_{tag}"] = i + 1
        holm[s][f"holm_threshold_raw_{tag}"] = FAN.ALPHA / (m - i)
stat["holm"] = holm
stat["bootstrap_resolution"] = {"n_boot": FAN.NBOOT, "p_value_step": res_boot,
                                "note": "bootstrap p is a count / 10,000; a count of 0 means p_boot < 1e-4, not 0. "
                                        "Percentile bounds at 2.5% / 97.5% are order statistics near ranks 250 / 9,750."}
REPORT["statistics"] = stat

# ------------------------------------------------------------------------------------------- 3. rescue meaning
qj_rows = [r for r in tier[1] if r.get("status") == "ok" and r["kind"] == "QJ"]
BASES = FAN.QJ_BASE
pos_min = {k: math.inf for k in ["B5"] + BASES}
small = Counter()
step_mass_dev = 0.0
dec_total, dec_rescue, dec_strict = Counter(), Counter(), Counter()
b5_at_rescue_w, b5_at_rescue_m = 0.0, 0.0
unit_any, seed_any = Counter(), defaultdict(set)
beta_min, beta_vals = None, Counter()
for r in qj_rows:
    log = r["result"]["per_decision"]
    bystep = defaultdict(float)
    for d in log:
        bystep[d["t"]] += d["mass"]
        for k in pos_min:
            if d[k] > 0:
                pos_min[k] = min(pos_min[k], d[k])
                if d[k] <= 1e-9:
                    small[k] += 1
    step_mass_dev = max(step_mass_dev, max(abs(v - 1.0) for v in bystep.values()))
    for b in BASES:
        any_ = False
        for d in log:
            dec_total[b] += 1
            if d["B5"] > d[b] + EPS:
                dec_strict[b] += 1
            if d["B5"] > EPS and d[b] <= EPS:
                dec_rescue[b] += 1
                any_ = True
                if b == "B4mix-same":
                    b5_at_rescue_w += d["mass"] * d["B5"]
                    b5_at_rescue_m += d["mass"]
        if any_:
            unit_any[b] += 1
            seed_any[b].add(r["seed"])
    inst = FR.make_instance("main", r["seed"], r["tau"])
    beta = F(inst.I.beta)
    beta_min = beta if beta_min is None else min(beta_min, beta)
    beta_vals[str(beta)] += 1

import r2_methods as M                                                              # noqa: E402
cfg = M.cfg_main()
rescue = {"utility_alphabet": "U_eta(R)=1, U_eta(D)=beta if eta<=beta else 0, U_eta(X)=0; main cfg eta = "
                              f"{cfg.eta} (None means eta = beta, so U(D) = beta)",
          "beta_min_over_600_units": str(beta_min), "beta_values": dict(beta_vals), "beta_all_positive": beta_min > 0,
          "smallest_positive_logged_value": {k: (None if v == math.inf else v) for k, v in pos_min.items()},
          "positive_values_below_1e-9": dict(small), "max_abs_dev_of_per_step_mass_from_1": step_mass_dev,
          "per_baseline": {}}
for b in BASES:
    ps = FAN.per_seed(uj, f"rescue_{b}")
    rescue["per_baseline"][b] = {
        "visit_mass_seed_mean": float(np.mean(list(ps.values()))),
        "decision_points_share": dec_rescue[b] / dec_total[b], "decision_points": dec_rescue[b],
        "decision_points_total": dec_total[b], "strict_decision_points_share": dec_strict[b] / dec_total[b],
        "units_with_any": unit_any[b], "units_total": len(qj_rows),
        "seeds_with_any": len(seed_any[b]), "seeds_total": len({r['seed'] for r in qj_rows})}
rescue["B5_mean_utility_at_rescue_points_mass_weighted_vs_B4mix-same"] = b5_at_rescue_w / b5_at_rescue_m
REPORT["rescue"] = rescue

# ------------------------------------------------------------------------------------------- 4. sample sizes, plot data
ns = []
for arm in FAN.QA_ARMS:
    for k in ("SU_task", "bgT_post", "bgS_post", "later_service", "refuse"):
        ps = FAN.per_seed(ua, f"d_{arm}_{k}")
        ns.append(("QA", arm, k, len(ps), sum(1 for u in ua if f"d_{arm}_{k}" in u)))
for m in FAN.QJ_TREES:
    for k in ("SU_task", "later_service", "refuse", "bgT_post", "bgS_post"):
        ns.append(("QJ-multiround", m, k, len(FAN.per_seed(uj, f"mr_{m}_{k}")), sum(1 for u in uj if f"mr_{m}_{k}" in u)))
for b in BASES:
    for k in ("dJ", "strict", "rescue"):
        ns.append(("QJ-single-step", b, k, len(FAN.per_seed(uj, f"{k}_{b}")), sum(1 for u in uj if f"{k}_{b}" in u)))
with (PKG / "sample_sizes_by_metric.csv").open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["question", "method", "metric", "n_seeds_both_tau", "n_units"])
    w.writerows(ns)
missing = [{"seed": u["seed"], "tau": u["tau"], "class": u["class"]} for u in ua if u.get("CG-C:SU_task") is None]
missing_j = [{"seed": u["seed"], "tau": u["tau"]} for u in uj if u.get("tree_CG-C_SU_task") is None]
old = list(csv.DictReader((ref / "plot_QA_per_seed.csv").open()))
old_arm = Counter(x["arm"] for x in old)
REPORT["sample_sizes"] = {"QA_units_with_SU_task_None": missing, "QJ_units_with_CGC_SU_task_None": missing_j,
                          "frozen_plot_QA_rows_per_arm": dict(old_arm),
                          "frozen_plot_QA_drops_risk_rows_for_seeds": sorted({m["seed"] for m in missing}),
                          "reason": "plot_QA_per_seed.csv iterates over seeds with a complete SU_task pair, so the "
                                    "seed whose SU_task is undefined loses its (valid) risk rows too"}
with (PKG / "plot_QA_per_seed_all_valid.csv").open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["arm", "metric", "seed", "diff_seed_mean_vs_CGC", "diff_tau_1/2", "diff_tau_3/4"])
    for arm in FAN.QA_ARMS:
        for k in ("SU_task", "bgT_post", "bgS_post", "later_service", "refuse"):
            by = defaultdict(dict)
            for u in ua:
                if f"d_{arm}_{k}" in u:
                    by[u["seed"]][u["tau"]] = u[f"d_{arm}_{k}"]
            for s in sorted(by):
                if len(by[s]) == 2:
                    w.writerow([arm, k, s, (by[s]["1/2"] + by[s]["3/4"]) / 2, by[s]["1/2"], by[s]["3/4"]])
with (PKG / "plot_QJ_per_seed_all.csv").open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["baseline", "metric", "seed", "seed_mean", "tau_1/2", "tau_3/4"])
    for b in BASES:
        for k in ("dJ", "strict", "rescue"):
            by = defaultdict(dict)
            for u in uj:
                if f"{k}_{b}" in u:
                    by[u["seed"]][u["tau"]] = u[f"{k}_{b}"]
            for s in sorted(by):
                if len(by[s]) == 2:
                    w.writerow([b, k, s, (by[s]["1/2"] + by[s]["3/4"]) / 2, by[s]["1/2"], by[s]["3/4"]])

# ------------------------------------------------------------------------------------------- 5. safety invariants
SAFE = [("R_exact", "asset exact reconstruction (posterior of a true asset value = 1, 0<p0<1)"),
        ("R_C0.75x3:viol", "asset recovery cap exceeded (posterior > min{max(3/4,p0),3p0})"),
        ("R_C0.5x2:newge", "stricter evaluation cap reached with new information (descriptive, not an invariant)"),
        ("PVR", "privacy threshold exceeded (requester posterior on a personal attribute above max(tau, V1))")]
saf = []
for label, us, pref in (("QJ-tier1", uj, "tree_{m}_{k}"), ("QA-tier1", ua, "{m}:{k}")):
    methods = ["CG-C"] + (FAN.QJ_TREES if label.startswith("QJ") else FAN.QA_ARMS)
    for m in methods:
        for k, desc in SAFE:
            vals = [u.get(pref.format(m=m, k=k)) for u in us]
            vals = [v for v in vals if v is not None]
            saf.append([label, m, k, len(vals), sum(1 for v in vals if v > 0), max(vals) if vals else None, desc])
ext_rows = [r for r in tier[2] if r.get("status") == "ok" and r["kind"] == "QAx"]
for m in ("CG-C", "A1-J", "A1-K", "A1-P"):
    for k, desc in SAFE:
        vals = [r["result"][m].get(k) for r in ext_rows if m in r["result"]]
        vals = [v for v in vals if v is not None]
        saf.append(["QA-tier2-tau_mid", m, k, len(vals), sum(1 for v in vals if v > 0), max(vals) if vals else None, desc])
with (PKG / "safety_invariants.csv").open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["set", "method", "metric", "units", "units_positive", "max", "definition"])
    w.writerows(saf)
REPORT["other_invariants"] = {"J0_theorem_violations": qj["J0_theorem_violations"],
                              "J0_premise_failure_units": qj["J0_premise_failures_units"],
                              "stage2_utility_check_failures": qa["stage2"]["utility_check_failures"],
                              "stage2_categories": qa["stage2"]["categories"], "stage2_timeouts": qa["stage2"]["timeouts"],
                              "failed_tasks": len([r for r in rows if r.get("status") != "ok"]),
                              "cross_option_gt_B5_decisions": qj["cross_option"]["decisions"]}


# ------------------------------------------------------------------------------------------- 6. combined bar CSV
def bar(fig, panel, group, b, s, unit, note=""):
    return [fig, panel, group, b, s.get("mean"), s.get("lower"), s.get("upper"), "conservative two-sided 95% "
            "(each end a one-sided 97.5% bound: less favourable of t and bootstrap)", s["n"], unit, note]


bars = []
from posthoc_paper_names import NAME as names                                     # noqa: E402
for b in BASES:
    for k, unit in (("dJ", "immediate utility difference (CogniGuard minus baseline)"),
                    ("strict", "visit-probability mass where CogniGuard is strictly better"),
                    ("rescue", "visit-probability mass: CogniGuard positive utility, baseline zero")):
        for cond in ("", "@1/2", "@3/4"):
            s = qj["table"][f"{k}_{b}{cond}"]
            bars.append(bar("F1 single-step CogniGuard minus separated method", k, cond.lstrip("@") or "seed mean of tau 1/2, 3/4",
                            names[b], s, unit, "n = units for per-tau rows" if cond else ""))
for key, s in qj["multi_round_B5_minus_method"].items():
    m, k = key.split(":")
    bars.append(bar("F2 multi-round CogniGuard minus method (descriptive)", k, "seed mean of tau 1/2, 3/4", names[m], s,
                    "CogniGuard minus method on each method's own execution tree"))
for arm in FAN.QA_ARMS:
    for k in ("SU_task", "bgT_post", "bgS_post", "refuse", "later_service"):
        for cond in ("", "@1/2", "@3/4"):
            s = qa["diffs"][f"{arm}:{k}{cond}"]
            bars.append(bar("F3 variant minus CogniGuard", k, cond.lstrip("@") or "seed mean of tau 1/2, 3/4", names[arm], s,
                            "variant minus CogniGuard on own execution trees", "n = units for per-tau rows" if cond else ""))
with (PKG / "bars_combined.csv").open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["figure", "panel", "condition", "bar", "estimate", "ci_low", "ci_high", "interval", "n", "unit", "note"])
    w.writerows(bars)

(PKG / "posthoc_final_checks.json").write_text(json.dumps(REPORT, indent=1, default=str))
print(json.dumps({k: v for k, v in REPORT.items() if k != "statistics"}, indent=1, default=str)[:6000])
print(json.dumps(REPORT["statistics"], indent=1, default=str))
