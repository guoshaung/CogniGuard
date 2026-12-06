"""Summary of E-K1 (PREREG_EK1 §3-§4).  Usage: summ_ek1.py <raw.json.gz> [...]"""

import gzip
import json
import sys
from collections import defaultdict

import numpy as np

ARMS = ("IMMEDIATE", "OPD_UNI")


def boot(d, n=10000, seed=0):
    d = np.asarray(d, float)
    if len(d) == 0:
        return (float("nan"),) * 3
    rng = np.random.default_rng(seed)
    m = rng.choice(d, (n, len(d))).mean(1)
    return float(d.mean()), float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def summarise(rows):
    N = rows[0]["N"]
    errs = [r for r in rows if "error" in r]
    ok = [r for r in rows if "error" not in r]
    out = {"N": N, "instances": len(ok), "errors": len(errs), "units": sum(len(r["res"]) for r in ok), "arms": {}}
    ks = list(range(1, N + 1))
    for arm in ARMS:
        U = defaultdict(list)
        k0_fail = 0
        gap = {k: {j: {"units": 0, "prob_units": 0, "comb_units": 0, "prob_branches": 0, "comb_nodes": 0}
                   for j in range(1, N + 1)} for k in ks}
        cost = defaultdict(lambda: defaultdict(list))
        for r in ok:
            for tau, rt in r["res"].items():
                for k in ks:
                    v = rt[f"k{k}/{arm}"]
                    U[k].append(v["utility"])
                    for kk in ("lp_solves", "wall_ms", "decide_ms", "n_views"):
                        cost[k][kk].append(v["stats"].get(kk, 0))
                    for j in range(1, N + 1):
                        pb = sum(p["prob"].get(str(j), p["prob"].get(j, {})).get("viol", 0) for p in v["per_episode"])
                        cb = sum(p["comb"].get(str(j), p["comb"].get(j, {})).get("viol", 0) for p in v["per_episode"])
                        g = gap[k][j]
                        g["units"] += 1
                        g["prob_branches"] += pb
                        g["comb_nodes"] += cb
                        g["prob_units"] += pb > 0
                        g["comb_units"] += cb > 0
                        if j <= k and (pb or cb):
                            k0_fail += 1
        a = {"K0_violations_on_protected_views": k0_fail, "K0": "PASS" if k0_fail == 0 else "FAIL",
             "utility_mean": {k: float(np.mean(U[k])) for k in ks},
             "K1_gap": {k: {j: gap[k][j] for j in range(k + 1, N + 1)} for k in ks if k < N}}
        if k0_fail == 0:
            d = np.array(U[1]) - np.array(U[N])
            m, lo, hi = boot(d)
            a["K2"] = {"diff": m, "ci": [lo, hi], "verdict": "SUPPORTED" if lo > 0 else "NOT_SUPPORTED",
                       "n_units": len(d), "n_zero_diff": int((np.abs(d) < 1e-12).sum())}
            a["K3"] = {f"{k}-{k+1}": dict(zip(("diff", "lo", "hi"), boot(np.array(U[k]) - np.array(U[k + 1]))))
                       for k in ks[:-1]}
        a["K4"] = {k: {kk: float(np.median(v)) for kk, v in cost[k].items()} for k in ks}
        a["K4_ratio_vs_k1"] = {k: {kk: (float(np.median(cost[k][kk])) / max(1e-9, float(np.median(cost[1][kk]))))
                                   for kk in ("lp_solves", "wall_ms")} for k in ks}
        out["arms"][arm] = a
    return out


if __name__ == "__main__":
    for p in sys.argv[1:]:
        rows = json.load(gzip.open(p, "rt"))
        print(json.dumps({"file": p, **summarise(rows)}, indent=1))
