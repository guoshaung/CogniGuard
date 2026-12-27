"""First quick paired benchmark: new V41 certified engine on representative V29/V32/V38 snapshots."""
from __future__ import annotations

import json
import statistics
import time
from fractions import Fraction as F
from pathlib import Path

from experiments.v41_core_engine.engine.adapters import load_snapshot
from experiments.v41_core_engine.engine.engine import run_cg_c, run_gp_c

HERE = Path(__file__).resolve().parent
SNAP = HERE / "snapshots"


def one(path, fn, reps=3):
    rows = []
    for _ in range(reps):
        snap = load_snapshot(path)
        w0, c0 = time.time(), time.process_time()
        res = fn(snap, mode="certified")
        wall, cpu = time.time() - w0, time.process_time() - c0
        rows.append({
            "wall_s": round(wall, 3), "cpu_s": round(cpu, 3),
            "U_mean": str(res["U_mean"]), "U_total": str(res["U_total"]),
            "nodes": res["nodes"],
            "n_decisions": res["stats"]["n_decisions"], "n_lp": res["stats"]["n_lp"],
            "n_exact_fallback": res["stats"]["n_exact_fallback"],
            "levels": res["stats"]["levels"],
            "t_float_s": round(res["stats"]["t_float_s"], 4),
            "t_recon_s": round(res["stats"]["t_recon_s"], 4),
            "t_cert_s": round(res["stats"]["t_cert_s"], 4),
            "t_build_s": round(res["stats"]["t_build_s"], 4),
            "sol_gap_max": res["stats"]["sol_gap_max"],
            "safety": {k: (str(v) if isinstance(v, F) else v) for k, v in res["safety"].items()},
            "n_cert_fail": res["stats"]["n_cert_fail"],
            "n_recon_fail": res["stats"]["n_recon_fail"],
            "lp_max_cols": res["stats"]["lp_max_cols"],
            "lp_max_rows": res["stats"]["lp_max_rows"],
        })
    med = lambda k: statistics.median(r[k] for r in rows if k in r and isinstance(r[k], (int, float)))
    return {"path": str(path), "runs": rows,
            "median_wall_s": med("wall_s"), "median_cpu_s": med("cpu_s"),
            "min_wall_s": min(r["wall_s"] for r in rows),
            "min_cpu_s": min(r["cpu_s"] for r in rows)}


def main():
    cases = [
        ("v29_703000_3-4", SNAP / "v29_703000_3-4.pkl", run_cg_c),
        ("v32_833000_3-4", SNAP / "v32_833000_3-4.pkl", run_cg_c),
        ("v38_738000_3-4", SNAP / "v38_738000_3-4.pkl", run_cg_c),
        ("v38_738000_3-4_GP", SNAP / "v38_738000_3-4.pkl", run_gp_c),
    ]
    out = {}
    for name, p, fn in cases:
        if p.exists():
            out[name] = one(p, fn, reps=3 if "v38" in name else 5)
            print(name, out[name]["median_wall_s"], out[name]["median_cpu_s"],
                  out[name]["runs"][0]["U_mean"], out[name]["runs"][0]["nodes"], flush=True)
        else:
            print("missing snapshot", p)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "first_benchmark.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print("wrote", HERE / "results" / "first_benchmark.json")


if __name__ == "__main__":
    main()
