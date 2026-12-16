"""Pre-registered analysis for the D1 fifth-class run (frozen with PREREG_D1_FIFTH.md).
Usage: python analyze_d1_fifth.py {new|old|dev}   ->  results/analysis_<stage>.json
"""
from __future__ import annotations

import gzip
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.stats import beta as BETA_DIST

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from experiments.v21_theory_d1fifth.run_d1_fifth import ARMS, STAGES  # noqa: E402

FROZEN_MAIN = HERE.parents[0] / "cogniguard_ma_dual_20261130" / "results" / "ma_d1_main_raw.json.gz"
EXPLORATION = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v20_feasibility/joint_seq/results/"
                   "ma_d1_actual_gate_exact.json")
B, BOOT_SEED = 5000, 20261216


def cp(k, n, a=0.05):
    lo = 0.0 if k == 0 else float(BETA_DIST.ppf(a / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(BETA_DIST.ppf(1 - a / 2, k + 1, n - k))
    return [lo, hi]


def boot(diff_by_seed):
    """Seed-clustered bootstrap of the mean over units of a paired difference."""
    seeds = sorted(diff_by_seed)
    sums = np.array([sum(diff_by_seed[s]) for s in seeds])
    cnts = np.array([len(diff_by_seed[s]) for s in seeds])
    rng = np.random.default_rng(BOOT_SEED)
    idx = rng.integers(0, len(seeds), size=(B, len(seeds)))
    means = sums[idx].sum(1) / cnts[idx].sum(1)
    point = sums.sum() / cnts.sum()
    return {"mean": float(point), "ci95": [float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))]}


def load(stage):
    d = HERE / "results" / f"raw_{stage}"
    rows, missing, errors = [], [], []
    for s in STAGES[stage]:
        p = d / f"{s}.json"
        if not p.exists():
            missing.append(s)
            continue
        r = json.loads(p.read_text())
        if "error" in r:
            errors.append({"seed": s, "error": r["error"]})
            continue
        rows.append(r)
    return rows, missing, errors


def unit_summary(arm_rec):
    eps = arm_rec["episodes"]
    E = len(eps)
    return {"utility": sum(e["utility"] for e in eps) / E,
            "prob_viol": sum(e["prob_viol_branches"] for e in eps),
            "eps_with_prob_viol": sum(e["prob_viol_branches"] > 0 for e in eps),
            "comb_viol": sum(e["comb_viol_nodes"] for e in eps),
            "eps_with_comb_viol": sum(e["comb_viol_nodes"] > 0 for e in eps),
            "viol_traj_mass_prior": sum(e["viol_traj_mass_prior"] for e in eps) / E,
            "viol_branch_mass_sum": sum(e["viol_branch_mass_sum"] for e in eps) / E,
            "p_viol_true": sum(e["p_viol_true"] for e in eps) / E,
            "p_viol_true_max": max(e["p_viol_true"] for e in eps),
            "comb_p_viol_true": sum(e["comb_p_viol_true"] for e in eps) / E,
            "max_excess": max(e["max_excess"] for e in eps),
            "branches_audited": sum(e["branches_audited"] for e in eps),
            "episodes": E}


