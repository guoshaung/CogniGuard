"""V42 first-stage paired experiments on 5 representative V29/V32/V38 snapshots.

No paid models, no changes to frozen experiments. All methods run on the same
snapshot, prior, candidates, protection thresholds and exact evaluation metrics.
"""
from __future__ import annotations

import csv
import json
import statistics
import time
from collections import defaultdict
from pathlib import Path

from experiments.v41_core_engine.engine.adapters import load_snapshot
from experiments.v42_joint_enhancement.engine_v42 import make_engine, run_method
from experiments.v42_joint_enhancement.metrics import evaluate_result, serialize

HERE = Path(__file__).resolve().parent
SNAP = HERE / "snapshots"
RESULTS = HERE / "results"
CASES = [
    ("v29/703000/3-4", "v29_703000_3-4.pkl"),
    ("v29/703001/3-4", "v29_703001_3-4.pkl"),
    ("v32/833000/3-4", "v32_833000_3-4.pkl"),
    ("v32/833001/3-4", "v32_833001_3-4.pkl"),
    ("v38/738000/3-4", "v38_738000_3-4.pkl"),
]
METHODS = [
    "Sep-Mix", "GP-C", "CG-C",
    "CG-X", "GP-C-X",
    "CG-L1", "CG-L2", "GP-C-L1", "GP-C-L2",
    "CG-XL1", "CG-XL2",
]


def menu_dominance_audit(inst, base_method="CG-C", cross_method="CG-X"):
    """Check at every CG-C-visited information set that cross menu top >= base menu top."""
    base_eng = make_engine(inst, base_method)
    base_res = base_eng.run()
    cross_eng = make_engine(inst, cross_method)
    rows = []
    for dec in base_res["decisions"]:
        t, key = dec["t"], dec["key"]
        r = inst.types[t][0]
        G = {}
        for (y, hist), w in base_res["trees"][t].items():
            if w and inst.view_key((r,), y, hist) == key:
                G[(y, hist)] = w
        bt = max(it[3] for it in base_eng.menu(G, t))
        xt = max(it[3] for it in cross_eng.menu(G, t))
        rows.append({"t": t, "mass": str(sum(G.values(), zero())), "base_top": str(bt),
                     "cross_top": str(xt), "gain": str(xt - bt), "ge": xt >= bt})
    strict = [r for r in rows if r["ge"] and r["gain"] != "0"]
    return {
        "n_states": len(rows),
        "all_cross_ge_base": all(r["ge"] for r in rows),
        "n_strict_gain": len(strict),
        "max_gain": max((max(bt_frac(r["gain"]) for r in rows), zero()), default=zero()),
        "rows": rows,
    }


def zero():
    from fractions import Fraction as F
    return F(0)


def bt_frac(s):
    from fractions import Fraction as F
    return F(s)


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    out = {"cases": {}, "methods": METHODS, "reps": 2}
    summary_rows = []
    for cname, fname in CASES:
        path = SNAP / fname
        if not path.exists():
            print("MISSING", path)
            continue
        print("=== CASE", cname, flush=True)
        inst = load_snapshot(path)
        dom = menu_dominance_audit(inst)
        out["cases"][cname] = {"snapshot": fname, "menu_dominance": dom, "runs": {}}
        print("  menu dominance:", {k: v for k, v in dom.items() if k != "rows"}, flush=True)
        for m in METHODS:
            walls, cpus, met = [], [], None
            err = None
            for rep in range(2):
                t0, c0 = time.time(), time.process_time()
                try:
                    res = run_method(inst, m)
                    wall, cpu = time.time() - t0, time.process_time() - c0
                    if met is None:
                        met = evaluate_result(inst, res)
                except Exception as e:  # keep negative/error results visible
                    err = f"{type(e).__name__}: {e}"
                    wall, cpu = time.time() - t0, time.process_time() - c0
                    break
                walls.append(wall)
                cpus.append(cpu)
            if err is not None:
                met = {"error": err}
            else:
                met["wall_s_min"] = round(min(walls), 4)
                met["wall_s_median"] = round(statistics.median(walls), 4)
                met["cpu_s_min"] = round(min(cpus), 4)
                met["cpu_s_median"] = round(statistics.median(cpus), 4)
            out["cases"][cname]["runs"][m] = serialize(met)
            row = {"instance": cname, "method": m}
            for k in ("U_mean_immediate", "U_total_cumulative", "incremental_vs_all_refusal_total",
                      "rate_full_R", "rate_degrade_D", "rate_refuse_X",
                      "asset_recovery_mass", "cap_max_excess", "asset_cap_viol_mass",
                      "km2_viol_mass", "pvr", "attribute_prior_guess",
                      "attribute_guess_max_post", "attribute_guess_bayes_max",
                      "nodes_final", "tree_size_sum", "n_decisions", "n_lp",
                      "lp_max_cols", "lp_max_rows", "n_exact_fallback",
                      "wall_s_min", "wall_s_median", "cpu_s_min", "cpu_s_median",
                      "look_candidates", "look_evals", "error"):
                row[k] = met.get(k, "")
            summary_rows.append(row)
            if err:
                print("  ", m, "ERROR", err, flush=True)
            else:
                print("  ", m, "U", met["U_mean_immediate"], "nodes", met["nodes_final"],
                      "lp", met["n_lp"], f"wall={met['wall_s_min']:.2f}s",
                      "cap", met["cap_max_excess"], "pvr", met["pvr"], flush=True)
        # write incrementally
        (RESULTS / "v42_results.json").write_text(json.dumps(serialize(out), indent=1, ensure_ascii=False))
    (RESULTS / "v42_results.json").write_text(json.dumps(serialize(out), indent=1, ensure_ascii=False))
    fields = ["instance", "method", "U_mean_immediate", "U_total_cumulative",
              "incremental_vs_all_refusal_total", "rate_full_R", "rate_degrade_D", "rate_refuse_X",
              "asset_recovery_mass", "cap_max_excess", "asset_cap_viol_mass", "km2_viol_mass",
              "pvr", "attribute_prior_guess", "attribute_guess_max_post", "attribute_guess_bayes_max",
              "nodes_final", "tree_size_sum", "n_decisions", "n_lp", "lp_max_cols", "lp_max_rows",
              "n_exact_fallback", "wall_s_min", "wall_s_median", "cpu_s_min", "cpu_s_median",
              "look_candidates", "look_evals", "error"]
    with (RESULTS / "v42_summary.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for r in summary_rows:
            w.writerow({k: r.get(k, "") for k in fields})
    print("wrote", RESULTS / "v42_results.json", RESULTS / "v42_summary.csv")


if __name__ == "__main__":
    main()
