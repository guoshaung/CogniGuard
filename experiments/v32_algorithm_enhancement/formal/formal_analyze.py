"""v32 formal analysis (decision rules of PREREG_V32_FORMAL.md, fixed before the run).
Reads RAW/tier*/ *.json, writes results/formal/*.csv|json.  Usage: python formal_analyze.py [--dry]"""
from __future__ import annotations

import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import t as tdist

HERE = Path(__file__).resolve().parent
DRY = "--dry" in sys.argv
RAW = HERE.parents[4] / ("raw_v32_formal_dry" if DRY else "raw_v32_formal")
OUT = HERE.parent / "results" / ("formal_dry" if DRY else "formal")
ALPHA, DU, DR = 0.025, 0.01, 0.005
NBOOT, BOOT_SEED = 10_000, 20261223
EPS = 1e-12
QJ_BASE = ["SEP-Cert", "SEP-Cert-U", "B3", "SEP-Select", "B4", "B4mix-same", "B4mix-cross"]
QJ_TREES = ["SEP-Cert", "SEP-Select", "B4mix-same", "B4mix-cross"]
QA_ARMS = ["A1-J", "A1-K", "A1-P", "TT-0.70x2.75", "TT-0.65x2.5", "TT-0.60x2.25", "GP-C", "CG-C-Lite"]
METRICS = ["SU_task", "later_service", "refuse", "bgT_post", "bgS_post", "R_C0.75x3:sat", "R_C0.75x3:newge",
           "R_C0.5x2:newge", "R_exact", "R_C0.75x3:viol", "PVR"]


def load():
    rows = []
    for d in sorted(RAW.glob("tier*")):
        for p in sorted(d.glob("*.json")):
            rows.append(json.loads(p.read_text()))
    return rows


# ------------------------------------------------------------------------------------------------ interval machinery
_rng = np.random.default_rng(BOOT_SEED)
_BOOT_CACHE = {}


def boot_idx(n):
    if n not in _BOOT_CACHE:
        _BOOT_CACHE[n] = _rng.integers(0, n, size=(NBOOT, n))
    return _BOOT_CACHE[n]


def summarise(v):
    """two one-sided 97.5% bounds; conservative = less favourable of t and percentile bootstrap.
    Returns dict with mean, sd, n, nonzero, lower, upper (conservative), and the components."""
    v = np.asarray(v, dtype=float)
    n = len(v)
    out = {"n": n, "mean": float(v.mean()) if n else None, "sd": float(v.std(ddof=1)) if n > 1 else 0.0,
           "nonzero": int((np.abs(v) > EPS).sum()), "positive": int((v > EPS).sum()), "negative": int((v < -EPS).sum())}
    if n < 2:
        return out
    if out["nonzero"] == 0:
        out.update(lower=0.0, upper=0.0, all_zero=True)
        return out
    se = out["sd"] / math.sqrt(n)
    q = tdist.ppf(1 - ALPHA, n - 1)
    tl, tu = out["mean"] - q * se, out["mean"] + q * se
    bm = v[boot_idx(n)].mean(axis=1)
    bl, bu = float(np.quantile(bm, ALPHA)), float(np.quantile(bm, 1 - ALPHA))
    p_t_less = float(tdist.cdf(out["mean"] / se, n - 1)) if se > 0 else (0.0 if out["mean"] < 0 else 1.0)
    p_b_less = float((bm >= 0).mean())
    p_t_greater = float(1 - tdist.cdf(out["mean"] / se, n - 1)) if se > 0 else (0.0 if out["mean"] > 0 else 1.0)
    p_b_greater = float((bm <= 0).mean())
    out.update(t_lower=tl, t_upper=tu, boot_lower=bl, boot_upper=bu, lower=min(tl, bl), upper=max(tu, bu),
               p_less=max(p_t_less, p_b_less), p_greater=max(p_t_greater, p_b_greater), all_zero=False)
    return out


def ci_str(s):
    if s.get("lower") is None:
        return ""
    return f"{s['mean']:+.4f} [{s['lower']:+.4f}, {s['upper']:+.4f}]"


