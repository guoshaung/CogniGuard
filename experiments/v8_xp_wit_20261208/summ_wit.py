"""Summary for X-P-WIT (PREREG_XPWIT.md §3).

Usage: python3 summ_wit.py <out.json> <frozen xp_main_N3_raw.json.gz> DROP1=<raw> NONE=<raw>
The FULL reference is the CG_IMM group of the frozen X-P raw file (all witnesses registered).
Unit: evaluation pair (instance, tau).  Strata: number of witnesses of the instance (n_full).
"""
import gzip
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "v8_xp_menu_20261208"))
from summ_menu import boot, same  # noqa: E402


def cells(path, group="CG_IMM"):
    out, wit, errors = {}, {}, []
    for r in json.load(gzip.open(path, "rt")):
        if "error" in r:
            errors.append(r["seed"])
            continue
        for tau, rt in r["res"].items():
            out[(r["seed"], tau)] = rt[group]
            wit[(r["seed"], tau)] = r.get("wit")
    return out, wit, errors


def stats(c, keys):
    js = sorted(c[keys[0]]["per_episode"][0]["prob"]) if keys else []
    s = {"pairs": len(keys), "utility": float(np.mean([c[k]["utility"] for k in keys])) if keys else None}
    for j in js:
        s[f"prob_pairs_j{j}"] = sum(sum(p["prob"][j]["viol"] for p in c[k]["per_episode"]) > 0 for k in keys)
        s[f"comb_pairs_j{j}"] = sum(sum(p["comb"][j] for p in c[k]["per_episode"]) > 0 for k in keys)
    s["prob_pairs_any"] = sum(sum(sum(v["viol"] for v in p["prob"].values()) for p in c[k]["per_episode"]) > 0
                              for k in keys)
    s["comb_pairs_any"] = sum(sum(sum(p["comb"].values()) for p in c[k]["per_episode"]) > 0 for k in keys)
    # share of final history-tree nodes on which the grand coalition (largest view) holds a complete witness
    jmax = js[-1] if js else None
    num = sum(p["comb"][jmax] for k in keys for p in c[k]["per_episode"]) if keys else 0
    den = sum(p["tree_nodes"] for k in keys for p in c[k]["per_episode"]) if keys else 0
    s["comb_final_nodes_largest_view"] = [num, den]
    return s


def main(dst, frozen, variants):
    C, W = {}, {}
    C["FULL"], _, _ = cells(frozen)
    res = {"errors": {}, "modes": {}, "by_n_witnesses": {}, "paired_utility_minus_FULL": {}}
    for name, path in variants.items():
        C[name], W[name], res["errors"][name] = cells(path)
    keys = sorted(C["DROP1"])
    assert sorted(C["NONE"]) == keys
    res["cells_missing_in_frozen"] = sum(k not in C["FULL"] for k in keys)
    res["frozen_cells_not_run"] = sum(k not in C["DROP1"] for k in C["FULL"])
    nw = {k: W["DROP1"][k]["n_full"] for k in keys}
    assert all(W["NONE"][k]["n_full"] == nw[k] for k in keys)
    for name in ("FULL", "DROP1", "NONE"):
        res["modes"][name] = stats(C[name], [k for k in keys if k in C[name]])
    for n in sorted(set(nw.values())):
        ks = [k for k in keys if nw[k] == n]
        res["by_n_witnesses"][str(n)] = {name: stats(C[name], [k for k in ks if k in C[name]])
                                         for name in ("FULL", "DROP1", "NONE")}
    one = [k for k in keys if nw[k] == 1]
    res["drop1_equals_none_when_one_witness"] = all(same(C["DROP1"][k], C["NONE"][k]) for k in one)
    for name in ("DROP1", "NONE"):
        ks = [k for k in keys if k in C["FULL"]]
        d = [C[name][k]["utility"] - C["FULL"][k]["utility"] for k in ks]
        res["paired_utility_minus_FULL"][name] = {"diff_ci": boot(d), "n": len(d)}
    json.dump(res, open(dst, "w"), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], dict(a.split("=", 1) for a in sys.argv[3:]))
