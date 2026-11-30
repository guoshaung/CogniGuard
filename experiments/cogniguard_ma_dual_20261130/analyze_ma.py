"""Analysis of the multi-principal dual-semantics run (frozen with PREREG_MA.md). Usage: analyze_ma.py {dry|main}."""
from __future__ import annotations

import gzip
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
MAIN = ("IMMEDIATE", "MINLEAK", "OPD_UNI", "OPD_COMB", "OPD_PROB", "MPC2")
CONTROLS = ("MD_IMM", "I_ONLY_IMM", "NO_COMB_IMM")
B, BSEED = 5000, 20261129


def cluster_ci(rows, f):
    """rows: list of (seed, value); point = mean over rows; bootstrap resamples seeds (all their tau rows)."""
    by = defaultdict(list)
    for s, v in rows:
        by[s].append(v)
    seeds = sorted(by)
    sums = np.array([sum(by[s]) for s in seeds])
    cnts = np.array([len(by[s]) for s in seeds])
    rng = np.random.default_rng(BSEED)
    idx = rng.integers(0, len(seeds), size=(B, len(seeds)))
    boots = sums[idx].sum(1) / cnts[idx].sum(1)
    return float(sums.sum() / cnts.sum()), float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))


def pct(a, q):
    return float(np.percentile(a, q)) if len(a) else None