# ------------------------------------------------------------------------------------------------ Q-J
def qj_unit(r):
    res = r["result"]
    H = res["H"]
    log = res["per_decision"]
    eq = res["equiv"]
    prem = all(eq.get(k) for k in ("P1_value_atom_witnesses", "P3_compiled_family", "P5_p0_le_kappa"))
    u = {"seed": r["seed"], "tau": r["tau"], "layer": r["layer"], "class": r.get("class"), "premises": prem,
         "n_dec": len(log), "max_options": max((d.get("n_options", 0) for d in log), default=0)}
    for b in QJ_BASE:
        if all(b in d for d in log):
            u[f"dJ_{b}"] = sum(d["mass"] * (d["B5"] - d[b]) for d in log) / H
            u[f"strict_{b}"] = sum(d["mass"] for d in log if d["B5"] > d[b] + EPS) / H
            u[f"rescue_{b}"] = sum(d["mass"] for d in log if d["B5"] > EPS and d[b] <= EPS) / H
            u[f"neg_{b}"] = sum(1 for d in log if d[b] > d["B5"] + EPS)
    u["b5_serves"] = sum(d["mass"] for d in log if d["B5"] > EPS) / H
    u["theorem_violation"] = u.get("neg_B4mix-same", 0) if prem else 0
    u["cross_gt_b5_decisions"] = u.get("neg_B4mix-cross", 0)
    u["cross_gt_b5_detail"] = [{"t": d.get("t"), "mass": d["mass"], "gain": d["B4mix-cross"] - d["B5"]}
                               for d in log if d["B4mix-cross"] > d["B5"] + EPS]
    for m in ["CG-C"] + QJ_TREES:
        if m in res:
            for k in METRICS:
                u[f"tree_{m}_{k}"] = res[m].get(k)
            u[f"cpu_{m}"] = res[m].get("cpu_s")
    return u


def per_seed(units, key):
    by = defaultdict(list)
    for u in units:
        if u.get(key) is not None:
            by[u["seed"]].append(u[key])
    return {s: sum(v) / len(v) for s, v in by.items() if len(v) == 2}      # both fixed taus present


def analyse_qj(rows):
    units = [qj_unit(r) for r in rows if r.get("status") == "ok" and r["kind"] == "QJ"]
    out = {"units": len(units), "seeds_complete": len(per_seed(units, "dJ_B4mix-same"))}
    out["J0_theorem_violations"] = sum(u["theorem_violation"] for u in units)
    out["J0_premise_failures_units"] = sum(1 for u in units if not u["premises"])
    prim = per_seed(units, "dJ_B4mix-same")
    s = summarise(list(prim.values()))
    out["J1"] = {**s, "passed": bool(s.get("lower") is not None and s["lower"] > 0 and not s.get("all_zero"))}
    out["withheld"] = out["J0_theorem_violations"] > 0
    tab = {}
    for b in QJ_BASE:
        for k in ("dJ", "strict", "rescue"):
            ps = per_seed(units, f"{k}_{b}")
            tab[f"{k}_{b}"] = summarise(list(ps.values()))
            for tau in ("1/2", "3/4"):
                v = [u[f"{k}_{b}"] for u in units if u["tau"] == tau and u.get(f"{k}_{b}") is not None]
                tab[f"{k}_{b}@{tau}"] = summarise(v)
    out["table"] = tab
    # concentration
    vals = sorted(prim.values(), reverse=True)
    tot = sum(vals)
    k5 = max(1, int(math.ceil(0.05 * len(vals))))
    out["concentration"] = {"share_top5pct": (sum(vals[:k5]) / tot) if tot > 0 else None,
                            "share_top20pct": (sum(vals[:max(1, int(math.ceil(0.2 * len(vals))))]) / tot) if tot > 0 else None,
                            "seeds_positive": sum(1 for v in vals if v > EPS), "seeds_zero": sum(1 for v in vals if v <= EPS),
                            "n": len(vals)}
    cls = defaultdict(list)
    for u in units:
        if u.get("dJ_B4mix-same") is not None:
            cls[(u["class"], u["max_options"])].append(u["dJ_B4mix-same"])
    out["by_class_options"] = {f"{c}|opts={o}": {"units": len(v), "mean": sum(v) / len(v), "positive": sum(x > EPS for x in v)}
                               for (c, o), v in sorted(cls.items(), key=lambda kv: str(kv[0]))}
    zero_units = [u for u in units if u.get("dJ_B4mix-same", 1) <= EPS]
    out["zero_gain_units"] = {"n": len(zero_units), "by_class": dict(Counter(u["class"] for u in zero_units)),
                              "by_max_options": dict(Counter(u["max_options"] for u in zero_units)),
                              "b5_serves_mean": (sum(u["b5_serves"] for u in zero_units) / len(zero_units)) if zero_units else None}
    cx = [u for u in units if u["cross_gt_b5_decisions"] > 0]
    out["cross_option"] = {"units": len(cx), "decisions": sum(u["cross_gt_b5_decisions"] for u in cx),
                           "seeds": len({u["seed"] for u in cx}), "by_tau": dict(Counter(u["tau"] for u in cx)),
                           "by_class": dict(Counter(u["class"] for u in cx)),
                           "max_gain": max((d["gain"] for u in cx for d in u["cross_gt_b5_detail"]), default=None),
                           "detail": [{"seed": u["seed"], "tau": u["tau"], "class": u["class"], **d} for u in cx
                                      for d in u["cross_gt_b5_detail"]]}
    # multi-round, own trees (two-sided descriptive: B5 - method)
    mr = {}
    for m in QJ_TREES:
        for k in ("SU_task", "later_service", "refuse", "bgT_post", "bgS_post"):
            for u in units:
                if u.get(f"tree_CG-C_{k}") is not None and u.get(f"tree_{m}_{k}") is not None:
                    u[f"mr_{m}_{k}"] = u[f"tree_CG-C_{k}"] - u[f"tree_{m}_{k}"]
            mr[f"{m}:{k}"] = summarise(list(per_seed(units, f"mr_{m}_{k}").values()))
    out["multi_round_B5_minus_method"] = mr
    out["safety_trees"] = {m: sum(1 for u in units if any((u.get(f"tree_{m}_{k}") or 0) > 0 for k in ("R_exact", "R_C0.75x3:viol", "PVR")))
                           for m in ["CG-C"] + QJ_TREES}
    return out, units


