"""V49 (new version) analysis, PREREG_V49B sections 6-8.  Local rows -> aggregates only.

  dev    : robust selection -> ROBUST_FROZEN_V49B.json; timing -> results/dev_timing_v49b.json
  formal : results/joint_table.csv, synthesis_paired.csv, ocelot_budget_curve.csv, prior_shift.csv,
           primary.json (4 Holm comparisons, margin layer, tau_P = 3/4), strata.json
"""
from __future__ import annotations

import csv
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RUN = Path(os.environ["V49_RUN_DIR"]).expanduser()
OUT = HERE / "results"
B = 10_000
QS = (1, 2, 3, 4)
TAGS = ("1/2", "3/4", "rel")
STRATA = ("margin", "middle", "none")
ARMS = ["NONE", "K2|IMM", "P|IMM", "MOD", "J1|IMM", "J2|IMM", "CG-A", "CG-B", "CG-C", "GP-C", "ALLX",
        "SEP-Cert", "SEP-Select", "B4mix-same", "OCB-match", "OCB-b0.25", "OCB-b0.5", "OCB-b1", "OCB-b2", "OCB-b4",
        "V41-CG-C"]
TASK = {"SU_task", "SSU_viol_task", "SSU_exact_task", "SSU_abs0.9_task", "SSU_newge_task"}
METRICS = ("R_exact", "R_C0.75x3:viol", "PVR", "PVR_gt_0", "PVR_gt_0.01", "PVR_gt_0.1", "PVR_gt_0.25",
           "all3_zero", "bgT_post", "bgT_prior", "bgS_post", "bgS_prior", "SU_task", "SSU_viol_task",
           "SSU_exact_task", "SSU_abs0.9_task", "SSU_newge_task", "refuse", "SU_proxy")
CI_METRICS = {"bgT_post", "bgS_post", "SSU_viol_task", "PVR", "R_C0.75x3:viol", "SU_task"}
SEP = ("SEP-Cert", "SEP-Select", "B4mix-same")


def load(layer):
    seen, out = set(), []
    for f in sorted((RUN / layer).glob("rows_w*.jsonl")):
        for line in open(f):
            if line.strip():
                r = json.loads(line)
                k = (r["q"], r["seed"], r["tau"])
                if k not in seen:
                    seen.add(k)
                    out.append(r)
    return out


def val(r, arm, view, m):
    d = r["arms"].get(arm, {}).get(view)
    if d is None:
        return None
    if m == "all3_zero":
        return float(d["R_exact"] == 0 and d["R_C0.75x3:viol"] == 0 and d["PVR"] == 0)
    if m in TASK and not d.get("coverage"):
        return None
    return d.get(m)


def boot(cl, b, seed):
    """stratified (by question) cluster bootstrap of the pooled mean; clusters = instances."""
    rng = np.random.default_rng(seed)
    num, den = np.zeros(b), np.zeros(b)
    for q, cs in cl.items():
        if not cs:
            continue
        s = np.array([sum(c) for c in cs])
        n = np.array([len(c) for c in cs])
        idx = rng.integers(0, len(cs), size=(b, len(cs)))
        num += s[idx].sum(axis=1)
        den += n[idx].sum(axis=1)
    return num / np.maximum(den, 1)


def clusters(rows, f):
    byq = defaultdict(lambda: defaultdict(list))
    for r in rows:
        v = f(r)
        if v is not None:
            byq[r["q"]][r["seed"]].append(v)
    return {q: list(d.values()) for q, d in byq.items()}


def sep_delta(r, c):
    rws = r["per_decision"]["rows"]
    z = sum(x["mass"] for x in rws)
    return sum(x["mass"] * (x["B5"] - x[c]) for x in rws) / z if z else None