def main(stage):
    rows = json.load(gzip.open(HERE / "results" / f"ma_{stage}_raw.json.gz", "rt"))
    errors = [r for r in rows if "error" in r]
    rows = [r for r in rows if "error" not in r]
    out = {"stage": stage, "instances": len(rows), "errors": [{"seed": r["seed"], "error": r["error"]} for r in errors],
           "instance_tau": sum(len(r["res"]) for r in rows)}

    # ---------------- safety (every view, every branch, every world)
    safety = {}
    for arm in MAIN + CONTROLS:
        per_view = defaultdict(lambda: {"branches": 0, "viol": 0, "max_excess": -1.0, "p_viol_true_sum": 0.0,
                                        "episodes": 0, "fixed_tau_breaches": 0, "max_over_initial": -1.0})
        comb = {"nodes": 0, "viol": 0, "p_viol_true_sum": 0.0, "episodes": 0}
        fails = []
        for r in rows:
            for tau, a in r["res"].items():
                for e, p in enumerate(a[arm]["per_episode"]):
                    for v, s in p["audit"].items():
                        d = per_view[v]
                        d["branches"] += s["branches"]
                        d["viol"] += s["viol"]
                        d["max_excess"] = max(d["max_excess"], s["max_excess"])
                        d["p_viol_true_sum"] += s["p_viol_true"]
                        d["episodes"] += 1
                        d["fixed_tau_breaches"] += s["fixed_tau_breaches"]
                        d["max_over_initial"] = max(d["max_over_initial"], s["max_over_initial"])
                        if s["viol"] and len(fails) < 20:
                            fails.append({"seed": r["seed"], "structure": r["name"], "tau": tau, "episode": e,
                                          "view": v, "viol_branches": s["viol"], "max_excess": s["max_excess"]})
                    comb["nodes"] += p["comb"]["nodes"]
                    comb["viol"] += p["comb"]["viol"]
                    comb["p_viol_true_sum"] += p["comb"]["p_viol_true"]
                    comb["episodes"] += 1
        pv = {v: {"branches": d["branches"], "viol_branches": d["viol"],
                  "viol_rate_branches": d["viol"] / max(1, d["branches"]),
                  "viol_prob_under_true_world_mean": d["p_viol_true_sum"] / max(1, d["episodes"]),
                  "max_excess": d["max_excess"], "fixed_tau_breaches": d["fixed_tau_breaches"],
                  "max_V_minus_max(tau,V0)": d["max_over_initial"]} for v, d in sorted(per_view.items())}
        safety[arm] = {"per_view": pv,
                       "prob_viol_branches": sum(d["viol_branches"] for d in pv.values()),
                       "comb": {"nodes": comb["nodes"], "viol_nodes": comb["viol"],
                                "viol_prob_under_true_world_mean": comb["p_viol_true_sum"] / max(1, comb["episodes"])},
                       "failure_examples": fails}
    out["safety"] = safety
    main_safe = all(safety[a]["prob_viol_branches"] == 0 and safety[a]["comb"]["viol_nodes"] == 0 for a in MAIN)
    out["H0_safety_all_main_arms"] = main_safe

    # ---------------- initial thresholds (same for all arms; take IMMEDIATE, episode 0)
    init = defaultdict(lambda: {"cells": 0, "above": 0, "true_above": 0, "n": 0})
    for r in rows:
        for tau, a in r["res"].items():
            for v, s in a["IMMEDIATE"]["per_episode"][0]["audit"].items():
                d = init[v]
                d["cells"] += s["init_cells"]
                d["above"] += s["init_above_tau"]
                d["true_above"] += s["true_init_above_tau"]
                d["n"] += 1
    out["initial_thresholds"] = {v: {"cells": d["cells"], "cells_above_tau": d["above"],
                                     "share_above_tau": d["above"] / max(1, d["cells"]),
                                     "true_cell_above_tau": d["true_above"]} for v, d in sorted(init.items())}

    # ---------------- binding (IMMEDIATE; info sets reachable under the true world, and all info sets)
    bind = defaultdict(float)
    for r in rows:
        for tau, a in r["res"].items():
            for k, v in a["IMMEDIATE"]["stats"].items():
                if isinstance(v, (int, float)):
                    bind[k] += v
    out["binding"] = {
        "true_reachable": {k: bind[k + "_true"] / max(1, bind["decisions_true"])
                           for k in ("comb_binds", "prob_binds", "coal_comb_binds", "coal_prob_binds")},
        "all_info_sets": {k: bind[k] / max(1, bind["decisions"])
                          for k in ("comb_binds", "prob_binds", "coal_comb_binds", "coal_prob_binds")},
        "decisions_true": bind["decisions_true"], "decisions_all": bind["decisions"]}

    # ---------------- utility (exact expectation under the true world, mean of 12 sequences)
    util = {arm: {} for arm in MAIN + CONTROLS}
    for r in rows:
        for tau, a in r["res"].items():
            for arm in MAIN + CONTROLS:
                util[arm][(r["seed"], tau)] = a[arm]["utility"]
    keys = sorted(util["IMMEDIATE"])
    out["utility_mean"] = {arm: cluster_ci([(s, util[arm][(s, t)]) for s, t in keys], None) for arm in MAIN + CONTROLS}
    diffs = {}
    if main_safe:
        for arm in MAIN:
            if arm == "OPD_UNI":
                continue
            d = [(s, util["OPD_UNI"][(s, t)] - util[arm][(s, t)]) for s, t in keys]
            m, lo, hi = cluster_ci(d, None)
            vals = np.array([v for _, v in d])
            diffs[arm] = {"mean": m, "ci95": [lo, hi], "wins": int((vals > 1e-9).sum()), "losses": int((vals < -1e-9).sum()),
                          "ties": int((np.abs(vals) <= 1e-9).sum())}
        b = out["binding"]["true_reachable"]
        undecidable = b["comb_binds"] < 0.01 or b["prob_binds"] < 0.01
        out["judgments"] = {
            "H1_OPD_UNI_gt_IMMEDIATE": diffs["IMMEDIATE"]["ci95"][0] > 0,
            "H2_OPD_UNI_gt_MINLEAK": diffs["MINLEAK"]["ci95"][0] > 0,
            "H3_OPD_UNI_gt_both_ablations": ("undecidable" if undecidable else
                                              diffs["OPD_COMB"]["ci95"][0] > 0 and diffs["OPD_PROB"]["ci95"][0] > 0),
            "H3_parts": {"vs_OPD_COMB": diffs["OPD_COMB"]["ci95"][0] > 0, "vs_OPD_PROB": diffs["OPD_PROB"]["ci95"][0] > 0},
        }
        by = defaultdict(list)
        names = {r["seed"]: r["name"] for r in rows}
        for s, t in keys:
            by[names[s]].append(util["OPD_UNI"][(s, t)] - util["MPC2"][(s, t)])
        out["H4_vs_MPC2_by_structure"] = {k: {"n": len(v), "mean": float(np.mean(v)), "median": float(np.median(v))}
                                          for k, v in sorted(by.items())}
    else:
        out["judgments"] = "STOPPED: safety violation in a main arm; utility comparison not performed (prereg §5)"
    out["diffs_OPD_UNI_minus"] = diffs

    # ---------------- cost
    cost = {}
    for arm in MAIN + CONTROLS:
        tot = defaultdict(float)
        for r in rows:
            for tau, a in r["res"].items():
                for k, v in a[arm]["stats"].items():
                    if isinstance(v, (int, float)):
                        tot[k] += v
        n = max(1, tot["n_decisions_all"])
        cost[arm] = {"decisions_all_info_sets": tot["n_decisions_all"], "ms_per_decision": tot["decide_ms"] / n,
                     "lp_solves_per_decision": tot["lp_solves"] / n, "lp_requests_per_decision": tot["lp_requests"] / n,
                     "rows_per_lp_solve": tot["lp_rows"] / max(1, tot["lp_solves"]),
                     "sim_evals_per_decision": tot["sim_evals"] / n, "wall_s_total": tot["wall_ms"] / 1e3}
    out["cost"] = cost

    # ---------------- hidden states per (decision, coalition)
    hid = {}
    for arm in MAIN:
        allv, truev = [], []
        for r in rows:
            for tau, a in r["res"].items():
                for p in a[arm]["per_episode"]:
                    for h in p["hidden"]:
                        for v in h["h"].values():
                            allv.append(v)
                            if h["true"]:
                                truev.append(v)
        hid[arm] = {sel: {"n": len(x), "mean": float(np.mean(x)) if x else None, "median": pct(x, 50),
                          "p95": pct(x, 95), "max": int(max(x)) if x else None}
                    for sel, x in (("all_info_sets", allv), ("true_reachable", truev))}
    out["hidden_states"] = hid
    out["tree_nodes_final_max"] = max(max(p["tree_nodes"][-1] for p in a["IMMEDIATE"]["per_episode"])
                                      for r in rows for a in r["res"].values())
    (HERE / "results" / f"analysis_{stage}.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    print(json.dumps({k: out[k] for k in ("instances", "instance_tau", "H0_safety_all_main_arms", "judgments",
                                          "diffs_OPD_UNI_minus", "binding")}, indent=1, default=str))


if __name__ == "__main__":
    main(sys.argv[1])
