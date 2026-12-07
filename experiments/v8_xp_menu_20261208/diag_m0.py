"""Diagnostic for the M0 mismatch (post hoc, not in PREREG_XPMENU.md).

Runs the frozen X-P code (commit 5415afb) WITHOUT any patch on the given seeds on this machine and compares, per
(seed, tau), with (a) the frozen X-P raw result (produced on another machine) and (b) the FULL-menu rerun of the
menu-ablation runner on this machine.  If (b) agrees and (a) does not, the mismatch comes from the machine / solver
build, not from the runner.

    python3 diag_m0.py <worktree at 5415afb> <frozen xp_main_N3_raw.json.gz> <FULL rerun raw.json.gz> <out.json> <seed> ...
"""
import importlib
import json
import platform
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from summ_menu import cells, same  # noqa: E402


def main():
    wt, frozen, full, out = sys.argv[1:5]
    seeds = [int(s) for s in sys.argv[5:]]
    sys.path.insert(0, wt)
    XP = importlib.import_module("experiments.v7_gaps_20261206.xp.xp")
    import numpy
    import scipy
    ref, _ = cells(frozen)
    rer, _ = cells(full)
    rows = []
    for seed in seeds:
        row = json.loads(json.dumps(XP.run(seed, 3, ["CG_IMM"]), default=lambda o: o.item() if hasattr(o, "item") else str(o)))
        for tau, rt in ((row or {}).get("res") or {}).items():  # run() returns None for ineligible seeds
            k = (seed, tau)
            rows.append({"seed": seed, "tau": tau, "utility_unpatched_here": rt["CG_IMM"]["utility"],
                         "utility_frozen": ref[k]["utility"], "utility_full_rerun": rer[k]["utility"],
                         "unpatched_equals_frozen": same(ref[k], rt["CG_IMM"]),
                         "unpatched_equals_full_rerun": same(rer[k], rt["CG_IMM"]),
                         "full_rerun_equals_frozen": same(ref[k], rer[k])})
    res = {"versions": {"python": platform.python_version(), "numpy": numpy.__version__, "scipy": scipy.__version__,
                        "machine": platform.machine()},
           "cells": rows,
           "n_cells": len(rows),
           "unpatched_equals_full_rerun": sum(r["unpatched_equals_full_rerun"] for r in rows),
           "unpatched_equals_frozen": sum(r["unpatched_equals_frozen"] for r in rows)}
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "cells"}))
    for r in rows:
        if not r["full_rerun_equals_frozen"]:
            print(r)


if __name__ == "__main__":
    main()
