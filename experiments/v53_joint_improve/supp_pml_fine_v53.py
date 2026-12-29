"""V53 post-freeze supplementary check (descriptive; does not replace any primary comparison).
The frozen comparisons B1/B2 interpolate the PML service linearly between eps = ln 2.5 and ln 3, where it jumps.  This
script runs intermediate eps on the same 2,000 formal EduJoint units and repeats the matched comparison on the finer curve.
Usage:  supp_pml_fine_v53.py run <worker> <n_workers>      rows -> $V53_RAW/edu/supp_pml/
        supp_pml_fine_v53.py analyze                       -> results/supp_matched_v53.csv, results/supp_pml_fine_v53.csv
ln 2.5 and ln 3 are rerun as a consistency check against the formal rows.
"""
import csv
import json
import math
import sys
from fractions import Fraction as F

import numpy as np

import run_v53 as R

FINE = (1.75, 2.25, 2.5, 2.6, 2.7, 2.8, 2.9, 3.0, 3.5)
OUT = R.RAW / "edu" / "supp_pml"


def run(k, n):
    import ext_methods as M
    import ext_v53 as X
    OUT.mkdir(parents=True, exist_ok=True)
    units = [(s, t) for s in range(853000, 854000) for t in ("1/2", "3/4")][k::n]
    with open(OUT / f"rows_w{k}.jsonl", "w") as h:
        for s, t in units:
            inst, RR = R.make_edu(s, F(t), "formal")
            arms = {}
            for e in FINE:
                arms[f"PML-fav[ln{e:g}]"] = R.metrics(RR, inst, M.build(inst, M.pml_chooser(inst, math.log(e), "fav")))
                arms[f"PML2[ln{e:g},attr=cap]"] = R.metrics(RR, inst, M.build(inst, X.pml2_chooser(inst, math.log(e), "cap")))
            h.write(json.dumps({"seed": s, "tau": t, "arms": arms}) + "\n")


def curve(pt, bs, names, t, bt):
    """Service at asset guessing t on the polyline through the given methods (nan outside the range)."""
    def one(x, y, v):
        o = np.argsort(x)
        return np.interp(v, x[o], y[o]) if x[o][0] <= v <= x[o][-1] else np.nan
    p = one(np.array([pt[m][1] for m in names]), np.array([pt[m][0] for m in names]), t)
    X, Y = np.array([bs[m][1] for m in names]).T, np.array([bs[m][0] for m in names]).T
    return p, np.array([one(X[r], Y[r], bt[r]) for r in range(len(bt))])


def analyze():
    import analyze_v53 as A
    tab = A.load("edu", "formal", "model")
    n = mism = 0
    for f in sorted(OUT.glob("rows_w*.jsonl")):
        for r in map(json.loads, open(f)):
            for m, d in r["arms"].items():
                old = [u for u in tab[r["seed"]].get(m, []) if u["_tau"] == r["tau"]]
                if old:
                    n += 1
                    mism += any(abs((old[0][k] or 0) - (d[k] or 0)) > 1e-9 for k in ("SU_task", "bgT_post", "bgS_post", "PVR"))
                else:
                    tab[r["seed"]][m].append({**d, "_cov": d["coverage"], "_tau": r["tau"], "_cpu": 0.0})
    print("consistency check: compared", n, "mismatches", mism)
    cl = sorted(tab)
    idx = np.random.default_rng(A.SEED).integers(0, len(cl), size=(A.B, len(cl)))
    names = sorted({m for c in tab for m in tab[c]})
    pt, bs, full = {}, {}, {}
    for m in names:
        o = A.arrays(tab, cl, m)
        pt[m] = (float(A.st(o, "gain")), float(A.st(o, "bgT_post")))
        bs[m] = (A.st(o, "gain", idx), A.st(o, "bgT_post", idx))
        full[m] = {k: float(A.st(o, k)) for k in ("gain", "bgT_post", "bgS_post", "R_C0.75x3:viol", "PVR")}
    eps = lambda m: float(m.split("ln")[1].split(",")[0].rstrip("]"))
    fav = sorted((m for m in names if m.startswith("PML-fav")), key=eps)
    cap = sorted((m for m in names if m.endswith("attr=cap]")), key=eps)
    five = (1.5, 2, 2.5, 3, 4)
    refs = {"PML-fav, frozen 5 eps": [m for m in fav if eps(m) in five], "PML-fav, fine eps": fav,
            "PML2 attr=cap, frozen 5 eps": [m for m in cap if eps(m) in five], "PML2 attr=cap, fine eps": cap,
            "OCB accounting rule": [m for m in names if m.startswith("OCB")]}
    with open(A.HERE / "results" / "supp_pml_fine_v53.csv", "w", newline="") as h:
        w = csv.writer(h)
        w.writerow(["method", *full[fav[0]]])
        for m in fav + cap:
            w.writerow([m, *full[m].values()])
    with open(A.HERE / "results" / "supp_matched_v53.csv", "w", newline="") as h:
        w = csv.writer(h)
        w.writerow(["method", "asset_guessing", "service_gain", "reference_curve", "reference_service", "diff", "ci_lo",
                    "ci_hi", "resamples_outside_range"])
        for m in [f"{a}[l={l}]" for a in ("A1J", "CG-C") for l in ("2", "5/2", "3", "4", "5")]:
            for ref, ms in refs.items():
                p, b = curve(pt, bs, ms, pt[m][1], bs[m][1])
                d = bs[m][0] - b
                w.writerow([m, pt[m][1], pt[m][0], ref, p, pt[m][0] - p, np.nanpercentile(d, 2.5),
                            np.nanpercentile(d, 97.5), int(np.isnan(d).sum())])


if __name__ == "__main__":
    analyze() if sys.argv[1] == "analyze" else run(int(sys.argv[2]), int(sys.argv[3]))
