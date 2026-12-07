"""Post hoc, descriptive only (not in PREREG_XPTAU.md): utilities by the lowest threshold at which an instance is eligible.

Usage: python3 strata_tau.py <out.json> <frozen xp_main_N3_raw.json.gz> <xp_tau_raw.json.gz>
An instance is eligible at a threshold when every view's initial maximum posterior does not exceed it, so the eligible
set grows with the threshold.  The per-threshold table of the frozen summary pools different instance sets; this script
splits each threshold's instances by the first threshold at which they entered, using the same per-instance utility
field that summ_tau.py reads.  It adds no decision.
"""
import gzip
import json
import sys
from collections import defaultdict

GROUPS = ("CG_IMM", "CG_OPD", "SA", "STATELESS")


def main(out, paths):
    by_tau = defaultdict(dict)
    for p in paths:
        for r in json.load(gzip.open(p, "rt")):
            if "error" not in r:
                for tau, rt in r["res"].items():
                    by_tau[str(float(tau))][r["seed"]] = rt
    taus = sorted(by_tau, key=float)
    first = {}
    for t in taus:
        for s in by_tau[t]:
            first.setdefault(s, t)
    res = {"note": "post hoc, descriptive", "thresholds": taus, "strata": {}}
    for f in sorted(set(first.values()), key=float):
        seeds = sorted(s for s, t in first.items() if t == f)
        sec = {"instances": len(seeds), "utility": {}}
        for t in taus:
            if float(t) < float(f):
                continue
            assert all(s in by_tau[t] for s in seeds), (f, t)
            sec["utility"][t] = {g: sum(by_tau[t][s][g]["utility"] for s in seeds) / len(seeds) for g in GROUPS}
        res["strata"][f] = sec
    json.dump(res, open(out, "w"), ensure_ascii=False, indent=1)
    for f, sec in res["strata"].items():
        print("first eligible at", f, "instances", sec["instances"])
        for t, u in sec["utility"].items():
            print("  tau", t, {g: round(v, 3) for g, v in u.items()})


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
