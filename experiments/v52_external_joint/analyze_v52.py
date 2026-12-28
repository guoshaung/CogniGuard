"""V52 analysis (PREREG_V52 sections 4-5).  Usage:  analyze_v52.py <dev|formal>

Inputs: V52 rows (V52_RAW/<dataset>/<stage>/rows_w*.jsonl), the saved v29 EduJoint unit rows (reused arms) and the
saved V49B rows (reused arms).  Unit of analysis: instance (EduJoint: seed, both tau units in one cluster; real
programs: (question, instance), all tau tags in one cluster).  Intervals: paired bootstrap over instances, 10,000
resamples, seed 20261228.  Service gain = (SU(m) - SU(ALLX)) / (SU(NONE) - SU(ALLX)) on task-covered units, ratio of
means (no protection = 100%).

dev    -> results/selection.json: parameter chosen for each method family at matched service and at matched
          protection (closest to CogniGuard on the dev instances; 'not reached' when no grid point lies on the
          other side of CogniGuard's value, the closest point is then used and labelled).
formal -> results/external_joint.csv, results/primary.json (four Holm-corrected comparisons, EduJoint main A).
"""
from __future__ import annotations

import csv
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from fractions import Fraction as F

HERE = Path(__file__).resolve().parent
RAW = Path(os.environ["V52_RAW"])
V29_ROWS = Path(os.environ["V29_ROWS"])                # saved v29 formal unit rows (local)
V49_RUN = Path(os.environ["V49_RUN_DIR"])
B = 10_000
SEED = 20261228
FAMILIES = {
    "BT": ["BT"] + [f"BT-curve[{t}]" for t in ("3/5", "7/10", "3/4", "4/5", "9/10")],
    "PML-fav": [f"PML-fav[{e}]" for e in ("ln1.25", "ln1.5", "ln2", "ln3", "ln4")],
    "PML-state": [f"PML-state[{e}]" for e in ("ln1.25", "ln1.5", "ln2", "ln3", "ln4")],
    "OCB": [f"OCB-b{b}" for b in ("0.25", "0.5", "1", "2", "4")],
}
METRICS = ("bgT_post", "bgS_post", "bgS_gain", "refuse", "SSU_viol_task", "R_C0.75x3:viol", "PVR")


def load(path_glob):
    out = []
    for f in sorted(path_glob):
        for line in open(f):
            r = json.loads(line)
            if not r.get("error"):
                out.append(r)
    return out


# ------------------------------------------------------------------------------------------------ unit tables
def edu_table(stage):
    """{(part, cluster): {method: [unit dicts]}} with SU_task, coverage and METRICS per unit."""
    tab = defaultdict(lambda: defaultdict(list))
    for r in load((RAW / "edu" / stage).glob("rows_w*.jsonl")):
        part = r["layer"]
        cov = r["arms"].get("NONE", r["arms"]["ALLX"]).get("coverage")
        for m, d in r["arms"].items():
            tab[(part, r["seed"])][m].append({**d, "_cov": cov, "_tau": r["tau"]})
    if stage == "formal":                               # reuse the saved v29 arms (CogniGuard etc.)
        for f in sorted(V29_ROWS.glob("units_w*.jsonl")):
            for line in open(f):
                r = json.loads(line)
                if r["arm"] in ("ALLX", "NOINFO", "GP-CK"):
                    continue
                d = {"SU_task": r["eval"].get("SU_task"), "refuse": r["eval"].get("refuse"),
                     "SSU_viol_task": r["eval_v2"].get("SSU_viol_task"),
                     "R_C0.75x3:viol": r["eval_v2"].get("R_C0.75x3:viol"), "PVR": r["eval_v2"].get("PVR"),
                     "R_exact": r["eval_v2"].get("R_exact"), **{k: r["bayes"].get(k) for k in
                                                                ("bgT_post", "bgS_post", "bgS_gain")},
                     "coverage": r["task_coverage"]}
                d = {k: (float(F(v)) if isinstance(v, (int, float, str)) and v is not None else v) for k, v in d.items()}
                tab[(r["layer"], r["seed"])][r["arm"]].append({**d, "_cov": r["task_coverage"], "_tau": r["tau"]})
    return tab