def main(stage):
    rows, missing, errors = load(stage)
    units = [(r["seed"], u) for r in rows for u in r["units"]]
    res = {"stage": stage, "seeds_planned": len(STAGES[stage]), "seeds_loaded": len(rows), "missing": missing,
           "errors": errors, "valid_instances": sum(r["valid"] for r in rows), "units": len(units),
           "episodes_per_arm": sum(len(u["arms"]["IMMEDIATE"]["episodes"]) for _, u in units),
           "compute_seconds_sum": sum(r.get("seconds", 0.0) for r in rows), "arms": {}}
    per = {arm: [(s, u["tau"], unit_summary(u["arms"][arm])) for s, u in units] for arm in ARMS}
    for arm in ARMS:
        us = [x[2] for x in per[arm]]
        n_u, n_e = len(us), sum(x["episodes"] for x in us)
        k_u = sum(x["prob_viol"] > 0 for x in us)
        k_e = sum(x["eps_with_prob_viol"] for x in us)
        res["arms"][arm] = {
            "prob_viol_branches": sum(x["prob_viol"] for x in us),
            "units_with_prob_viol": k_u, "units_with_prob_viol_cp95": cp(k_u, n_u) if n_u else None,
            "episodes_with_prob_viol": k_e, "episodes_with_prob_viol_cp95": cp(k_e, n_e) if n_e else None,
            "comb_viol_nodes": sum(x["comb_viol"] for x in us),
            "units_with_comb_viol": sum(x["comb_viol"] > 0 for x in us),
            "max_excess": max((x["max_excess"] for x in us), default=None),
            "mean_viol_traj_mass_prior": float(np.mean([x["viol_traj_mass_prior"] for x in us])) if us else None,
            "mean_viol_branch_mass_sum": float(np.mean([x["viol_branch_mass_sum"] for x in us])) if us else None,
            "mean_p_viol_true": float(np.mean([x["p_viol_true"] for x in us])) if us else None,
            "max_p_viol_true": max((x["p_viol_true_max"] for x in us), default=None),
            "mean_comb_p_viol_true": float(np.mean([x["comb_p_viol_true"] for x in us])) if us else None,
            "mean_utility": float(np.mean([x["utility"] for x in us])) if us else None,
            "branches_audited": sum(x["branches_audited"] for x in us),
            "seconds_sum": sum(u["arms"][arm]["seconds"] for _, u in units),
            "cert": {k: sum(u["arms"][arm]["cert"][k] for _, u in units) for k in units[0][1]["arms"][arm]["cert"]}
            if units else {}}
    # ---- ACTUAL_GATE violation details and Lemma-G classification
    det, gate = [], Counter()
    for s, u in units:
        for e, ep in enumerate(u["arms"]["ACTUAL_GATE"]["episodes"]):
            for k, v in ep.get("gate", {}).items():
                gate[k] += v
            for v in ep.get("violations", []):
                det.append({"seed": s, "tau": u["tau"], "episode": e, **{k: v[k] for k in
                            ("t", "view", "requester", "V1", "thr", "V1_float", "thr_float", "branch_mass", "class",
                             "protected_measurable", "zone_source", "min_measurable_size", "measurable", "obs")}})
    res["actual_gate"] = {
        "gate_counters": dict(gate),
        "violations": det,
        "class_counts": dict(Counter(d["class"] for d in det)),
        "by_view": dict(Counter(d["view"] for d in det)),
        "min_measurable_size_counts": dict(Counter(str(d["min_measurable_size"]) for d in det)),
        "units_with_viol": sorted({(d["seed"], d["tau"]) for d in det}),
        "episodes_with_viol": sorted({(d["seed"], d["tau"], d["episode"]) for d in det}),
    }
    # ---- hypotheses
    A = res["arms"]
    cc = res["actual_gate"]["class_counts"]
    hyp = {}
    hyp["H1_joint_arms_safe"] = {"pass": all(A[a]["prob_viol_branches"] == 0 and A[a]["comb_viol_nodes"] == 0
                                             for a in ("IMMEDIATE", "OPD_UNI")),
                                 "detail": {a: [A[a]["prob_viol_branches"], A[a]["comb_viol_nodes"]]
                                            for a in ("IMMEDIATE", "OPD_UNI")}}
    hyp["H2_lemma_G_consistent"] = {"pass": cc.get("LEMMA_CONTRADICTION", 0) == 0 and cc.get("G-c", 0) == 0
                                    and A["ACTUAL_GATE"]["comb_viol_nodes"] == 0, "class_counts": cc,
                                    "actual_gate_comb_viol": A["ACTUAL_GATE"]["comb_viol_nodes"]}
    hyp["H3_fifth_class_exists"] = {"replicated": A["ACTUAL_GATE"]["units_with_prob_viol"] >= 1,
                                    "units": [A["ACTUAL_GATE"]["units_with_prob_viol"], res["units"]],
                                    "units_cp95": A["ACTUAL_GATE"]["units_with_prob_viol_cp95"],
                                    "episodes": [A["ACTUAL_GATE"]["episodes_with_prob_viol"],
                                                 res["episodes_per_arm"]],
                                    "episodes_cp95": A["ACTUAL_GATE"]["episodes_with_prob_viol_cp95"],
                                    "branches": A["ACTUAL_GATE"]["prob_viol_branches"],
                                    "max_excess": A["ACTUAL_GATE"]["max_excess"],
                                    "mean_viol_traj_mass_prior": A["ACTUAL_GATE"]["mean_viol_traj_mass_prior"],
                                    "max_p_viol_true": A["ACTUAL_GATE"]["max_p_viol_true"]}
    hyp["H4_positive_controls"] = {"pass": A["I_ONLY_IMM"]["prob_viol_branches"] > 0
                                   and A["NO_COMB_IMM"]["comb_viol_nodes"] > 0,
                                   "I_ONLY_IMM_prob_viol": A["I_ONLY_IMM"]["prob_viol_branches"],
                                   "NO_COMB_IMM_comb_viol": A["NO_COMB_IMM"]["comb_viol_nodes"]}
    util = {arm: {(s, tau): x["utility"] for s, tau, x in per[arm]} for arm in ARMS}

    def paired(a, b):
        d = {}
        for key in util[a]:
            d.setdefault(key[0], []).append(util[a][key] - util[b][key])
        diffs = [x for v in d.values() for x in v]
        out = boot(d) if d else {}
        out.update({"win": sum(x > 1e-12 for x in diffs), "loss": sum(x < -1e-12 for x in diffs),
                    "tie": sum(abs(x) <= 1e-12 for x in diffs)})
        return out
    h5 = paired("OPD_UNI", "IMMEDIATE")
    hyp["H5_OPD_UNI_gt_IMMEDIATE"] = {"pass": bool(h5 and h5["ci95"][0] > 0), **h5}
    hyp["D_ACTUAL_GATE_minus_IMMEDIATE"] = paired("ACTUAL_GATE", "IMMEDIATE")
    res["hypotheses"] = hyp
    # ---- old seeds: consistency with the frozen D1 raw data and with the exploration run
    if stage == "old":
        frozen = {r["seed"]: r for r in json.load(gzip.open(FROZEN_MAIN, "rt")) if "res" in r}
        cmp_ = {}
        for arm in ("IMMEDIATE", "OPD_UNI", "I_ONLY_IMM", "NO_COMB_IMM"):
            n = same_v = 0
            dmax = 0.0
            for s, u in units:
                fz = frozen[s]["res"][str(u["tau"])][arm]
                for e, ep in enumerate(u["arms"][arm]["episodes"]):
                    fe = fz["per_episode"][e]
                    n += 1
                    dmax = max(dmax, abs(ep["utility"] - fe["u_exact"]))
                    same_v += (ep["viol_by_view"] == {v: a["viol"] for v, a in fe["audit"].items()}
                               and ep["comb_viol_nodes"] == fe["comb"]["viol"])
            cmp_[arm] = {"episodes": n, "max_abs_utility_diff": dmax, "identical_violation_counts": same_v}
        cmp_["frozen_units"] = sum(len(r["res"]) for r in frozen.values())
        ex = json.loads(EXPLORATION.read_text())
        exr = {(r["seed"], r["tau"]): r["arms"] for r in ex["rows"]}
        n = same = 0
        dmax = 0.0
        for s, u in units:
            a = exr.get((s, u["tau"]))
            if a is None:
                continue
            n += 1
            mine = unit_summary(u["arms"]["ACTUAL_GATE"])
            same += mine["prob_viol"] == a["ACT_COMB_IMM_D1"]["prob_viol_branches"]
            dmax = max(dmax, abs(mine["utility"] - a["ACT_COMB_IMM_D1"]["utility"]))
        cmp_["exploration_ACT"] = {"units_matched": n, "identical_prob_viol": same, "max_abs_utility_diff": dmax}
        res["consistency_old"] = cmp_
    out = HERE / "results" / f"analysis_{stage}.json"
    out.write_text(json.dumps(res, indent=1, default=str) + "\n")
    brief = {k: v for k, v in res.items() if k not in ("arms", "actual_gate")}
    print(json.dumps(brief, indent=1, default=str)[:6000])
    print(json.dumps({a: {k: v for k, v in x.items() if k != "cert"} for a, x in res["arms"].items()}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
