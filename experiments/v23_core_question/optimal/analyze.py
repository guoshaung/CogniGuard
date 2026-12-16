"""Summaries of run_ds.py results -> results/ds_summary.json (printed as well)."""

from __future__ import annotations

import gzip
import json
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
RES = HERE / "results"
ARMS = ("IMMEDIATE", "OPD_UNI", "MPC2", "OPT_MENU", "OPD_COMB", "OPD_PROB", "MINLEAK")
EPS = 1e-6


def q(v):
    v = np.asarray(v, float)
    return {"mean": float(v.mean()), "median": float(np.median(v)), "p90": float(np.quantile(v, 0.9)),
            "max": float(v.max()), "min": float(v.min()), "frac_gt_1e-6": float((v > EPS).mean()), "n": int(len(v))}


def boot_ci(v, B=10000, seed=20261216):
    v = np.asarray(v, float)
    rng = np.random.default_rng(seed)
    m = rng.choice(v, size=(B, len(v))).mean(1)
    return [float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))]


def part_a():
    d = json.load(gzip.open(RES / "ds_partA.json.gz", "rt"))
    rows = [r for r in d["rows"] if "error" not in r]
    errs = [r for r in d["rows"] if "error" in r]
    out = {"units_selected": d["selected"], "units_ok": len(rows), "errors": len(errs)}
    frozen = {(r["seed"], float(t)): r["res"][t]["arms"]
              for r in json.load(gzip.open(HERE.parents[1] / "cogniguard_dual_20261129/results/dual_raw.json.gz", "rt"))
              for t in r["res"]}
    U, Ul, Uu, C, Cx, Fz, Pp, Pc, Unod = [], [], [], {a: [] for a in ARMS}, {a: [] for a in ARMS}, {a: [] for a in ARMS}, [], [], []
    seq_level = {"n": 0, "cert_found": 0, "cert_margin": Counter(), "max_ub_minus_lb": 0.0, "u_below_ctrl": 0,
                 "joint_lt_both_single": 0, "joint_lt_prob_only": 0, "joint_lt_comb_only": 0,
                 "nonref_joint": 0, "nonref_prob": 0, "nonref_mismatch_withD": 0,
                 "nonref_joint_noD": 0, "nonref_prob_noD": 0, "nonref_noD_prob_yes_joint_no": 0,
                 "pos_cond_mismatch": 0, "U_zero": 0, "noD_joint_lt_withD": 0}
    gaps_seq = {a: [] for a in ARMS}
    by_struct = {}
    for r in rows:
        ep = r["episodes"]
        ps = r["per_seq"]
        for k, v in ps.items():
            s = seq_level
            s["n"] += 1
            s["cert_found"] += v["U_lb"] is not None
            s["cert_margin"][v["cert_margin"]] += 1
            if v["U_lb_f"] is not None:
                s["max_ub_minus_lb"] = max(s["max_ub_minus_lb"], v["U_ub_f"] - v["U_lb_f"])
            u = v["U_ub_f"]
            for a in ARMS:
                gaps_seq[a].append(u - v["ctrl"][a]["bayes"])
                s["u_below_ctrl"] += u < v["ctrl"][a]["bayes"] - EPS
            pj, pc = v["U_prob_only"], v["U_comb_only"]
            s["joint_lt_both_single"] += u < min(pj, pc) - EPS
            s["viol_beta_lower_bound"] = s.get("viol_beta_lower_bound", 0) + (u < 0.5 * pj - EPS)
            s["viol_min_upper_bound"] = s.get("viol_min_upper_bound", 0) + (u > min(pj, pc) + EPS)
            s["joint_lt_prob_only"] += u < pj - EPS
            s["joint_lt_comb_only"] += u < pc - EPS
            s["nonref_joint"] += v["nonrefusal_joint"]
            s["nonref_prob"] += v["nonrefusal_prob_only"]
            s["nonref_mismatch_withD"] += v["nonrefusal_joint"] != v["nonrefusal_prob_only"]
            s["nonref_joint_noD"] += v["nonrefusal_joint_noD"]
            s["nonref_prob_noD"] += v["nonrefusal_prob_only_noD"]
            s["nonref_noD_prob_yes_joint_no"] += v["nonrefusal_prob_only_noD"] and not v["nonrefusal_joint_noD"]
            s["pos_cond_mismatch"] += v["pos_condition"] != (u > EPS)
            s["U_zero"] += u <= EPS
            s["noD_joint_lt_withD"] += (v["U_joint_noD"] or 0) < u - EPS
        # unit level: mean over the 12 frozen episodes (duplicates kept, as in the frozen analysis)
        U.append(np.mean([ps[e]["U_ub_f"] for e in ep]))
        Ul.append(np.mean([ps[e]["U_lb_f"] for e in ep]))
        Pp.append(np.mean([ps[e]["U_prob_only"] for e in ep]))
        Pc.append(np.mean([ps[e]["U_comb_only"] for e in ep]))
        Unod.append(np.mean([ps[e]["U_joint_noD"] or 0 for e in ep]))
        fr = frozen.get((r["seed"], float(r["tau"])), {})
        for a in ARMS:
            C[a].append(np.mean([ps[e]["ctrl"][a]["bayes"] for e in ep]))
            Cx[a].append(np.mean([ps[e]["ctrl"][a]["at_x"] for e in ep]))
            Fz[a].append(fr.get(a, {}).get("utility", np.nan))
        by_struct.setdefault(r["name"], []).append(len(U) - 1)
    U, Ul = np.array(U), np.array(Ul)
    seq_level["cert_margin"] = dict(seq_level["cert_margin"])
    out["sequence_level"] = seq_level
    out["unit_level_means"] = {"U*_joint_ub": float(U.mean()), "U*_joint_lb": float(Ul.mean()),
                               "U*_prob_only": float(np.mean(Pp)), "U*_comb_only": float(np.mean(Pc)),
                               "U*_joint_no_degrade": float(np.mean(Unod)),
                               **{a: float(np.mean(C[a])) for a in ARMS}}
    out["controller_at_x_exact_vs_frozen_sampled"] = {a: {"exact_at_x": float(np.mean(Cx[a])),
                                                          "frozen_sampled": float(np.nanmean(Fz[a]))} for a in ARMS}
    out["gap_unit"] = {a: {**q(U - np.array(C[a])), "ci95": boot_ci(U - np.array(C[a]))} for a in ARMS}
    out["gap_seq"] = {a: q(gaps_seq[a]) for a in ARMS}
    head = U - np.array(C["IMMEDIATE"])
    tot = head.sum()
    out["share_of_IMMEDIATE_to_U*_headroom_captured"] = {a: float((np.array(C[a]) - np.array(C["IMMEDIATE"])).sum() / tot)
                                                         if tot > 0 else None for a in ARMS}
    out["by_structure"] = {s: {"n": len(ix), "U*": float(U[ix].mean()),
                               **{a: float(np.mean(np.array(C[a])[ix])) for a in ("IMMEDIATE", "OPD_UNI", "MPC2", "OPT_MENU")}}
                           for s, ix in sorted(by_struct.items())}
    out["tau_split"] = {}
    for t in (0.34, 0.5):
        ix = [i for i, r in enumerate(rows) if float(r["tau"]) == t]
        out["tau_split"][str(t)] = {"n": len(ix), "U*": float(U[ix].mean()),
                                    **{a: float(np.mean(np.array(C[a])[ix])) for a in ("IMMEDIATE", "OPD_UNI", "MPC2", "OPT_MENU")}}
    # largest gaps (for the report)
    g = U - np.array(C["OPT_MENU"])
    top = np.argsort(-g)[:5]
    out["largest_gap_OPT_MENU"] = [{"seed": rows[i]["seed"], "tau": rows[i]["tau"], "name": rows[i]["name"],
                                    "U*": float(U[i]), "OPT_MENU": float(C["OPT_MENU"][i]),
                                    "IMMEDIATE": float(C["IMMEDIATE"][i])} for i in top]
    return out