def dev(rows):
    OUT.mkdir(exist_ok=True)
    ok = [r for r in rows if not r.get("error")]
    agg = defaultdict(lambda: {"j": [], "u": []})
    for r in ok:
        for k, d in r["arms"].items():
            if k.startswith("R-CG-C") and "audit_dev" in d:
                agg[k]["j"].append(d["audit_dev"]["joint_mass_gt_0.0"])
                agg[k]["u"].append(d["audit_dev"]["U_mean"])
    tab = []
    for k, d in agg.items():
        K = int(k.split("K=")[1].split(",")[0])
        rr = k.split("r=")[1].rstrip("]")
        num, den = (rr.split("/") + ["1"])[:2]
        tab.append({"config": k, "K": K, "r": rr, "r_float": int(num) / int(den), "n": len(d["j"]),
                    "joint_mean": float(np.mean(d["j"])), "U_mean": float(np.mean(d["u"]))})
    tab.sort(key=lambda t: (t["joint_mean"], -t["U_mean"], t["K"], t["r_float"]))
    json.dump({"rule": "PREREG_V49B 5.8: min dev joint_mass_gt_0.0, then max U_mean, then smaller K, smaller r",
               "table": tab, "chosen": [tab[0]["K"], tab[0]["r"]], "n_dev_units": len(ok)},
              open(HERE / "ROBUST_FROZEN_V49B.json", "w"), indent=1)
    ch = f"R-CG-C[K={tab[0]['K']},r={tab[0]['r']}]"
    fu = [r["unit_cpu_s"] - sum(d["cpu_s"] for k, d in r["arms"].items() if k.startswith("R-CG-C"))
          + r["arms"][ch]["cpu_s"] for r in ok]
    summ = {"n_ok": len(ok), "n_error": len(rows) - len(ok), "errors": [r.get("error") for r in rows if r.get("error")][:5],
            "formal_units": 4 * 60 * 3, "formal_unit_cpu_mean_s": float(np.mean(fu)),
            "formal_estimate_cpu_h": float(np.mean(fu) * 720 / 3600),
            "formal_estimate_cpu_h_p95": float(np.percentile(fu, 95) * 720 / 3600),
            "cgc_model_violations": sum(1 for r in ok if any(r["arms"]["CG-C"]["model"][m] for m in
                                                             ("R_exact", "R_C0.75x3:viol", "PVR"))),
            "coverage_zero_units": sum(1 for r in ok if not r["arms"]["CG-C"]["model"]["coverage"]),
            "test_view_missing": sum(1 for r in ok if "test" not in r["arms"]["CG-C"]),
            "v41_equals_v29_cgc": sum(bool(r.get("v41_equals_v29_cgc")) for r in ok), "robust_table": tab}
    json.dump(summ, open(OUT / "dev_timing_v49b.json", "w"), indent=1)
    print(json.dumps(summ, indent=1))


def fmt(x):
    return "" if x is None else (f"{x:.6g}" if isinstance(x, float) else x)


