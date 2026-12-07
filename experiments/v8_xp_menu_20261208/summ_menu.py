"""Summary for X-P-MENU (PREREG_XPMENU.md §3).

Usage: python3 summ_menu.py <out.json> <frozen xp_main_N3_raw.json.gz> FULL=<raw> DET=<raw> RX=<raw>
"""
import gzip
import json
import sys

import numpy as np


def boot(d, n=10_000, seed=0):
    d = np.asarray(d, float)
    rng = np.random.default_rng(seed)
    m = rng.choice(d, size=(n, len(d)), replace=True).mean(1)
    return [float(d.mean()), float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))]


def same(a, b, tol=1e-9):
    """Same audit counts and tree sizes per episode, utilities equal within tol.  Exact float equality is not
    required: the frozen results were produced on another machine and LP solutions differ in the last digits."""
    if len(a["per_episode"]) != len(b["per_episode"]) or abs(a["utility"] - b["utility"]) > tol:
        return False
    for p, q in zip(a["per_episode"], b["per_episode"]):
        if abs(p["u"] - q["u"]) > tol or p["tree_nodes"] != q["tree_nodes"] or p["comb"] != q["comb"]:
            return False
        if any(p["prob"][j]["viol"] != q["prob"][j]["viol"] or p["prob"][j]["branches"] != q["prob"][j]["branches"]
               for j in p["prob"]):
            return False
    return True


def cells(path, group="CG_IMM"):
    out, errors = {}, []
    for r in json.load(gzip.open(path, "rt")):
        if "error" in r:
            errors.append(r["seed"])
            continue
        for tau, rt in r["res"].items():
            out[(r["seed"], tau)] = rt[group]
    return out, errors


def main(dst, frozen, variants):
    ref, _ = cells(frozen)
    res = {"variants": {}, "paired": {}}
    C = {}
    for name, path in variants.items():
        c, errors = cells(path)
        C[name] = c
        js = sorted(next(iter(c.values()))["per_episode"][0]["prob"])
        s = {"pairs": len(c), "errors": errors, "utility": float(np.mean([v["utility"] for v in c.values()]))}
        for j in js:
            s[f"prob_pairs_j{j}"] = sum(sum(p["prob"][j]["viol"] for p in v["per_episode"]) > 0 for v in c.values())
            s[f"comb_pairs_j{j}"] = sum(sum(p["comb"][j] for p in v["per_episode"]) > 0 for v in c.values())
        s["zero_violations"] = all(s[k] == 0 for k in s if k.startswith(("prob_pairs", "comb_pairs")))
        res["variants"][name] = s
    keys = sorted(C["FULL"])
    for name in C:
        assert sorted(C[name]) == keys, name
    res["full_cells_missing_in_frozen"] = sum(k not in ref for k in keys)
    res["frozen_cells_not_run"] = sum(k not in C["FULL"] for k in ref)
    res["full_matches_frozen_CG_IMM"] = all(k in ref and same(ref[k], C["FULL"][k]) for k in keys)
    for a, b in (("DET", "FULL"), ("RX", "DET"), ("RX", "FULL")):
        d = [C[a][k]["utility"] - C[b][k]["utility"] for k in keys]
        res["paired"][f"{a}-{b}"] = {"diff_ci": boot(d), "n": len(d), "n_zero": int(sum(abs(x) < 1e-12 for x in d)),
                                     "n_negative": int(sum(x < -1e-12 for x in d)),
                                     "n_positive": int(sum(x > 1e-12 for x in d))}
    json.dump(res, open(dst, "w"), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], dict(a.split("=", 1) for a in sys.argv[3:]))
