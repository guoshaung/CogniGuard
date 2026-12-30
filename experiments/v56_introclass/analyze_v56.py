"""V56 analysis.  Reuses analyze_v49b.formal() unchanged (joint_table.csv, synthesis_paired.csv, ocelot_budget_curve.csv,
prior_shift.csv, primary.json; same columns, same four Holm comparisons) with the IntroClass problem list, and adds the
pre-specified descriptive output.  Two execution differences from V49B: every interval uses 10,000 resamples (V49B's
script used 2,000 for some descriptive ones), and p values are floored at 2/10,001 (two-sided) before Holm.
Usage: analyze_v56.py <dev|formal>      dev writes results/dev_*.{json,csv} only: correctness, timing, no comparison.
"""
import csv
import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
V49 = HERE.parent / "v49_real_programs"
sys.path.insert(0, str(V49))
import analyze_v49b as A  # noqa: E402

OUT = HERE / "results"
A.OUT = OUT
A.QS = tuple(json.loads((HERE / "stage0" / "STAGE0_SUMMARY_V56.json").read_text())["gate_problems"])
_boot = A.boot
A.boot = lambda cl, b, seed: _boot(cl, A.B, seed)
ROB = "R-CG-C[K=5,r=1/10]"
SAFE = ("R_exact", "R_C0.75x3:viol", "PVR")
PQ = 60


def gain(rows, arm, view, w=None):
    su = {a: np.array([A.val(r, a, view, "SU_task") if A.val(r, a, view, "SU_task") is not None else np.nan
                       for r in rows]) for a in (arm, "NONE", "ALLX")}
    ok = ~np.isnan(sum(su.values()))
    w = np.ones(len(rows)) if w is None else w
    s = {a: (x[ok] * w[..., ok]).sum(-1) for a, x in su.items()}
    return (s[arm] - s["ALLX"]) / (s["NONE"] - s["ALLX"])


def boot_weights(rows, seed):
    """instance-cluster bootstrap within problem, as multiplicities per row."""
    rng = np.random.default_rng(seed)
    W = np.zeros((A.B, len(rows)))
    for q in sorted({r["q"] for r in rows}):
        ids = sorted({r["seed"] for r in rows if r["q"] == q})
        pos = {s: i for i, s in enumerate(ids)}
        m = rng.multinomial(len(ids), np.full(len(ids), 1 / len(ids)), size=A.B)
        for j, r in enumerate(rows):
            if r["q"] == q:
                W[:, j] = m[:, pos[r["seed"]]]
    return W