# ------------------------------------------------------------------------------------------------ Q-A
def qa_unit(r):
    res = r["result"]
    u = {"seed": r["seed"], "tau": r["tau"], "layer": r["layer"], "class": r.get("class"),
         "n_secret": r.get("n_secret_values"), "tau_value": r.get("tau_value")}
    from fractions import Fraction as F
    u["privacy_identity"] = (r.get("n_secret_values") is not None and F(r["tau_value"]) <= F(1, r["n_secret_values"]))
    for arm, d in res.items():
        for k in METRICS + ["bgT_prior", "bgS_prior"]:
            u[f"{arm}:{k}"] = d.get(k)
        u[f"{arm}:cpu"] = d.get("cpu_s")
        u[f"{arm}:tree"] = d.get("tree")
        if arm == "A1-J":
            u["a1j_decisions"] = d.get("decisions", [])
        u[f"{arm}:dec_ms"] = d.get("decision_cpu_ms", [])
    return u


def analyse_qa(rows):
    units = [qa_unit(r) for r in rows if r.get("status") == "ok" and r["kind"] == "QA"]
    out = {"units": len(units)}
    # A0
    viol = [u for u in units if any((u.get(f"A1-J:{k}") or 0) > 0 for k in ("R_exact", "R_C0.75x3:viol", "PVR"))]
    errs = [r for r in rows if r["kind"] == "QA" and r.get("status") != "ok"]
    out["A0"] = {"violating_units": len(viol), "failed_units": len(errs), "passed": len(viol) == 0}
    diffs = {}
    for arm in QA_ARMS:
        for k in ("SU_task", "bgT_post", "bgS_post", "later_service", "refuse", "R_C0.75x3:sat"):
            for u in units:
                if u.get(f"{arm}:{k}") is not None and u.get(f"CG-C:{k}") is not None:
                    u[f"d_{arm}_{k}"] = u[f"{arm}:{k}"] - u[f"CG-C:{k}"]
            diffs[f"{arm}:{k}"] = summarise(list(per_seed(units, f"d_{arm}_{k}").values()))
            for tau in ("1/2", "3/4"):
                diffs[f"{arm}:{k}@{tau}"] = summarise([u[f"d_{arm}_{k}"] for u in units if u["tau"] == tau and f"d_{arm}_{k}" in u])
    out["diffs"] = diffs
    # A1-A3 with the registered zero rules
    U, T, S = diffs["A1-J:SU_task"], diffs["A1-J:bgT_post"], diffs["A1-J:bgS_post"]
    ident_S = all(u["privacy_identity"] for u in units)

    def ni_upper(s, analytic):
        if s.get("all_zero"):
            return "analytic" if analytic else "insufficient"
        return "pass" if s["upper"] < DR else "fail"

    def improve_p(s):
        if s.get("all_zero") or s["nonzero"] < 10:
            return None
        return s["p_less"]
    a1 = (not U.get("all_zero")) and U["lower"] > -DU if U.get("lower") is not None else False
    if U.get("all_zero"):
        a1 = "insufficient"
    pT, pS = improve_p(T), improve_p(S)
    ps = sorted([(n_, p) for n_, p in (("asset", pT), ("privacy", pS)) if p is not None], key=lambda x: x[1])
    improved = []
    m = 2
    for i, (n_, p) in enumerate(ps):
        if p <= ALPHA / (m - i):
            improved.append(n_)
        else:
            break
    niT, niS = ni_upper(T, False), ni_upper(S, ident_S)
    a2 = bool(improved)
    a3 = niT in ("pass", "analytic") and niS in ("pass", "analytic")
    out["decision"] = {"A0": out["A0"]["passed"], "A1": a1, "A2_improved_sides": improved, "A2": a2,
                       "A3_asset": niT, "A3_privacy": niS, "A3": a3, "p_holm_inputs": {"asset": pT, "privacy": pS},
                       "success": bool(out["A0"]["passed"] and a1 is True and a2 and a3)}
    # second stage
    dec = [d for u in units for d in u.get("a1j_decisions", [])]
    app = [d for d in dec if d.get("cat") != "NA"]
    cats = Counter(d.get("cat") for d in dec)
    out["stage2"] = {"decisions": len(dec), "applicable": len(app), "categories": dict(cats),
                     "replaced": sum(1 for d in dec if d["replaced"]),
                     "replaced_share_of_applicable": (sum(1 for d in app if d["replaced"]) / len(app)) if app else None,
                     "utility_check_failures": sum(1 for d in dec if d.get("U_check") is False),
                     "proven_optimal_share": (cats.get("A", 0) / len(app)) if app else None,
                     "timeouts": sum(1 for d in dec if d.get("timeout")),
                     "fallback_C": cats.get("C", 0),
                     "cert_ms_quantiles": quant([d.get("cert_cpu_ms", 0) for d in app])}
    # risk transfer
    tr = {}
    for arm in ("A1-J", "A1-K", "A1-P"):
        ev = []
        for u in units:
            dT, dS = u.get(f"d_{arm}_bgT_post"), u.get(f"d_{arm}_bgS_post")
            if dT is None or dS is None:
                continue
            up = dS if (dT < -EPS and dS > EPS) else (dT if (dS < -EPS and dT > EPS) else None)
            ev.append({"tau": u["tau"], "class": u["class"], "event": up is not None, "rise": up or 0.0,
                       "side_up": ("privacy" if (dT < -EPS and dS > EPS) else ("asset" if up is not None else None))})
        e = [x for x in ev if x["event"]]
        tr[arm] = {"units": len(ev), "events": len(e), "share": len(e) / len(ev) if ev else None,
                   "mean_rise": (sum(x["rise"] for x in e) / len(e)) if e else 0.0,
                   "max_rise": max((x["rise"] for x in e), default=0.0),
                   "by_tau": {t: sum(1 for x in e if x["tau"] == t) for t in ("1/2", "3/4")},
                   "by_class": dict(Counter(x["class"] for x in e)), "side_up": dict(Counter(x["side_up"] for x in e))}
    out["risk_transfer"] = tr
    # efficiency
    eff = {}
    for arm in ["CG-C"] + QA_ARMS:
        cpu = [u.get(f"{arm}:cpu") for u in units if u.get(f"{arm}:cpu") is not None]
        ms = [x for u in units for x in (u.get(f"{arm}:dec_ms") or [])]
        eff[arm] = {"cpu_unit_mean_s": sum(cpu) / len(cpu) if cpu else None,
                    "ratio_to_cgc": (sum(cpu) / sum(u["CG-C:cpu"] for u in units if u.get(f"{arm}:cpu") is not None)) if cpu else None,
                    "decision_ms": quant(ms)}
    eff["CG-C-Lite"]["tree_identical_to_CGC"] = sum(1 for u in units if u.get("CG-C-Lite:tree") == u.get("CG-C:tree"))
    out["efficiency"] = eff
    return out, units