def formal(rows):
    OUT.mkdir(exist_ok=True)
    ok = [r for r in rows if not r.get("error")]
    rob = next(k for k in ok[0]["arms"] if k.startswith("R-CG-C"))
    arms = ARMS + [rob]
    sels = [(f"q{q}", lambda r, q=q: r["q"] == q) for q in QS] + [("all", lambda r: True)]
    strs = [(s, lambda r, s=s: r["stratum"] == s) for s in STRATA] + [("all_strata", lambda r: True)]
    seed = 749
    with open(OUT / "joint_table.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["method", "question", "stratum", "tau_P", "view", "metric", "n_units", "mean_hidden_states",
                    "mean", "ci_lo", "ci_hi"])
        for qn, qf in sels:
            for sn, sf in strs:
                for tag in TAGS:
                    sub = [r for r in ok if qf(r) and sf(r) and r["tau"] == tag]
                    if not sub:
                        continue
                    st = float(np.mean([r["n_worlds"] for r in sub]))
                    for arm in arms:
                        for view in ("model", "test"):
                            for m in METRICS:
                                cl = clusters(sub, lambda r, arm=arm, view=view, m=m: val(r, arm, view, m))
                                vals = [v for cs in cl.values() for c in cs for v in c]
                                if not vals:
                                    continue
                                lo = hi = None
                                if m in CI_METRICS and qn == "all" or (m in ("bgT_post", "SSU_viol_task") and sn == "margin"):
                                    seed += 1
                                    e = boot(cl, B if m in ("bgT_post", "SSU_viol_task") else 2000, seed)
                                    lo, hi = float(np.percentile(e, 2.5)), float(np.percentile(e, 97.5))
                                w.writerow([arm, qn, sn, tag, view, m, len(vals), fmt(st), fmt(float(np.mean(vals))),
                                            fmt(lo), fmt(hi)])
                        cpu = [r["arms"][arm]["cpu_s"] for r in sub if arm in r["arms"]]
                        w.writerow([arm, qn, sn, tag, "-", "cpu_s", len(cpu), fmt(st), fmt(float(np.mean(cpu))), "", ""])
                    # attribute guessing: CG-C - NONE paired difference (every layer)
                    for view in ("model", "test"):
                        cl = clusters(sub, lambda r, view=view: (None if val(r, "CG-C", view, "bgS_post") is None else
                                                              val(r, "CG-C", view, "bgS_post") - val(r, "NONE", view, "bgS_post")))
                        vals = [v for cs in cl.values() for c in cs for v in c]
                        if vals:
                            seed += 1
                            e = boot(cl, 2000, seed)
                            w.writerow(["CG-C minus NONE", qn, sn, tag, view, "bgS_post_diff", len(vals), fmt(st),
                                        fmt(float(np.mean(vals))), fmt(float(np.percentile(e, 2.5))),
                                        fmt(float(np.percentile(e, 97.5)))])
                    # U_ret from means (descriptive)
                    for view in ("model", "test"):
                        su = {a: [val(r, a, view, "SU_task") for r in sub] for a in arms}
                        su = {a: [v for v in x if v is not None] for a, x in su.items()}
                        if su["NONE"] and su["ALLX"]:
                            den = np.mean(su["NONE"]) - np.mean(su["ALLX"])
                            for a in arms:
                                if su[a]:
                                    w.writerow([a, qn, sn, tag, view, "U_ret", len(su[a]), fmt(st),
                                                fmt(float((np.mean(su[a]) - np.mean(su["ALLX"])) / den)) if den >= 0.02 else "",
                                                "", ""])
    with open(OUT / "synthesis_paired.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["question", "instance", "stratum", "tau_P", "hidden_states", "comparator", "delta_mass_weighted",
                    "joint_only_positive_mass", "n_infosets"])
        for r in ok:
            rws = r["per_decision"]["rows"]
            z = sum(x["mass"] for x in rws)
            for c in SEP:
                o = sum(x["mass"] for x in rws if x["B5"] > 0 and x[c] == 0) / z if z else None
                w.writerow([r["q"], r["seed"], r["stratum"], r["tau"], r["n_worlds"], c, fmt(sep_delta(r, c)), fmt(o),
                            len(rws)])
    with open(OUT / "ocelot_budget_curve.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["method", "budget", "question", "stratum", "tau_P", "view", "metric", "n_units", "mean"])
        for arm in ["OCB-match", "OCB-b0.25", "OCB-b0.5", "OCB-b1", "OCB-b2", "OCB-b4", "CG-C"]:
            bud = "matched caps" if arm == "OCB-match" else ("CogniGuard" if arm == "CG-C" else arm[5:] + " bit")
            for qn, qf in sels:
                for sn, sf in strs:
                    for tag in TAGS:
                        sub = [r for r in ok if qf(r) and sf(r) and r["tau"] == tag]
                        for view in ("model", "test"):
                            for m in METRICS:
                                vals = [v for v in (val(r, arm, view, m) for r in sub) if v is not None]
                                if vals:
                                    w.writerow([arm, bud, qn, sn, tag, view, m, len(vals), fmt(float(np.mean(vals)))])
    with open(OUT / "prior_shift.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["question", "stratum", "tau_P", "n_units", "n_units_audited", "tv_train_test_support_mean",
                    "test_in_support_share", "test_unseen_in_train_share", "test_seen_not_drawn_share", "method",
                    "audit_view", "joint_mass_gt_0", "joint_mass_gt_0.01", "joint_mass_gt_0.05", "cap_mass_gt_0",
                    "priv_mass_gt_0", "U_mean"])
        for qn, qf in sels:
            for sn, sf in strs:
                for tag in TAGS:
                    sub = [r for r in ok if qf(r) and sf(r) and r["tau"] == tag]
                    if not sub:
                        continue
                    tvs = [r["tv_train_test_support"] for r in sub if r["tv_train_test_support"] is not None]
                    ts = [r["test_support"] for r in sub]
                    for arm in ("V41-CG-C", rob):
                        for av in ("audit_model", "audit_test"):
                            a = [r["arms"][arm][av] for r in sub if av in r["arms"][arm]]
                            if a:
                                w.writerow([qn, sn, tag, len(sub), len(a), fmt(float(np.mean(tvs))) if tvs else "",
                                            fmt(float(np.mean([x["in_support"] / x["n"] for x in ts]))),
                                            fmt(float(np.mean([x["unseen_in_train"] / x["n"] for x in ts]))),
                                            fmt(float(np.mean([x["seen_not_drawn"] / x["n"] for x in ts]))), arm, av]
                                           + [fmt(float(np.mean([x[k] for x in a]))) for k in
                                              ("joint_mass_gt_0.0", "joint_mass_gt_0.01", "joint_mass_gt_0.05",
                                               "cap_mass_gt_0.0", "priv_mass_gt_0.0", "U_mean")])
    # primary comparisons: margin layer, tau_P = 3/4
    prim = [r for r in ok if r["stratum"] == "margin" and r["tau"] == "3/4"]

    def dd(r, m, other, view):
        a, b = val(r, "CG-C", view, m), val(r, other, view, m)
        return None if a is None or b is None else a - b
    comps = [("P1 asset guessing bgT_post: CG-C - J2|IMM (test)", lambda r: dd(r, "bgT_post", "J2|IMM", "test")),
             ("P2 safe service SSU_viol_task: CG-C - J2|IMM (test)", lambda r: dd(r, "SSU_viol_task", "J2|IMM", "test")),
             ("P3 safe service SSU_viol_task: CG-C - MOD (test)", lambda r: dd(r, "SSU_viol_task", "MOD", "test")),
             ("P4 single-step utility: joint synthesis - B4mix-same (model, same states)",
              lambda r: sep_delta(r, "B4mix-same"))]
    res = []
    for k, (name, f) in enumerate(comps):
        cl = clusters(prim, f)
        vals = np.array([v for cs in cl.values() for c in cs for v in c])
        e = boot(cl, B, 9000 + k)
        p = float(min(1.0, 2 * min((e <= 0).mean(), (e >= 0).mean())))
        res.append({"comparison": name, "n_units": int(len(vals)), "n_instances": int(sum(len(cs) for cs in cl.values())),
                    "mean": float(vals.mean()), "ci_lo": float(np.percentile(e, 2.5)),
                    "ci_hi": float(np.percentile(e, 97.5)), "p_boot": p,
                    "per_question": {str(q): float(np.mean([v for c in cs for v in c])) for q, cs in cl.items()}})
    run = 0.0
    for rank, i in enumerate(sorted(range(len(res)), key=lambda i: res[i]["p_boot"])):
        run = max(run, min(1.0, (len(res) - rank) * res[i]["p_boot"]))
        res[i]["p_holm"] = run
    summ = {"n_units": len(rows), "n_ok": len(ok), "n_error": len(rows) - len(ok), "primary": res,
            "cgc_model_violation_units": sum(1 for r in ok if any(r["arms"]["CG-C"]["model"][k] for k in
                                                                  ("R_exact", "R_C0.75x3:viol", "PVR"))),
            "coverage_zero_units": sum(1 for r in ok if not r["arms"]["CG-C"]["model"]["coverage"]),
            "test_view_missing_units": sum(1 for r in ok if "test" not in r["arms"]["CG-C"]),
            "v41_equals_v29_cgc_units": sum(bool(r.get("v41_equals_v29_cgc")) for r in ok),
            "states_by_stratum": {s: float(np.mean([r["n_worlds"] for r in ok if r["stratum"] == s])) for s in STRATA},
            "v0_by_stratum": {s: float(np.mean([r["V0"] for r in ok if r["stratum"] == s])) for s in STRATA}}
    json.dump(summ, open(OUT / "primary.json", "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    layer = sys.argv[1]
    (dev if layer == "dev" else formal)(load(layer))
