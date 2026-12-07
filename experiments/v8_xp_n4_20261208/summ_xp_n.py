"""Summary and pre-registered decisions for X-P at N = 4 (PREREG_XPN4.md §3).

Usage: python3 summ_xp_n.py <raw.json.gz>
Copy of the frozen summ_xp.py (5415afb) with two changes only: the view sizes j are read from the data (1..N) instead
of the fixed 1..3, and a budget family that was not run (DP_RR at N = 4) is skipped instead of raising.  "Joint view"
still means j >= 2; every other rule (H1-H3, bootstrap, seed) is unchanged.
"""
import gzip
import json
import sys
from collections import defaultdict

import numpy as np

CG = "CG_IMM"
BUDGET = ("OCELOT_ME_P", "OCELOT_ME_S", "DP_RR")


def JS(pe):
    return sorted(pe[0]["prob"])


def boot(d, n=10_000, seed=0):
    d = np.asarray(d, float)
    rng = np.random.default_rng(seed)
    m = rng.choice(d, size=(n, len(d)), replace=True).mean(1)
    return float(d.mean()), float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def main(path):
    rows = json.load(gzip.open(path, "rt"))
    errors = [r["seed"] for r in rows if "error" in r]
    cell = defaultdict(dict)                  # group -> (seed, tau) -> record
    for r in rows:
        if "error" in r:
            continue
        for tau, rt in r["res"].items():
            for g, v in rt.items():
                pe = v["per_episode"]
                rec = {"u": v["utility"], "wall_ms": v["stats"].get("wall_ms")}
                for j in JS(pe):
                    rec[f"pv{j}"] = sum(p["prob"][j]["viol"] for p in pe)
                    rec[f"pb{j}"] = sum(p["prob"][j]["branches"] for p in pe)
                    rec[f"cv{j}"] = None if pe[0]["comb"] is None else sum(p["comb"][j] for p in pe)
                if "viol_1e6" in pe[0]:
                    rec["v1e6"] = sum(p["viol_1e6"] for p in pe)
                cell[g][(r["seed"], tau)] = rec
    keys = sorted(cell[CG])
    js = sorted({k[2:] for rec in cell[CG].values() for k in rec if k.startswith("pv")})
    out = {"instances": len({k[0] for k in keys}), "pairs": len(keys), "errors": errors, "groups": {}}
    for g, d in cell.items():
        assert sorted(d) == keys, g
        recs = [d[k] for k in keys]
        s = {"pairs": len(recs), "utility": float(np.mean([x["u"] for x in recs]))}
        for j in js:
            s[f"prob_pairs_j{j}"] = sum(x[f"pv{j}"] > 0 for x in recs)
            s[f"prob_branches_j{j}"] = sum(x[f"pv{j}"] for x in recs)
            s[f"audited_branches_j{j}"] = sum(x[f"pb{j}"] for x in recs)
            s[f"comb_pairs_j{j}"] = None if recs[0][f"cv{j}"] is None else sum(x[f"cv{j}"] > 0 for x in recs)
        s["prob_pairs_joint"] = sum(sum(x[f"pv{j}"] for j in js if j != "1") > 0 for x in recs)
        s["prob_pairs_any"] = sum(sum(x[f"pv{j}"] for j in js) > 0 for x in recs)
        s["comb_pairs_any"] = None if recs[0]["cv1"] is None else sum(sum(x[f"cv{j}"] for j in js) > 0 for x in recs)
        if "v1e6" in recs[0]:
            s["prob_pairs_any_tol1e6"] = sum(x["v1e6"] > 0 for x in recs)
        s["wall_ms_median"] = float(np.median([x["wall_ms"] for x in recs]))
        out["groups"][g] = s
    G = out["groups"]
    uc = G[CG]["utility"]
    dec = {}
    h1 = all(G[g][f"prob_pairs_j{j}"] == 0 and G[g][f"comb_pairs_j{j}"] == 0 for g in ("CG_IMM", "CG_OPD")
             for j in js)
    dec["H1"] = "成立" if h1 else "FAIL"
    for m in BUDGET:
        pts = sorted((g for g in G if g.startswith(m + "@")), key=lambda g: float(g.split("@")[1]))
        if not pts:
            dec[f"H2/{m}"] = {"result": "未运行"}
            continue
        ok = [g for g in pts if G[g]["utility"] >= uc]
        if not ok:
            near = max(pts, key=lambda g: G[g]["utility"])
            dec[f"H2/{m}"] = {"result": "不可检验", "closest": near, "closest_utility": G[near]["utility"]}
        else:
            bad = [g for g in ok if G[g]["prob_pairs_joint"] == 0]
            dec[f"H2/{m}"] = {"result": "成立" if not bad else "不成立", "points_at_or_above_cg": ok,
                              "zero_joint_points": bad}
        zero = [g for g in pts if G[g]["prob_pairs_any"] == 0 and (G[g]["comb_pairs_any"] in (0, None))]
        if zero:
            best = max(zero, key=lambda g: G[g]["utility"])
            diff = [cell[best][k]["u"] - cell[CG][k]["u"] for k in keys]
            out.setdefault("desc", {})[f"best_zero_violation/{m}"] = {"point": best, "utility": G[best]["utility"],
                                                                     "minus_cg": boot(diff)}
        else:
            out.setdefault("desc", {})[f"best_zero_violation/{m}"] = None
    for g in ("SA", "STATELESS"):
        dec[f"H3/{g}"] = "成立" if G[g]["prob_pairs_j2"] > 0 else "不成立"
        out.setdefault("desc", {})[f"utility_minus_cg/{g}"] = boot([cell[g][k]["u"] - cell[CG][k]["u"] for k in keys])
    out["decisions"] = dec
    return out


if __name__ == "__main__":
    res = main(sys.argv[1])
    dst = sys.argv[1].replace("_raw.json.gz", "_summary.json")
    with open(dst, "w") as h:
        json.dump(res, h, ensure_ascii=False, indent=1)
    print(json.dumps(res["decisions"], ensure_ascii=False, indent=1))
