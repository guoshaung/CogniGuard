"""Pick rho*(eps) for Utility-matched CG-C from the independent calibration seeds (PROTOCOL_V43 §4).
Rule: per eps, seed-level means (tau averaged) of U_true; rho* = grid value minimising |mean U_UM(rho) - mean U_R|;
ties -> smaller rho.  Writes results/calib_rho.json."""
import json
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
d = HERE / "results" / "runs" / "calib"
rows = [json.loads(l) for w in range(4) if (d / f"units_w{w}.jsonl").exists() for l in open(d / f"units_w{w}.jsonl")]
excl = sorted(r["seed"] for r in rows if r.get("excluded"))
rows = [r for r in rows if not r.get("excluded")]
by = defaultdict(lambda: defaultdict(list))
for r in rows:
    by[r["eps"]][r["seed"]].append(r)
out = {"excluded_seeds": excl, "rho_star": {}, "detail": {}}
for e, seeds in sorted(by.items(), key=lambda kv: F(kv[0])):
    sm = [s for s in seeds.values() if len(s) == 2]
    uR = sum(sum(r["U_R"] for r in s) / 2 for s in sm) / len(sm)
    grid = sorted(sm[0][0]["U_UM"], key=F)
    uUM = {g: sum(sum(r["U_UM"][g] for r in s) / 2 for s in sm) / len(sm) for g in grid}
    best = min(grid, key=lambda g: (abs(uUM[g] - uR), F(g)))
    out["rho_star"][e] = best
    out["detail"][e] = {"n_seeds": len(sm), "U_R": uR, "U_UM": uUM, "gap_at_rho_star": uUM[best] - uR}
(HERE / "results" / "calib_rho.json").write_text(json.dumps(out, indent=1))
print(json.dumps({"rho_star": out["rho_star"], "gaps": {e: round(v["gap_at_rho_star"], 4) for e, v in out["detail"].items()},
                  "n": {e: v["n_seeds"] for e, v in out["detail"].items()}, "excluded": excl}, indent=1))