def descriptive(ok):
    """default / robust mode: violations, safe service, service gain, and paired differences to refuse-all."""
    out, seed = [], 56000
    for qn in (*A.QS, "all"):
        for sn in (*A.STRATA, "all_strata"):
            for tag in A.TAGS:
                rows = [r for r in ok if qn in ("all", r["q"]) and sn in ("all_strata", r["stratum"]) and r["tau"] == tag]
                if not rows:
                    continue
                seed += 1
                W = boot_weights(rows, seed)
                for view in ("test", "model"):
                    def add(method, metric, v, e, n):
                        e = e[~np.isnan(e)]
                        out.append([method, qn, sn, tag, view, metric, n, A.fmt(float(v)),
                                    *(A.fmt(float(x)) for x in np.percentile(e, [2.5, 97.5]))])
                    for arm in ("CG-C", "V41-CG-C", ROB):
                        for m in ("R_C0.75x3:viol", "PVR", "SSU_viol_task", "refuse"):
                            for ref in (None, "ALLX"):
                                x = np.array([np.nan if A.val(r, arm, view, m) is None or (ref and A.val(r, ref, view, m) is None)
                                              else A.val(r, arm, view, m) - (A.val(r, ref, view, m) if ref else 0) for r in rows],
                                             dtype=float)
                                k = ~np.isnan(x)
                                if k.any():
                                    with np.errstate(invalid="ignore", divide="ignore"):
                                        e = (W[:, k] * x[k]).sum(1) / W[:, k].sum(1)
                                    add(arm + (" minus ALLX" if ref else ""), m, x[k].mean(), e, int(k.sum()))
                        with np.errstate(invalid="ignore", divide="ignore"):
                            add(arm, "service_gain", gain(rows, arm, view), gain(rows, arm, view, W), len(rows))
    with open(OUT / "modes_vs_refuse_all.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["method", "question", "stratum", "tau_P", "view", "metric", "n_units", "mean", "ci_lo", "ci_hi"])
        w.writerows(out)


def comparisons(rows, key, seed, drop=()):
    """the four primary comparisons with another cluster definition / without some problems (descriptive)."""
    prim = [r for r in rows if r["stratum"] == "margin" and r["tau"] == "3/4" and r["q"] not in drop]

    def dd(r, m, o):
        a, b = A.val(r, "CG-C", "test", m), A.val(r, o, "test", m)
        return None if a is None or b is None else a - b
    fs = [("P1", lambda r: dd(r, "bgT_post", "J2|IMM")), ("P2", lambda r: dd(r, "SSU_viol_task", "J2|IMM")),
          ("P3", lambda r: dd(r, "SSU_viol_task", "MOD")), ("P4", lambda r: A.sep_delta(r, "B4mix-same"))]
    out = []
    for k, (n, f) in enumerate(fs):
        cl = A.clusters([{**r, "seed": key(r)} for r in prim], f)
        v = [x for cs in cl.values() for c in cs for x in c]
        e = A.boot(cl, A.B, seed + k)
        out.append([n, len(v), sum(len(c) for c in cl.values()), A.fmt(float(np.mean(v))),
                    *(A.fmt(float(x)) for x in np.percentile(e, [2.5, 97.5]))])
    return out


def sensitivity(ok):
    import gen_v56 as G6
    GV = G6.bind()
    keys = {}
    for r in ok:
        if (r["q"], r["seed"]) not in keys:
            dr, _ = GV.draw(G6.STREAMS.Random(f"v49/formal/{r['q']}/{r['seed']}"), GV.RealAsset(r["q"]))
            keys[r["q"], r["seed"]] = repr((dr["pool"], sorted(dr["support"])))
    with open(OUT / "sensitivity.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["analysis", "comparison", "n_units", "n_clusters", "mean", "ci_lo", "ci_hi"])
        w.writerows(["cluster = distinct (pool, support)"] + x for x in
                    comparisons(ok, lambda r: keys[r["q"], r["seed"]], 57000))
        if "digits" in A.QS:
            w.writerows(["without digits"] + x for x in comparisons(ok, lambda r: r["seed"], 57100, ("digits",)))


def common(rows):
    ok = [r for r in rows if not r.get("error")]
    with open(OUT / f"{LAYER}_unit_time.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["question", "instance", "stratum", "tau_P", "hidden_states", "unit_cpu_s"])
        w.writerows([r["q"], r["seed"], r["stratum"], r["tau"], r["n_worlds"], round(r["unit_cpu_s"], 2)] for r in ok)
    return ok, {"n_units": len(rows), "n_ok": len(ok), "n_error": len(rows) - len(ok),
                "cgc_model_violation_units": sum(any(r["arms"]["CG-C"]["model"][m] for m in SAFE) for r in ok),
                "robust_reference_violation_units": sum(r["arms"][ROB]["audit_model"]["joint_mass_gt_0.0"] > 0 for r in ok),
                "coverage_zero_units": sum(not r["arms"]["CG-C"]["model"]["coverage"] for r in ok),
                "test_view_missing_units": sum("test" not in r["arms"]["CG-C"] for r in ok),
                "v41_equals_v29_cgc_units": sum(bool(r.get("v41_equals_v29_cgc")) for r in ok),
                "unit_cpu_s": {k: float(f([r["unit_cpu_s"] for r in ok])) for k, f in
                               (("mean", np.mean), ("p95", lambda x: np.percentile(x, 95)), ("max", np.max))}}


def dev(rows):
    ok, s = common(rows)
    n = len(A.QS) * PQ * 3
    # quota-weighted: dev and formal use different layer shares
    by = {(q, L): np.mean([r["unit_cpu_s"] for r in ok if r["q"] == q and r["stratum"] == L]) for q in A.QS for L in A.STRATA}
    s["formal_units"] = n
    s["formal_estimate_cpu_h"] = float(sum(by[q, L] * k * 3 for q in A.QS for L, k in
                                           (("margin", 30), ("middle", 10), ("none", 20))) / 3600)
    s["formal_estimate_cpu_h_p95"] = s["unit_cpu_s"]["p95"] * n / 3600
    json.dump(s, open(OUT / "dev_timing_v56.json", "w"), indent=1)
    print(json.dumps(s, indent=1))


def formal(rows):
    ok, s = common(rows)
    assert s["n_units"] == len(A.QS) * PQ * 3, s["n_units"]
    A.formal(rows)
    for f in ("joint_table.csv", "ocelot_budget_curve.csv", "prior_shift.csv"):     # "q<name>" -> "<name>"
        r = list(csv.reader(open(OUT / f)))
        j = r[0].index("question")
        with open(OUT / f, "w", newline="") as fh:
            csv.writer(fh).writerows([r[0]] + [x[:j] + [x[j][1:] if x[j] != "all" else "all"] + x[j + 1:] for x in r[1:]])
    p = json.loads((OUT / "primary.json").read_text())
    pr = p["primary"]
    for c in pr:
        c["p_floor"] = max(c["p_boot"], 2 / (A.B + 1))
    run = 0.0
    for k, i in enumerate(sorted(range(len(pr)), key=lambda i: pr[i]["p_floor"])):
        run = max(run, min(1.0, (len(pr) - k) * pr[i]["p_floor"]))
        pr[i]["p_holm"] = run
    p["run"] = s
    json.dump(p, open(OUT / "primary.json", "w"), indent=1)
    with open(OUT / "main_comparisons.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["comparison", "question", "n_units", "n_instances", "mean", "ci_lo", "ci_hi", "p_boot_floored", "p_holm"])
        for c in pr:
            w.writerow([c["comparison"], "all", c["n_units"], c["n_instances"], A.fmt(c["mean"]), A.fmt(c["ci_lo"]),
                        A.fmt(c["ci_hi"]), A.fmt(c["p_floor"]), A.fmt(c["p_holm"])])
            w.writerows([c["comparison"], q, "", "", A.fmt(v), "", "", "", ""] for q, v in c["per_question"].items())
    descriptive(ok)
    sensitivity(ok)


if __name__ == "__main__":
    LAYER = sys.argv[1]
    OUT.mkdir(exist_ok=True)
    (dev if LAYER == "dev" else formal)(A.load(LAYER))
