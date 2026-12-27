"""V43-S: rho*(eps) for UM-CG-C at the NEW eps points (same rule as frozen V43 calib_rho.py):
per eps, seed-level (tau-averaged) means of U under pi_true; rho* = grid value minimising |U_UM(rho) - U_R|,
ties -> smaller rho.  Coverage flag: rho* on the grid edge (first or last value) = grid does not bracket the need.
Writes results/calib_rho_dense.json."""
import json
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
d = HERE / "results" / "runs" / "calib"
rows = [json.loads(l) for w in range(4) if (d / f"units_w{w}.jsonl").exists() for l in open(d / f"units_w{w}.jsonl")]
excl = sorted(r["seed"] for r in rows if r.get("excluded"))
rows = [r for r in rows if "U_R" in r]
by = defaultdict(lambda: defaultdict(list))
for r in rows:
    by[r["eps"]][r["seed"]].append(r)
out = {"excluded_seeds": excl, "rho_star": {}, "detail": {}, "edge_hits": []}
for e, seeds in sorted(by.items(), key=lambda kv: F(kv[0])):
    sm = [s for s in seeds.values() if len(s) == 2]
    uR = sum(sum(r["U_R"] for r in s) / 2 for s in sm) / len(sm)
    grid = sorted(sm[0][0]["U_UM"], key=F)
    uUM = {g: sum(sum(r["U_UM"][g] for r in s) / 2 for s in sm) / len(sm) for g in grid}
    best = min(grid, key=lambda g: (abs(uUM[g] - uR), F(g)))
    out["rho_star"][e] = best
    edge = best in (grid[0], grid[-1])
    if edge:
        out["edge_hits"].append(e)
    out["detail"][e] = {"n_seeds": len(sm), "U_R": uR, "U_UM": uUM, "gap_at_rho_star": uUM[best] - uR,
                        "grid_edge": edge}
(HERE / "results" / "calib_rho_dense.json").write_text(json.dumps(out, indent=1))
print(json.dumps({"rho_star": out["rho_star"], "edge_hits": out["edge_hits"],
                  "gaps": {e: round(v["gap_at_rho_star"], 4) for e, v in out["detail"].items()}}, indent=1))