def part_b(fname="ds_partB.json.gz", only=None):
    p = RES / fname
    if not p.exists():
        return None
    d = json.load(gzip.open(p, "rt"))
    rows = [r for r in d["rows"] if "error" not in r and (only is None or (r["seed"], r["tau"]) in only)]
    out = {"units_selected": d["selected"], "units_ok": len(rows), "errors": len(d["rows"]) - len(rows)}
    U = np.array([r["U_NA_ub"] for r in rows])
    Ul = np.array([r["U_NA_lb"] if r["U_NA_lb"] is not None else np.nan for r in rows])
    CL = np.array([r["U_clairvoyant"] for r in rows])
    out["cert_found"] = int(np.isfinite(Ul).sum())
    out["max_ub_minus_lb"] = float(np.nanmax(U - Ul))
    out["means"] = {"U*_clairvoyant": float(CL.mean()), "U*_NA": float(U.mean()),
                    "U*_NA_prob_only": float(np.mean([r["U_NA_prob_only"] for r in rows])),
                    "U*_NA_comb_only": float(np.mean([r["U_NA_comb_only"] for r in rows])),
                    **{a: float(np.mean([r["ctrl"][a]["bayes"] for r in rows])) for a in ARMS}}
    out["value_of_clairvoyance"] = q(CL - U)
    out["gap_NA"] = {a: {**q(U - np.array([r["ctrl"][a]["bayes"] for r in rows])),
                         "ci95": boot_ci(U - np.array([r["ctrl"][a]["bayes"] for r in rows]))} for a in ARMS}
    out["U_NA_below_ctrl"] = int(sum(U[i] < r["ctrl"][a]["bayes"] - EPS for i, r in enumerate(rows) for a in ARMS))
    return out