def quant(x):
    if not x:
        return None
    a = np.sort(np.asarray(x, dtype=float))
    return {"p50": float(np.quantile(a, .5)), "p95": float(np.quantile(a, .95)), "p99": float(np.quantile(a, .99)),
            "max": float(a[-1]), "mean": float(a.mean()), "n": len(a)}


def descriptive(rows, kind_j, kind_a, label):
    """extension / structure layers: same estimands, descriptive only."""
    uj = [qj_unit(r) for r in rows if r.get("status") == "ok" and r["kind"] == kind_j]
    ua = [qa_unit(r) for r in rows if r.get("status") == "ok" and r["kind"] == kind_a]
    out = {"layer": label, "qj_units": len(uj), "qa_units": len(ua)}
    out["dJ_B4mix-same"] = summarise([u["dJ_B4mix-same"] for u in uj if "dJ_B4mix-same" in u])
    out["rescue_B4mix-same"] = summarise([u["rescue_B4mix-same"] for u in uj if "rescue_B4mix-same" in u])
    out["theorem_violations"] = sum(u["theorem_violation"] for u in uj)
    out["cross_gt_b5_decisions"] = sum(u["cross_gt_b5_decisions"] for u in uj)
    for k in ("SU_task", "bgT_post", "bgS_post"):
        out[f"A1-J:{k}"] = summarise([u[f"A1-J:{k}"] - u[f"CG-C:{k}"] for u in ua
                                      if u.get(f"A1-J:{k}") is not None and u.get(f"CG-C:{k}") is not None])
    out["A1-J_safety_violating_units"] = sum(1 for u in ua if any((u.get(f"A1-J:{k}") or 0) > 0 for k in ("R_exact", "R_C0.75x3:viol", "PVR")))
    if label == "structure":
        byst = defaultdict(list)
        for u in uj:
            if "dJ_B4mix-same" in u:
                byst[u["layer"]].append(u["dJ_B4mix-same"])
        out["dJ_by_stratum"] = {k: {"n": len(v), "mean": sum(v) / len(v), "positive": sum(x > EPS for x in v)} for k, v in byst.items()}
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = load()
    tier = defaultdict(list)
    for r in rows:
        tier[r["tier"]].append(r)
    qj, uj = analyse_qj(tier[1])
    qa, ua = analyse_qa(tier[1])
    ext = descriptive(tier[2], "QJx", "QAx", "extension_tau_mid")
    struct = descriptive(tier[3], "QJs", "QAs", "structure")
    fails = [{k: r.get(k) for k in ("id", "status", "error", "wall_s")} for r in rows if r.get("status") != "ok"]
    gate = json.loads((RAW / "tier3_gate.json").read_text()) if (RAW / "tier3_gate.json").exists() else None
    summary = {"QJ": qj, "QA": qa, "extension": ext, "structure": struct, "failures": fails, "tier3_gate": gate,
               "tasks_loaded": len(rows), "cpu_h_total": sum((r.get("cpu_s") or 0) for r in rows) / 3600}
    (OUT / "formal_summary.json").write_text(json.dumps(summary, indent=1, default=str))
    # ---- CSVs
    with (OUT / "QJ_main_table.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["quantity", "baseline", "condition", "n_seeds_or_units", "mean", "lower_97.5", "upper_97.5", "positive", "zero"])
        for key, s in qj["table"].items():
            q, rest = key.split("_", 1)
            b, _, cond = rest.partition("@")
            w.writerow([q, b, cond or "pooled(seed mean of tau 1/2, 3/4)", s["n"], s.get("mean"), s.get("lower"), s.get("upper"),
                        s.get("positive"), s["n"] - s.get("nonzero", 0)])
        for key, s in qj["multi_round_B5_minus_method"].items():
            w.writerow([f"multiround_B5_minus:{key.split(':')[1]}", key.split(":")[0], "pooled", s["n"], s.get("mean"),
                        s.get("lower"), s.get("upper"), s.get("positive"), s["n"] - s.get("nonzero", 0)])
    with (OUT / "QA_main_table.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["arm", "metric", "condition", "n", "mean_arm", "mean_CGC", "diff_mean", "lower_97.5", "upper_97.5", "nonzero"])
        for key, s in qa["diffs"].items():
            arm, rest = key.split(":", 1)
            met, _, cond = rest.partition("@")
            us = [u for u in ua if (not cond or u["tau"] == cond)]
            ma = [u[f"{arm}:{met}"] for u in us if u.get(f"{arm}:{met}") is not None]
            mc = [u[f"CG-C:{met}"] for u in us if u.get(f"CG-C:{met}") is not None]
            w.writerow([arm, met, cond or "pooled", s["n"], (sum(ma) / len(ma)) if ma else None, (sum(mc) / len(mc)) if mc else None,
                        s.get("mean"), s.get("lower"), s.get("upper"), s.get("nonzero")])
    with (OUT / "risk_transfer.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["arm", "units", "events", "share", "mean_rise", "max_rise", "events_tau_1/2", "events_tau_3/4", "side_up", "by_class"])
        for arm, t in qa["risk_transfer"].items():
            w.writerow([arm, t["units"], t["events"], t["share"], t["mean_rise"], t["max_rise"], t["by_tau"]["1/2"],
                        t["by_tau"]["3/4"], json.dumps(t["side_up"]), json.dumps(t["by_class"])])
    with (OUT / "efficiency.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["arm", "cpu_unit_mean_s", "ratio_to_CGC", "decision_ms_p50", "p95", "p99", "max"])
        for arm, e in qa["efficiency"].items():
            dm = e["decision_ms"] or {}
            w.writerow([arm, e["cpu_unit_mean_s"], e["ratio_to_cgc"], dm.get("p50"), dm.get("p95"), dm.get("p99"), dm.get("max")])
    # ---- plot data
    with (OUT / "plot_QJ_per_seed.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["seed", "dJ_vs_B4mix-same", "dJ_vs_SEP-Select", "dJ_vs_SEP-Cert", "rescue_vs_B4mix-same"])
        a, b, c, d = (per_seed(uj, k) for k in ("dJ_B4mix-same", "dJ_SEP-Select", "dJ_SEP-Cert", "rescue_B4mix-same"))
        for s in sorted(a):
            w.writerow([s, a[s], b.get(s), c.get(s), d.get(s)])
    with (OUT / "plot_QA_per_seed.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["seed", "arm", "d_SU_task", "d_bgT_post", "d_bgS_post"])
        for arm in QA_ARMS:
            a, b, c = (per_seed(ua, f"d_{arm}_{k}") for k in ("SU_task", "bgT_post", "bgS_post"))
            for s in sorted(a):
                w.writerow([s, arm, a[s], b.get(s), c.get(s)])
    with (OUT / "plot_risk_utility.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["arm", "d_SU_task", "lo", "hi", "d_bgT_post", "lo", "hi", "d_bgS_post", "lo", "hi"])
        for arm in QA_ARMS:
            r_ = [qa["diffs"][f"{arm}:{k}"] for k in ("SU_task", "bgT_post", "bgS_post")]
            w.writerow([arm] + [x for s in r_ for x in (s.get("mean"), s.get("lower"), s.get("upper"))])
    (OUT / "failures_and_deviations.json").write_text(json.dumps({"failures": fails, "tier3_gate": gate}, indent=1))
    print(json.dumps({"QJ_J1": qj["J1"], "QJ_J0": qj["J0_theorem_violations"], "QA_decision": qa["decision"],
                      "stage2": qa["stage2"], "failures": len(fails), "cpu_h": summary["cpu_h_total"]}, indent=1, default=str))


if __name__ == "__main__":
    main()
