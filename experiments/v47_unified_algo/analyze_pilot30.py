"""Aggregate pre-registered 30-seed V38 pilot and compute paired CIs."""
from __future__ import annotations

import csv
import json
import math
from fractions import Fraction as F
from pathlib import Path

try:
    from scipy.stats import t as tdist
except Exception:
    tdist = None

HERE = Path(__file__).resolve().parent
DIR = HERE / "results" / "pilot30"
METHODS = ["Local Greedy", "Local H2", "Robust Local H2", "Matched GP-Full", "Centralized H2"]


def frac(s):
    return F(str(s)) if s is not None else F(0)


def mean_ci(vals):
    n = len(vals)
    if n == 0:
        return None
    m = sum(vals, F(0)) / n
    if n < 2:
        return {"n": n, "mean": str(m), "mean_float": float(m), "ci95": [float(m), float(m)]}
    var = sum(((x - m) ** 2 for x in vals), F(0)) / (n - 1)
    sd = math.sqrt(float(var))
    if tdist is not None:
        crit = float(tdist.ppf(0.975, n - 1))
    else:
        crit = 1.96
    half = crit * sd / math.sqrt(n)
    return {"n": n, "mean": str(m), "mean_float": float(m),
            "sd_float": sd, "ci95_low": float(m) - half, "ci95_high": float(m) + half}