if __name__ == "__main__":
    out = {"partA_H5_fixed_sequence": part_a(), "partB_H2_non_anticipative": part_b()}
    if (RES / "ds_partC.json.gz").exists():
        out["partC_H3_non_anticipative"] = part_c = part_b("ds_partC.json.gz")
        cu = {(r["seed"], r["tau"]) for r in json.load(gzip.open(RES / "ds_partC.json.gz", "rt"))["rows"] if "error" not in r}
        out["partB_restricted_to_partC_units"] = part_b(only=cu)
    (RES / "ds_summary.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


def decomp_d():
    p = RES / "ds_decomp_d.json"
    if not p.exists():
        return None
    dd = {(r["part"], r["seed"], r["tau"]): r["fixed"] for r in json.loads(p.read_text())}
    out = {}
    A = [r for r in json.load(gzip.open(RES / "ds_partA.json.gz", "rt"))["rows"] if "error" not in r]
    fam, fix, ctl = [], [], {a: [] for a in ("IMMEDIATE", "OPD_UNI", "MPC2", "OPT_MENU")}
    below = 0
    for r in A:
        f = dd.get(("A", r["seed"], r["tau"]))
        ep = r["episodes"]
        fam.append(np.mean([r["per_seq"][e]["U_ub_f"] for e in ep]))
        fix.append(np.mean([(f[e] if f else r["per_seq"][e]["U_ub_f"]) for e in ep]))
        for a in ctl:
            ctl[a].append(np.mean([r["per_seq"][e]["ctrl"][a]["bayes"] for e in ep]))
        below += sum((f[e] if f else r["per_seq"][e]["U_ub_f"]) < r["per_seq"][e]["ctrl"]["OPT_MENU"]["bayes"] - EPS for e in ep)
    out["A"] = {"units_with_ge4_values": sum(1 for k in dd if k[0] == "A"), "U*_family": float(np.mean(fam)),
                "U*_fixed_coarse_map": float(np.mean(fix)), **{a: float(np.mean(v)) for a, v in ctl.items()},
                "episodes_fixedD_below_OPT_MENU": int(below)}
    B = [r for r in json.load(gzip.open(RES / "ds_partB.json.gz", "rt"))["rows"] if "error" not in r]
    fam = [r["U_NA_ub"] for r in B]
    fix = [(dd[("B", r["seed"], r["tau"])]["NA"] if ("B", r["seed"], r["tau"]) in dd else r["U_NA_ub"]) for r in B]
    out["B"] = {"units_with_ge4_values": sum(1 for k in dd if k[0] == "B"), "U*_NA_family": float(np.mean(fam)),
                "U*_NA_fixed_coarse_map": float(np.mean(fix)),
                **{a: float(np.mean([r["ctrl"][a]["bayes"] for r in B])) for a in ("IMMEDIATE", "OPD_UNI", "MPC2", "OPT_MENU")},
                "units_fixedD_below_OPT_MENU": int(sum(x < r["ctrl"]["OPT_MENU"]["bayes"] - EPS for x, r in zip(fix, B)))}
    return out


if __name__ == "__main__":
    s = json.loads((RES / "ds_summary.json").read_text())
    s["degrade_family_decomposition"] = decomp_d()
    (RES / "ds_summary.json").write_text(json.dumps(s, indent=1))
    print(json.dumps(s["degrade_family_decomposition"], indent=1))
