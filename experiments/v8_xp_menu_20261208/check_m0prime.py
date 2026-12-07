"""Same-machine implementation check M0' (ADDENDUM_XPMENU_M0.md; post hoc, not in PREREG_XPMENU.md).

Compares, per (seed, tau), with the tolerance rule of summ_menu.same:
  FULL rerun of the menu runner (this machine)  vs  unpatched frozen X-P code rerun on this machine   -> M0'
  FULL rerun of the menu runner (this machine)  vs  frozen X-P result (other machine)                 -> M0 as registered
  unpatched rerun (this machine)                vs  frozen X-P result (other machine)

    python3 check_m0prime.py <FULL rerun raw.json.gz> <unpatched rerun raw.json.gz> <frozen xp_main_N3_raw.json.gz> <out.json>
"""
import json
import sys

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from summ_menu import cells, same  # noqa: E402


def main(full, unpatched, frozen, out):
    F, _ = cells(full)
    U, _ = cells(unpatched)
    R, _ = cells(frozen)
    assert sorted(F) == sorted(U) == sorted(R), (len(F), len(U), len(R))
    keys = sorted(F)
    diff = [k for k in keys if not same(R[k], F[k])]
    res = {"cells": len(keys),
           "full_rerun_equals_unpatched_rerun": sum(same(U[k], F[k]) for k in keys),
           "full_rerun_equals_frozen": len(keys) - len(diff),
           "unpatched_rerun_equals_frozen": sum(same(R[k], U[k]) for k in keys),
           "mean_utility": {"frozen": float(np.mean([R[k]["utility"] for k in keys])),
                            "full_rerun": float(np.mean([F[k]["utility"] for k in keys])),
                            "unpatched_rerun": float(np.mean([U[k]["utility"] for k in keys]))},
           "cells_differing_from_frozen": [
               {"seed": k[0], "tau": k[1], "utility_frozen": R[k]["utility"], "utility_full_rerun": F[k]["utility"],
                "utility_unpatched_rerun": U[k]["utility"],
                "prob_violations_frozen": sum(p["prob"][j]["viol"] for p in R[k]["per_episode"] for j in p["prob"]),
                "prob_violations_rerun": sum(p["prob"][j]["viol"] for p in F[k]["per_episode"] for j in p["prob"])}
               for k in diff]}
    res["M0prime_holds"] = res["full_rerun_equals_unpatched_rerun"] == len(keys)
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
