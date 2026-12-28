"""V49 analysis (PREREG_V49 sections 6-8).  Reads local per-unit rows (V49_RUN_DIR/<layer>), writes aggregates only.

  dev    : robust selection (section 5.8) -> ROBUST_FROZEN.json, timing summary -> results/dev_timing.json
  formal : results/joint_table.csv, synthesis_paired.csv, ocelot_budget_curve.csv, prior_shift.csv, primary.json
Usage: analyze_v49.py dev|formal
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
TAUS = ("1/2", "3/4")
MAIN = ["NONE", "K2|IMM", "P|IMM", "MOD", "J1|IMM", "J2|IMM", "CG-A", "CG-B", "CG-C", "GP-C", "ALLX",
        "SEP-Cert", "SEP-Select", "B4mix-same", "OCB-match", "OCB-b0.25", "OCB-b0.5", "OCB-b1", "OCB-b2", "OCB-b4",
        "V41-CG-C"]
TASK = ("SU_task", "SSU_viol_task", "SSU_exact_task")
METRICS = ("R_exact", "R_C0.75x3:viol", "PVR", "all3_zero", "bgT_post", "bgS_post", "SU_task", "SSU_viol_task",
           "SSU_exact_task", "refuse", "SU_proxy")
SEP = ("SEP-Cert", "SEP-Select", "B4mix-same")


def load(layer):
    rows = []
    for f in sorted((RUN / layer).glob("rows_w*.jsonl")):
        for line in open(f):
            if line.strip():
                rows.append(json.loads(line))
    seen, out = set(), []
    for r in rows:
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


def boot_mean(vals_by_q, rng, b=B):
    """stratified cluster bootstrap: within each question resample instances (clusters of rows)."""
    qs = [q for q in vals_by_q if vals_by_q[q]]
    if not qs:
        return None, None
    means = np.zeros(b)
    tot = sum(sum(len(c) for c in vals_by_q[q]) for q in qs)
    for q in qs:
        clusters = vals_by_q[q]
        n = len(clusters)
        sums = np.array([sum(c) for c in clusters])
        idx = rng.integers(0, n, size=(b, n))
        means += sums[idx].sum(axis=1)
    lens = {q: np.array([len(c) for c in vals_by_q[q]]) for q in qs}
    cnt = np.zeros(b)
    for q in qs:
        n = len(lens[q])
        idx = np.random.default_rng(rng.integers(1 << 31)).integers(0, n, size=(b, n))
        cnt += lens[q][idx].sum(axis=1)
    est = means / np.maximum(cnt, 1)
    return float(np.percentile(est, 2.5)), float(np.percentile(est, 97.5))


def clusters(rows, f, qs=QS, taus=TAUS):
    """{q: [[values of instance (q, seed) over taus]]}; f(row) -> value or None."""
    byq = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r["q"] in qs and r["tau"] in taus:
            v = f(r)
            if v is not None:
                byq[r["q"]][r["seed"]].append(v)
    return {q: list(byq[q].values()) for q in byq}


def robust_select(rows):
    agg = defaultdict(lambda: {"j": [], "u": []})
    for r in rows:
        for k, d in r["arms"].items():
            if k.startswith("R-CG-C") and "audit_dev" in d:
                agg[k]["j"].append(d["audit_dev"]["joint_mass_gt_0.0"])
                agg[k]["u"].append(d["audit_dev"]["U_mean"])
    table = []
    for k, d in agg.items():
        K = int(k.split("K=")[1].split(",")[0])
        r_ = k.split("r=")[1].rstrip("]")
        num, den = (r_.split("/") + ["1"])[:2]
        table.append({"config": k, "K": K, "r": r_, "r_float": int(num) / int(den), "n": len(d["j"]),
                      "joint_mean": float(np.mean(d["j"])), "U_mean": float(np.mean(d["u"]))})
    table.sort(key=lambda t: (t["joint_mean"], -t["U_mean"], t["K"], t["r_float"]))
    return table


def dev(rows):
    OUT.mkdir(exist_ok=True)
    err = [r for r in rows if r.get("error")]
    ok = [r for r in rows if not r.get("error")]
    tab = robust_select(ok)
    ch = tab[0]
    json.dump({"rule": "PREREG_V49 5.8: min dev joint_mass_gt_0.0, then max U_mean, then smaller K, smaller r",
               "table": tab, "chosen": [ch["K"], ch["r"]], "n_dev_units": len(ok)},
              open(HERE / "ROBUST_FROZEN.json", "w"), indent=1)
    cpu = defaultdict(list)
    for r in ok:
        cpu["unit"].append(r["unit_cpu_s"])
        for k, d in r["arms"].items():
            cpu[k].append(d.get("cpu_s", 0.0))
        cpu["per_decision"].append(r["per_decision"]["cpu_s"])
    rob_cpu = [sum(d["cpu_s"] for k, d in r["arms"].items() if k.startswith("R-CG-C")) for r in ok]
    chosen_key = f"R-CG-C[K={ch['K']},r={ch['r']}]"
    formal_unit = [r["unit_cpu_s"] - sum(d["cpu_s"] for k, d in r["arms"].items() if k.startswith("R-CG-C"))
                   + r["arms"][chosen_key]["cpu_s"] for r in ok]
    summ = {"n_ok": len(ok), "n_error": len(err), "errors": [r["error"] for r in err][:10],
            "unit_cpu_mean_s": float(np.mean(cpu["unit"])), "unit_cpu_max_s": float(np.max(cpu["unit"])),
            "formal_unit_cpu_mean_s": float(np.mean(formal_unit)),
            "formal_estimate_cpu_h": float(np.mean(formal_unit) * 480 / 3600),
            "formal_estimate_cpu_h_p95": float(np.percentile(formal_unit, 95) * 480 / 3600),
            "arm_cpu_mean_s": {k: float(np.mean(v)) for k, v in cpu.items() if k != "unit"},
            "robust_grid_cpu_mean_s": float(np.mean(rob_cpu)),
            "v41_equals_v29_cgc": sum(bool(r.get("v41_equals_v29_cgc")) for r in ok),
            "cgc_model_violations": sum(1 for r in ok if any(r["arms"]["CG-C"]["model"][m] for m in
                                                             ("R_exact", "R_C0.75x3:viol", "PVR"))),
            "coverage_zero_units": sum(1 for r in ok if not r["arms"]["CG-C"]["model"]["coverage"]),
            "test_view_missing": sum(1 for r in ok if "test" not in r["arms"]["CG-C"])}
    json.dump(summ, open(OUT / "dev_timing.json", "w"), indent=1)
    print(json.dumps(summ, indent=1))
    print(json.dumps(tab, indent=1))


def fmt(x):
    return "" if x is None else (f"{x:.6g}" if isinstance(x, float) else x)


def formal(rows):
    OUT.mkdir(exist_ok=True)
    rng = np.random.default_rng(749)
    ok = [r for r in rows if not r.get("error")]
    rob = next(k for k in ok[0]["arms"] if k.startswith("R-CG-C"))
    arms = MAIN + [rob]
    # ---------------- joint_table.csv
    with open(OUT / "joint_table.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["method", "question", "tau_P", "view", "metric", "n_units", "mean", "ci_lo", "ci_hi"])
        for arm in arms:
            for qsel in [(q,) for q in QS] + [QS]:
                for tsel in [(t,) for t in TAUS]:
                    for view in ("model", "test"):
                        for m in METRICS:
                            cl = clusters(ok, lambda r, arm=arm, view=view, m=m: val(r, arm, view, m), qsel, tsel)
                            vals = [v for q in cl for c in cl[q] for v in c]
                            if not vals:
                                continue
                            lo, hi = boot_mean(cl, rng, 2000 if m not in ("SSU_viol_task",) else B)
                            w.writerow([arm, "all" if len(qsel) > 1 else qsel[0], tsel[0], view, m, len(vals),
                                        fmt(float(np.mean(vals))), fmt(lo), fmt(hi)])
                        cpu = [r["arms"][arm]["cpu_s"] for r in ok if r["q"] in qsel and r["tau"] in tsel
                               and arm in r["arms"]]
                        w.writerow([arm, "all" if len(qsel) > 1 else qsel[0], tsel[0], "-", "cpu_s", len(cpu),
                                    fmt(float(np.mean(cpu))), "", ""])
    # U_ret from means (model / test, per question and tau)
    # ---------------- synthesis_paired.csv
    with open(OUT / "synthesis_paired.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["question", "seed", "tau_P", "comparator", "delta_mass_weighted", "joint_only_positive_mass",
                    "n_infosets"])
        for r in ok:
            rws = r["per_decision"]["rows"]
            z = sum(x["mass"] for x in rws)
            for c in SEP:
                d = sum(x["mass"] * (x["B5"] - x[c]) for x in rws) / z if z else None
                o = sum(x["mass"] for x in rws if x["B5"] > 0 and x[c] == 0) / z if z else None
                w.writerow([r["q"], r["seed"], r["tau"], c, fmt(d), fmt(o), len(rws)])
    # ---------------- ocelot_budget_curve.csv
    with open(OUT / "ocelot_budget_curve.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["method", "budget", "question", "tau_P", "view", "metric", "n_units", "mean"])
        for arm in ["OCB-match", "OCB-b0.25", "OCB-b0.5", "OCB-b1", "OCB-b2", "OCB-b4", "CG-C"]:
            bud = "matched caps" if arm == "OCB-match" else ("CogniGuard" if arm == "CG-C" else arm[5:] + " bit")
            for qsel in [(q,) for q in QS] + [QS]:
                for t in TAUS:
                    for view in ("model", "test"):
                        for m in METRICS:
                            vals = [val(r, arm, view, m) for r in ok if r["q"] in qsel and r["tau"] == t]
                            vals = [v for v in vals if v is not None]
                            if vals:
                                w.writerow([arm, bud, "all" if len(qsel) > 1 else qsel[0], t, view, m, len(vals),
                                            fmt(float(np.mean(vals)))])
    # ---------------- prior_shift.csv
    with open(OUT / "prior_shift.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["question", "tau_P", "n_units", "n_units_test_view", "tv_train_test_support_mean",
                    "test_in_support_share_mean", "test_unseen_in_train_share_mean", "test_seen_not_drawn_share_mean",
                    "method", "audit_view", "joint_mass_gt_0_mean", "cap_mass_gt_0_mean", "priv_mass_gt_0_mean",
                    "U_mean_mean"])
        for qsel in [(q,) for q in QS] + [QS]:
            for t in TAUS:
                sub = [r for r in ok if r["q"] in qsel and r["tau"] == t]
                tvs = [r["tv_train_test_support"] for r in sub if r["tv_train_test_support"] is not None]
                ts = [r["test_support"] for r in sub]
                for arm in ("V41-CG-C", rob):
                    for av in ("audit_model", "audit_test"):
                        a = [r["arms"][arm][av] for r in sub if av in r["arms"][arm]]
                        if not a:
                            continue
                        w.writerow(["all" if len(qsel) > 1 else qsel[0], t, len(sub), len(a),
                                    fmt(float(np.mean(tvs))) if tvs else "",
                                    fmt(float(np.mean([x["in_support"] / x["n"] for x in ts]))),
                                    fmt(float(np.mean([x["unseen_in_train"] / x["n"] for x in ts]))),
                                    fmt(float(np.mean([x["seen_not_drawn"] / x["n"] for x in ts]))),
                                    arm, av, fmt(float(np.mean([x["joint_mass_gt_0.0"] for x in a]))),
                                    fmt(float(np.mean([x["cap_mass_gt_0.0"] for x in a]))),
                                    fmt(float(np.mean([x["priv_mass_gt_0.0"] for x in a]))),
                                    fmt(float(np.mean([x["U_mean"] for x in a])))])
    # ---------------- primary comparisons (Holm)
    def diff_cl(f):
        return clusters(ok, f)

    def sep_delta(r, c):
        rws = r["per_decision"]["rows"]
        z = sum(x["mass"] for x in rws)
        return sum(x["mass"] * (x["B5"] - x[c]) for x in rws) / z if z else None

    def ssu_diff(r, other):
        a, b = val(r, "CG-C", "test", "SSU_viol_task"), val(r, other, "test", "SSU_viol_task")
        return None if a is None or b is None else a - b

    comps = [("P1 SSU_viol_task CG-C - J2|IMM (test)", lambda r: ssu_diff(r, "J2|IMM")),
             ("P2 SSU_viol_task CG-C - MOD (test)", lambda r: ssu_diff(r, "MOD")),
             ("P3 single-step utility joint synthesis - B4mix-same (model, same states)",
              lambda r: sep_delta(r, "B4mix-same"))]
    res = []
    for name, f in comps:
        cl = diff_cl(f)
        vals = np.array([v for q in cl for c in cl[q] for v in c])
        qs = [q for q in cl if cl[q]]
        est = np.zeros(B)
        brng = np.random.default_rng(abs(hash(name)) % (1 << 31))
        tot = np.zeros(B)
        for q in qs:
            sums = np.array([sum(c) for c in cl[q]])
            lens = np.array([len(c) for c in cl[q]])
            idx = brng.integers(0, len(sums), size=(B, len(sums)))
            est += sums[idx].sum(axis=1)
            tot += lens[idx].sum(axis=1)
        est = est / tot
        p = float(min(1.0, 2 * min((est <= 0).mean(), (est >= 0).mean())))
        res.append({"comparison": name, "n_units": int(len(vals)), "n_instances": int(sum(len(cl[q]) for q in qs)),
                    "mean": float(vals.mean()), "ci_lo": float(np.percentile(est, 2.5)),
                    "ci_hi": float(np.percentile(est, 97.5)), "p_boot": p,
                    "per_question": {q: float(np.mean([v for c in cl[q] for v in c])) for q in qs}})
    order = sorted(range(len(res)), key=lambda i: res[i]["p_boot"])
    m = len(res)
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (m - rank) * res[i]["p_boot"]))
        res[i]["p_holm"] = run
    summ = {"n_units": len(rows), "n_ok": len(ok), "n_error": len(rows) - len(ok), "primary": res,
            "cgc_model_violation_units": sum(1 for r in ok if any(r["arms"]["CG-C"]["model"][k] for k in
                                                                  ("R_exact", "R_C0.75x3:viol", "PVR"))),
            "coverage_zero_units": sum(1 for r in ok if not r["arms"]["CG-C"]["model"]["coverage"]),
            "test_view_missing_units": sum(1 for r in ok if "test" not in r["arms"]["CG-C"]),
            "v41_equals_v29_cgc_units": sum(bool(r.get("v41_equals_v29_cgc")) for r in ok),
            "excluded_flag_units": sum(1 for r in ok if r.get("excluded"))}
    json.dump(summ, open(OUT / "primary.json", "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    layer = sys.argv[1]
    rows = load(layer)
    (dev if layer == "dev" else formal)(rows)
