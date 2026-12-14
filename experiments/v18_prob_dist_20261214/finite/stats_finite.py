"""Distribution statistics over the exported branch CSVs (complete data; no sampling).

For each group: n_rows (branches), n_instances, n_unit_episodes, total weight, mean / quantiles (5,25,50,75,95) of
map_posterior, posterior (P(true secret | branch)), margin (= map_posterior - effective_threshold), unweighted and
weighted; exceed share (exact, tol 0) unweighted / weighted; frozen float-rule exceed share; number of distinct
map_posterior values (rounded to 1e-12) and share of the 5 most frequent values -> ECDF vs KDE recommendation.
Two populations per group:
  all_branches : every enumerated branch, weight = branch_weight (prior mass; each (unit, episode, step, view)
                 contributes total mass 1, so units/episodes/steps are equally weighted)
  on_policy    : branches with w_true > 0 (reachable in the actual execution under the true world), weight = w_true
Usage: stats_finite.py <csv.gz> <out.json> [--ecdf=<out.csv>] <spec> [<spec> ...]  (ECDF of map_posterior for the 1st spec)   spec = comma-separated column names
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

Q = (5, 25, 50, 75, 95)
USE = ["experiment", "arm", "instance_id", "unit_id", "episode", "coalition_size", "decision", "map_posterior",
       "posterior", "margin", "exceed", "exceed_float", "branch_weight", "w_true", "view_protected", "mechanism",
       "coalition_id", "action_class", "in_menu", "chosen", "node_on_policy", "output_kind", "on_policy_path",
       "comb_violation", "step"]


def wq(v, w):
    o = np.argsort(v, kind="mergesort")
    v, w = v[o], w[o]
    cw = np.cumsum(w)
    if cw[-1] <= 0:
        return [None] * len(Q)
    return [float(v[min(int(np.searchsorted(cw, q / 100 * cw[-1], side="left")), len(v) - 1)]) for q in Q]


def summ(df, wcol):
    if wcol == "w_true":
        df = df[df["w_true"] > 0]
    if len(df) == 0:
        return {"n_rows": 0}
    w = df[wcol].to_numpy(float)
    v = df["map_posterior"].to_numpy(float)
    p = df["posterior"].to_numpy(float)
    m = df["margin"].to_numpy(float)
    ex = df["exceed"].to_numpy(bool)
    exf = df["exceed_float"].to_numpy(bool)
    r = np.round(v, 12)
    uniq, inv = np.unique(r, return_inverse=True)
    mass = np.bincount(inv, weights=w)
    cnt = np.bincount(inv)
    out = {"n_rows": int(len(v)), "n_instances": int(df["instance_id"].nunique()),
           "n_unit_episodes": int((df["unit_id"].astype(str) + "#" + df["episode"].astype(str)).nunique()),
           "total_weight": float(w.sum()), "distinct_map_values": int(len(uniq)),
           "top5_values_share_unweighted": float(np.sort(cnt)[::-1][:5].sum() / cnt.sum()),
           "top5_values_share_weighted": float(np.sort(mass)[::-1][:5].sum() / mass.sum()),
           "share_map_eq_1_weighted": float(w[r == 1.0].sum() / w.sum())}
    for name, a in (("map_posterior", v), ("posterior_true_secret", p), ("margin", m)):
        out[name] = {"mean": float(a.mean()), "wmean": float((a * w).sum() / w.sum()),
                     "q": [float(x) for x in np.percentile(a, Q, method="inverted_cdf")], "wq": wq(a, w),
                     "min": float(a.min()), "max": float(a.max())}
    out.update({"exceed_n": int(ex.sum()), "exceed_share": float(ex.mean()),
                "exceed_share_weighted": float((ex * w).sum() / w.sum()),
                "exceed_float_n": int(exf.sum()), "exceed_float_share": float(exf.mean()),
                "exceed_float_share_weighted": float((exf * w).sum() / w.sum())})
    out["recommend"] = ("weighted ECDF (discrete: few atoms)" if (len(uniq) <= 50 or out["top5_values_share_weighted"] >= 0.5)
                        else "weighted ECDF primary; KDE only as visual aid")
    return out


def main(path, outp, *specs):
    ecdf_out = None
    if specs and specs[0].startswith("--ecdf="):
        ecdf_out, specs = specs[0][7:], specs[1:]
    df = pd.read_csv(path, usecols=lambda c: c in USE, dtype={"instance_id": str, "unit_id": str})
    if "posterior" not in df:
        df["posterior"] = np.nan
    if "exceed_float" not in df:
        df["exceed_float"] = False
    for c in ("exceed", "exceed_float", "view_protected", "in_menu", "chosen", "node_on_policy", "comb_violation"):
        if c in df:
            df[c] = df[c].astype(str) == "True"
    ecdf_rows = []
    res = {"_source": path, "_rows": int(len(df))}
    for s in specs:
        ks = s.split(",")
        res[s] = {}
        for g, d in df.groupby(ks, sort=True, observed=True):
            name = "|".join(map(str, g if isinstance(g, tuple) else (g,)))
            res[s][name] = {"all_branches": summ(d, "branch_weight"), "on_policy": summ(d, "w_true")}
            if ecdf_out is not None and s == specs[0]:
                for pop, wcol in (("all_branches", "branch_weight"), ("on_policy", "w_true")):
                    dd = d[d["w_true"] > 0] if wcol == "w_true" else d
                    if len(dd) == 0:
                        continue
                    r = np.round(dd["map_posterior"].to_numpy(float), 12)
                    w = dd[wcol].to_numpy(float)
                    u, inv = np.unique(r, return_inverse=True)
                    mass, cnt = np.bincount(inv, weights=w), np.bincount(inv)
                    cw, cn = np.cumsum(mass) / mass.sum(), np.cumsum(cnt) / cnt.sum()
                    for k in range(len(u)):
                        ecdf_rows.append([s, name, pop, repr(float(u[k])), repr(float(mass[k] / mass.sum())),
                                          int(cnt[k]), repr(float(cw[k])), repr(float(cn[k]))])
    json.dump(res, open(outp, "w"), indent=1)
    if ecdf_out is not None:
        pd.DataFrame(ecdf_rows, columns=["spec", "group", "population", "map_posterior", "weight_mass", "n_branches",
                                         "ecdf_weighted", "ecdf_unweighted"]).to_csv(ecdf_out, index=False)
    print("wrote", outp, len(df))


if __name__ == "__main__":
    main(*sys.argv[1:])