def real_table(stage, view):
    tab = defaultdict(lambda: defaultdict(list))
    rows49 = load((V49_RUN / stage).glob("rows_w*.jsonl"))
    new = {r["key"]: r for r in load((RAW / "real" / stage).glob("rows_w*.jsonl"))}
    for r in rows49:
        key = repr((r["q"], r["seed"], r["tau"]))
        arms = dict(r["arms"])
        if key in new:
            arms.update(new[key]["arms"])
        cov = (arms["NONE"].get(view) or {}).get("coverage")
        for m, d in arms.items():
            v = d.get(view)
            if v is None:
                continue
            tab[(f"q{r['q']}", r["seed"])][m].append({**{k: v.get(k) for k in ("SU_task",) + METRICS},
                                                      "_cov": cov, "_tau": r["tau"]})
    return tab


# ------------------------------------------------------------------------------------------------ statistics
def cluster_arrays(tab, clusters, m):
    """Per cluster: sums and counts of each metric and of covered SU for method m, NONE and ALLX."""
    out = {k: np.zeros(len(clusters)) for k in ("su", "su_none", "su_allx", "ncov")}
    for k in METRICS:
        out[k] = np.zeros(len(clusters))
        out["n_" + k] = np.zeros(len(clusters))
    for j, c in enumerate(clusters):
        units = {u["_tau"]: u for u in tab[c].get(m, [])}
        none = {u["_tau"]: u for u in tab[c].get("NONE", [])}
        allx = {u["_tau"]: u for u in tab[c].get("ALLX", [])}
        for tau, u in units.items():
            for k in METRICS:
                if u.get(k) is not None:
                    out[k][j] += u[k]
                    out["n_" + k][j] += 1
            if (u.get("_cov") or 0) > 0 and u.get("SU_task") is not None and tau in none and tau in allx:
                out["su"][j] += u["SU_task"]
                out["su_none"][j] += none[tau]["SU_task"]
                out["su_allx"][j] += allx[tau]["SU_task"]
                out["ncov"][j] += 1
    return out


def stat(a, k, idx=None):
    s = slice(None) if idx is None else idx
    if k == "gain":
        num = a["su"][s].sum(-1) - a["su_allx"][s].sum(-1)
        den = a["su_none"][s].sum(-1) - a["su_allx"][s].sum(-1)
        return np.where(np.abs(den) > 1e-12, num / np.where(den == 0, 1, den), np.nan)
    n = a["n_" + k][s].sum(-1)
    return np.where(n > 0, a[k][s].sum(-1) / np.where(n == 0, 1, n), np.nan)


def boot_idx(n, b=B):
    return np.random.default_rng(SEED).integers(0, n, size=(b, n))


def summarize(tab, clusters, methods):
    idx = boot_idx(len(clusters))
    rows = []
    for m in methods:
        a = cluster_arrays(tab, clusters, m)
        n_units = int(sum(len(tab[c].get(m, [])) for c in clusters))
        if not n_units:
            continue
        for k in ("gain",) + METRICS:
            pt = float(stat(a, k))
            bs = stat(a, k, idx)
            lo, hi = np.nanpercentile(bs, [2.5, 97.5]) if np.isfinite(bs).any() else (np.nan, np.nan)
            rows.append({"method": m, "metric": "service_gain" if k == "gain" else k, "mean": pt,
                         "ci_lo": float(lo), "ci_hi": float(hi), "n_units": n_units, "n_instances": len(clusters)})
    return rows


def paired(tab, clusters, m1, m2, k):
    idx = boot_idx(len(clusters))
    a1, a2 = cluster_arrays(tab, clusters, m1), cluster_arrays(tab, clusters, m2)
    d = float(stat(a1, k) - stat(a2, k))
    bs = stat(a1, k, idx) - stat(a2, k, idx)
    lo, hi = np.nanpercentile(bs, [2.5, 97.5])
    p = min(1.0, 2 * min(float(np.mean(bs <= 0)), float(np.mean(bs >= 0))))
    p = max(p, 2 / (B + 1))
    return {"diff": d, "ci_lo": float(lo), "ci_hi": float(hi), "p_boot": p}


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    out, run = [0.0] * len(ps), 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - r) * ps[i]))
        out[i] = run
    return out