def main():
    rows = []
    for p in sorted(DIR.glob("seed_*.json")):
        d = json.loads(p.read_text())
        seed = d["seed"]
        for m in METHODS:
            r = d["runs"].get(m, {})
            if "error" in r or not r:
                rows.append({"seed": seed, "method": m, "error": r.get("error", "missing")})
                continue
            ca = r.get("candidate_audit", {})
            rows.append({
                "seed": seed, "method": m,
                "U": frac(r["U_mean_immediate"]),
                "R": frac(r["rate_full_R"]), "D": frac(r["rate_degrade_D"]),
                "X": frac(r["rate_refuse_X"]),
                "cap_ref": frac(r["cap_max_excess"]), "pvr_ref": frac(r["pvr"]),
                "km2_ref": frac(r["km2_viol_mass"]),
                "cand_cap": frac(ca.get("cap_max_excess", 0)),
                "cand_pvr": frac(ca.get("p_viol_mass", 0)),
                "cand_km2": frac(ca.get("km2_mass", 0)),
                "out_cap": frac(ca.get("out_of_set_cap_max_excess", 0)),
                "out_pvr": frac(ca.get("out_of_set_p_viol_mass", 0)),
                "cpu_s": float(r.get("cpu_s", 0)), "wall_s": float(r.get("wall_s", 0)),
                "n_lp": int(r.get("n_lp", 0)), "lp_max_cols": int(r.get("lp_max_cols", 0)),
                "lp_max_rows": int(r.get("lp_max_rows", 0)),
                "planner_evals": int(r.get("planner_evals", 0)),
                "nodes": int(r.get("nodes_final", 0)),
                "n_decisions": int(r.get("n_decisions", 0)),
                "n_exact_fallback": int(r.get("n_exact_fallback", 0)),
                "worlds": d["worlds"], "H": d["H"],
                "n_multi_option_requests": d.get("n_multi_option_requests"),
                "n_multi_role_requests": d.get("n_multi_role_requests"),
            })
    # paired deltas
    by_seed = {}
    for r in rows:
        by_seed.setdefault(r["seed"], {})[r["method"]] = r
    paired_rows = []
    for seed, ms in sorted(by_seed.items()):
        if any((m not in ms) or (isinstance(ms[m], dict) and "error" in ms[m]) for m in METHODS):
            paired_rows.append({"seed": seed, "error": True,
                                "missing": [m for m in METHODS if m not in ms or (isinstance(ms[m], dict) and "error" in ms[m])]})
            continue
        u = {m: ms[m]["U"] for m in METHODS}
        def mk(name, a, b):
            return {"seed": seed, "delta": str(u[a] - u[b]), "delta_float": float(u[a] - u[b]),
                    "from": a, "to": b, "a": str(u[a]), "b": str(u[b])}
        paired_rows.append({
            "seed": seed, "error": False,
            "U": {m: str(u[m]) for m in METHODS},
            "plan_gain": mk("plan_gain", "Local H2", "Local Greedy"),
            "robust_cost": mk("robust_cost", "Robust Local H2", "Local H2"),
            "plan_plus_robust": mk("plan_plus_robust", "Robust Local H2", "Local Greedy"),
            "gp_full_vs_robust_cg": mk("gp_full_vs_robust_cg", "Matched GP-Full", "Robust Local H2"),
            "central_vs_local_h2": mk("central_vs_local_h2", "Centralized H2", "Local H2"),
            "answer_rate": {m: str(ms[m]["R"]) for m in METHODS},
            "candidate_cap": {m: str(ms[m]["cand_cap"]) for m in METHODS},
            "candidate_pvr": {m: str(ms[m]["cand_pvr"]) for m in METHODS},
            "out_of_set_cap": {m: str(ms[m]["out_cap"]) for m in METHODS},
            "cpu_s": {m: ms[m]["cpu_s"] for m in METHODS},
            "n_lp": {m: ms[m]["n_lp"] for m in METHODS},
            "lp_max_cols": {m: ms[m]["lp_max_cols"] for m in METHODS},
            "lp_max_rows": {m: ms[m]["lp_max_rows"] for m in METHODS},
            "planner_evals": {m: ms[m]["planner_evals"] for m in METHODS},
            "nodes": {m: ms[m]["nodes"] for m in METHODS},
            "n_decisions": {m: ms[m]["n_decisions"] for m in METHODS},
        })
    good = [r for r in paired_rows if not r["error"]]
    summary = {"n_seeds": len(paired_rows), "n_paired_valid": len(good),
               "n_error": sum(1 for r in paired_rows if r["error"]),
               "methods": METHODS}
    for key in ["plan_gain", "robust_cost", "plan_plus_robust", "gp_full_vs_robust_cg", "central_vs_local_h2"]:
        vals = [frac(r[key]["delta"]) for r in good]
        pos = sum(1 for v in vals if v > 0)
        neg = sum(1 for v in vals if v < 0)
        zero = sum(1 for v in vals if v == 0)
        summary[key] = {**mean_ci(vals), "positive": pos, "negative": neg, "zero": zero,
                        "max": str(max(vals)) if vals else None,
                        "min": str(min(vals)) if vals else None}
    for m in METHODS:
        # means across seeds
        vals = [frac(r["U"][m]) for r in good]
        ans = [frac(r["answer_rate"][m]) for r in good]
        cpu = [r["cpu_s"][m] for r in good]
        cols = [r["lp_max_cols"][m] for r in good]
        rows_ = [r["lp_max_rows"][m] for r in good]
        nlp = [r["n_lp"][m] for r in good]
        evals = [r["planner_evals"][m] for r in good]
        cand_cap = [frac(r["candidate_cap"][m]) for r in good]
        cand_pvr = [frac(r["candidate_pvr"][m]) for r in good]
        out_cap = [frac(r["out_of_set_cap"][m]) for r in good]
        summary[m] = {
            "U_mean": str(sum(vals, F(0)) / len(vals)) if vals else None,
            "U_mean_float": float(sum(vals, F(0)) / len(vals)) if vals else None,
            "answer_rate_mean": float(sum(ans, F(0)) / len(ans)) if ans else None,
            "candidate_cap_max": str(max(cand_cap)) if cand_cap else None,
            "candidate_cap_n_violating_seeds": sum(1 for v in cand_cap if v > 0),
            "candidate_pvr_n_violating_seeds": sum(1 for v in cand_pvr if v > 0),
            "out_of_set_cap_max": str(max(out_cap)) if out_cap else None,
            "cpu_mean_s": sum(cpu) / len(cpu) if cpu else None,
            "cpu_median_s": sorted(cpu)[len(cpu) // 2] if cpu else None,
            "lp_max_cols_max": max(cols) if cols else None,
            "lp_max_rows_max": max(rows_) if rows_ else None,
            "n_lp_mean": sum(nlp) / len(nlp) if nlp else None,
            "planner_evals_mean": sum(evals) / len(evals) if evals else None,
            "planner_evals_total": sum(evals),
        }
    summary["per_seed"] = paired_rows
    (HERE / "results" / "pilot30_summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))
    # csv per seed/method
    fields = ["seed", "method", "U", "R", "D", "X", "cap_ref", "pvr_ref", "km2_ref",
              "cand_cap", "cand_pvr", "cand_km2", "out_cap", "out_pvr", "cpu_s", "n_lp",
              "lp_max_cols", "lp_max_rows", "planner_evals", "nodes", "n_decisions"]
    with (HERE / "results" / "pilot30_rows.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            if "error" not in r:
                w.writerow({k: str(r[k]) if isinstance(r.get(k), F) else r.get(k) for k in fields})
    print(json.dumps({k: v for k, v in summary.items() if k != "per_seed"}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
