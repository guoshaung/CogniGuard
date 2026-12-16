"""Diagnostic: H = 1 (single step, non-anticipative). If U*_1 == IMMEDIATE_1, the per-step menu loses nothing
myopically (mixing options inside one channel does not help), so every H >= 2 gap is intertemporal.
Output: results/ds_h1.json"""
import json
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from experiments.v23_core_question.optimal import opt_core as O, run_ds as R

HERE = Path(__file__).parent


def job(u):
    seed, tau = u
    v = R.lp_value(seed, tau, H=1)
    vf = R.lp_value(seed, tau, H=1, fixed_d=True)
    M = O.Model(seed, tau)
    multi = sum(float(M.qn[ti]) for ti, opts in enumerate(M.types) if len(opts) > 1)
    c = O.controller_values(seed, tau, "IMMEDIATE", seq=None, H=1)[0]
    return {"seed": seed, "tau": tau, "U1": v, "U1_fixedD": vf, "IMMEDIATE1": float(c), "q_multi_option": multi}


if __name__ == "__main__":
    sizes = json.loads((HERE / "results/ds_sizes.json").read_text())["rows"]
    units = [(r["seed"], r["tau"]) for r in sizes if r["B_size"] <= R.CAP_B]
    with Pool(8) as p:
        rows = p.map(job, units)
    g = np.array([r["U1"] - r["IMMEDIATE1"] for r in rows])
    gf = np.array([r["U1_fixedD"] - r["IMMEDIATE1"] for r in rows])
    out = {"gap_fixedD_mean": float(gf.mean()), "n_gap_fixedD_gt_1e-6": int((gf > 1e-6).sum()),
           "n_gap_units_with_multi_option_tasks": int(sum((x > 1e-6) and r["q_multi_option"] > 0 for x, r in zip(g, rows))),
           "units": len(rows), "gap_mean": float(g.mean()), "gap_max": float(g.max()), "n_gap_gt_1e-6": int((g > 1e-6).sum()),
           "rows": rows}
    (HERE / "results/ds_h1.json").write_text(json.dumps(out))
    print({k: v for k, v in out.items() if k != "rows"})