# ------------------------------------------------------------------------------------------------ selection
def select(tab, clusters, ref="CG-C"):
    a_ref = cluster_arrays(tab, clusters, ref)
    tgt = {"service": float(stat(a_ref, "gain")), "protection": float(stat(a_ref, "bgT_post"))}
    sel = {"reference": ref, "reference_values": tgt}
    for fam, ms in FAMILIES.items():
        vals = {}
        for m in ms:
            if any(tab[c].get(m) for c in clusters):
                a = cluster_arrays(tab, clusters, m)
                vals[m] = {"service": float(stat(a, "gain")), "protection": float(stat(a, "bgT_post"))}
        if not vals:
            continue
        sel[fam] = {"grid": vals}
        for what in ("service", "protection"):
            best = min(vals, key=lambda m: (abs(vals[m][what] - tgt[what]), ms.index(m)))
            lo = min(v[what] for v in vals.values())
            hi = max(v[what] for v in vals.values())
            sel[fam][what] = {"method": best, "value": vals[best][what], "target": tgt[what],
                              "reached": bool(lo <= tgt[what] <= hi)}
    return sel


def main():
    stage = sys.argv[1]
    res = HERE / "results"
    res.mkdir(exist_ok=True)
    if stage == "dev":
        out = {"edu": select(edu_table("dev"), sorted(edu_table("dev")))}
        tr = real_table("dev", "model")
        out["real_model"] = select(tr, sorted(tr))
        trt = real_table("dev", "test")
        out["real_test"] = select(trt, sorted(trt))
        (res / "selection.json").write_text(json.dumps(out, indent=1) + "\n")
        print(json.dumps({k: {f: v[f].get("service", {}).get("method") if isinstance(v.get(f), dict) else None
                              for f in FAMILIES} for k, v in out.items()}, indent=1))
        return
    sel = json.loads((res / "selection.json").read_text())
    rows = []
    et = edu_table("formal")
    parts = {"A": sorted(c for c in et if c[0] == "A"), "ANF": sorted(c for c in et if c[0] == "ANF")}
    methods = sorted({m for c in et for m in et[c]})
    for part, cl in parts.items():
        for r in summarize(et, cl, methods):
            rows.append({"dataset": "EduJoint", "part": part, "view": "model", **r})
    for view in ("model", "test"):
        tr = real_table("formal", view)
        cl = sorted(tr)
        for r in summarize(tr, cl, sorted({m for c in tr for m in tr[c]})):
            rows.append({"dataset": "real_programs", "part": "all", "view": view, **r})
    with open(res / "external_joint.csv", "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    cl = parts["A"]
    s = sel["edu"]
    comps = [("P1 service gain at matched protection: CG-C - BT", s["BT"]["protection"], "gain"),
             ("P2 service gain at matched protection: CG-C - PML-fav", s["PML-fav"]["protection"], "gain"),
             ("P3 asset guessing at matched service: CG-C - BT", s["BT"]["service"], "bgT_post"),
             ("P4 asset guessing at matched service: CG-C - PML-fav", s["PML-fav"]["service"], "bgT_post")]
    prim = []
    for name, pick, k in comps:
        r = paired(et, cl, "CG-C", pick["method"], k)
        prim.append({"comparison": name, "comparator": pick["method"], "reached_on_dev": pick["reached"],
                     "n_instances": len(cl), **r})
    for r, ph in zip(prim, holm([r["p_boot"] for r in prim])):
        r["p_holm"] = ph
    (res / "primary.json").write_text(json.dumps({"primary": prim, "selection": sel}, indent=1) + "\n")
    print(json.dumps(prim, indent=1))


if __name__ == "__main__":
    main()
