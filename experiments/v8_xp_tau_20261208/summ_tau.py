"""Per-threshold summary for X-P-TAU (PREREG_XPTAU.md §3).

Usage: python3 summ_tau.py <out.json> <raw1.json.gz> [<raw2.json.gz> ...]
Rows from all inputs are pooled (a (seed, tau) cell may appear in one input only), split by threshold, and each split
is summarised with summ_xp_n.main, i.e. with the frozen X-P rules.  Inputs may be the frozen X-P raw file (tau 0.34,
0.5, all groups) and the new raw file (other thresholds); groups absent from an input are simply absent for that tau.
"""
import gzip
import json
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "v8_xp_n4_20261208"))
import summ_xp_n  # noqa: E402


def main(out, paths):
    by_tau = defaultdict(dict)                      # tau -> seed -> row restricted to that tau
    errors = []
    for p in paths:
        for r in json.load(gzip.open(p, "rt")):
            if "error" in r:
                errors.append([p, r["seed"]])
                continue
            for tau, rt in r["res"].items():
                key = str(float(tau))
                assert r["seed"] not in by_tau[key], (key, r["seed"])
                by_tau[key][r["seed"]] = {**{k: v for k, v in r.items() if k != "res"}, "res": {tau: rt}}
    res = {"errors": errors, "by_tau": {}}
    with tempfile.TemporaryDirectory() as tmp:
        for tau in sorted(by_tau, key=float):
            f = Path(tmp) / f"tau_{tau}_raw.json.gz"
            with gzip.open(f, "wt") as h:
                json.dump(list(by_tau[tau].values()), h)
            res["by_tau"][tau] = summ_xp_n.main(str(f))
    # utilities on the instances that are eligible at every threshold of the grid (same instances across thresholds)
    taus = sorted(by_tau, key=float)
    for name, grid in (("all_thresholds", taus), ("thresholds_ge_0.34", [t for t in taus if float(t) >= 0.34])):
        common = sorted(set.intersection(*(set(by_tau[t]) for t in grid))) if grid else []
        sec = {"thresholds": grid, "instances": len(common), "utility": {}}
        for t in grid:
            sec["utility"][t] = {}
            for g in ("CG_IMM", "CG_OPD", "SA", "STATELESS"):
                us = [next(iter(by_tau[t][s]["res"].values()))[g]["utility"] for s in common
                      if g in next(iter(by_tau[t][s]["res"].values()))]
                if us:
                    sec["utility"][t][g] = sum(us) / len(us)
        res.setdefault("common", {})[name] = sec
    json.dump(res, open(out, "w"), ensure_ascii=False, indent=1)
    for tau, s in res["by_tau"].items():
        G = s["groups"]
        print(tau, "pairs", s["pairs"], {g: (round(G[g]["utility"], 3), G[g]["prob_pairs_any"]) for g in
                                         ("CG_IMM", "CG_OPD", "SA", "STATELESS") if g in G}, s["decisions"].get("H1"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
