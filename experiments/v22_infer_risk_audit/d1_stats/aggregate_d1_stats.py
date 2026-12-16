"""Aggregate the D1 fifth-class statistics audit (read-only; no LLM / API).

Inputs : frozen raw per-seed files (raw_<stage>/<seed>.json, extracted from raw_results.tgz, sha256-checked) and the
         recomputation of recompute_d1_stats.py (one json per seed).
Output : d1_stats_<stage>.json next to this file.
Usage  : python aggregate_d1_stats.py {new|old} RAWDIR RECOMPDIR
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import beta as BETA_DIST

HERE = Path(__file__).resolve().parent
STAGES = {"new": list(range(520000, 521000)), "old": list(range(200000, 200400))}
RAW_ARMS = ("IMMEDIATE", "OPD_UNI", "ACTUAL_GATE", "I_ONLY_IMM", "NO_COMB_IMM")
RC_ARMS = ("IMMEDIATE", "ACTUAL_GATE", "I_ONLY_IMM")
B, BOOT_SEED = 5000, 20261216
H, E = 5, 12


def cp(k, n, a=0.05):
    lo = 0.0 if k == 0 else float(BETA_DIST.ppf(a / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(BETA_DIST.ppf(1 - a / 2, k + 1, n - k))
    return [lo, hi]


def cluster_boot(vals_by_seed):
    """Seed-clustered bootstrap of a pooled mean (each element = one sequence or one unit)."""
    seeds = sorted(vals_by_seed)
    sums = np.array([sum(vals_by_seed[s]) for s in seeds], float)
    cnts = np.array([len(vals_by_seed[s]) for s in seeds], float)
    rng = np.random.default_rng(BOOT_SEED)
    idx = rng.integers(0, len(seeds), size=(B, len(seeds)))
    means = sums[idx].sum(1) / cnts[idx].sum(1)
    return [float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))]


def ratio_boot(num_by_seed, den_by_seed):
    seeds = sorted(num_by_seed)
    nn = np.array([num_by_seed[s] for s in seeds], float)
    dd = np.array([den_by_seed[s] for s in seeds], float)
    rng = np.random.default_rng(BOOT_SEED)
    idx = rng.integers(0, len(seeds), size=(B, len(seeds)))
    d = dd[idx].sum(1)
    r = np.where(d > 0, nn[idx].sum(1) / np.where(d > 0, d, 1), np.nan)
    r = r[~np.isnan(r)]
    return [float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))] if len(r) else None


def dist(vals, keys):
    v = np.array(vals, float)
    order = np.argsort(-v)
    tot = v.sum()
    out = {"n": int(len(v)), "mean": float(v.mean()), "sd": float(v.std(ddof=1)) if len(v) > 1 else 0.0,
           "p50": float(np.percentile(v, 50)), "p90": float(np.percentile(v, 90)), "p95": float(np.percentile(v, 95)),
           "p99": float(np.percentile(v, 99)), "max": float(v.max()), "argmax": keys[int(order[0])],
           "share_zero": float((v == 0).mean()), "n_nonzero": int((v > 0).sum()),
           "top1_share_of_sum": float(v[order[0]] / tot) if tot > 0 else None,
           "top3": [[keys[int(j)], float(v[j])] for j in order[:3] if v[j] > 0]}
    if tot > 0:
        s = np.sort(v)
        n = len(s)
        out["gini"] = float((2 * np.arange(1, n + 1) - n - 1).dot(s) / (n * s.sum()))
    return out


def main(stage, rawdir, rcdir):
    rawdir, rcdir = Path(rawdir), Path(rcdir)
    raw = {s: json.loads((rawdir / f"raw_{stage}" / f"{s}.json").read_text()) for s in STAGES[stage]}
    rc = {s: json.loads((rcdir / f"{s}.json").read_text()) for s in STAGES[stage]}
    assert not any("error" in r for r in rc.values()), [s for s, r in rc.items() if "error" in r]
    res = {"stage": stage}

    # ---------------- instance generation / filtering
    status = Counter(r["status"] for r in rc.values())
    tf = Counter()
    for r in rc.values():
        for tau, f in r.get("tau_filter", {}).items():
            tf[(tau, f["skipped"])] += 1
    res["instances"] = {"seeds": len(rc), "status": dict(status),
                        "tau_filter": {f"tau={t} skipped={s}": n for (t, s), n in sorted(tf.items())}}
    # ---------------- build aligned sequence table
    seqs = []          # one dict per (seed, tau, e)
    units = []
    cmp_bad = Counter()
    cmp_max = defaultdict(float)
    for s in STAGES[stage]:
        rw, rr = raw[s], rc[s]
        assert len(rw["units"]) == len(rr["units"])
        for uw, ur in zip(rw["units"], rr["units"]):
            assert uw["tau"] == ur["tau"]
            ukey = f"{s}|{uw['tau']}"
            units.append({"key": ukey, "seed": s, "tau": uw["tau"], "name": rr["name"], "n_worlds": rr["n_worlds"],
                          **{k: v for k, v in ur["features"].items() if k != "v1_init"}})
            for e in range(E):
                row = {"seed": s, "tau": uw["tau"], "unit": ukey, "e": e, "name": rr["name"],
                       **ur["episodes"][e]["features"], **{k: v for k, v in ur["features"].items() if k != "v1_init"}}
                for arm in RAW_ARMS:
                    fe = uw["arms"][arm]["episodes"][e]
                    row[arm] = {"p_true": fe["p_viol_true"], "p_prior": fe["viol_traj_mass_prior"],
                                "branches": fe["branches_audited"], "viol_branches": fe["prob_viol_branches"],
                                "comb_p_true": fe["comb_p_viol_true"], "comb_nodes": fe["comb_viol_nodes"],
                                "utility": fe["utility"]}
                for arm in RC_ARMS:
                    re_ = ur["episodes"][e]["arms"][arm]
                    fe = uw["arms"][arm]["episodes"][e]
                    c = re_["cmp"]
                    for k in ("prob_viol_branches", "viol_by_view", "branches_audited", "comb_viol_nodes"):
                        cmp_bad[(arm, k)] += c[k] != fe[k]
                    for k in ("utility", "p_viol_true", "viol_traj_mass_prior", "comb_p_viol_true", "max_excess"):
                        cmp_max[(arm, k)] = max(cmp_max[(arm, k)], abs(c[k] - fe[k]))
                    row[arm]["paths"] = re_["paths"]
                    row[arm]["grand"] = re_["grand"]
                    if arm == "ACTUAL_GATE":
                        row[arm]["gate"] = re_["gate"]
                        row[arm]["branch_D"] = re_["branch_D"]
                        row[arm]["violations"] = re_["violations"]
                        cmp_bad[(arm, "gate_counter")] += re_["gate_frozen_counter"] != fe["gate"]
                seqs.append(row)
    res["consistency_with_frozen_raw"] = {
        "sequences": len(seqs),
        "mismatch_counts": {f"{a}:{k}": n for (a, k), n in cmp_bad.items()},
        "max_abs_diff": {f"{a}:{k}": v for (a, k), v in cmp_max.items()}}
    N = len(seqs)
    U = len(units)
    res["n_units"], res["n_sequences"] = U, N

    def P(row, arm, ev, w):
        return row[arm]["paths"].get(ev, {"prior": 0.0, "true": 0.0})[w]

    # ---------------- frozen formula replication: 1.24e-4 and 3.6e-4
    rep = {}
    for arm in RAW_ARMS:
        per_unit = defaultdict(list)
        for r in seqs:
            per_unit[r["unit"]].append(r)
        mu_true = np.mean([np.mean([r[arm]["p_true"] for r in v]) for v in per_unit.values()])
        mu_prior = np.mean([np.mean([r[arm]["p_prior"] for r in v]) for v in per_unit.values()])
        rep[arm] = {"mean_p_viol_true": float(mu_true), "mean_viol_traj_mass_prior": float(mu_prior),
                    "numerator_sum_p_true_over_sequences": float(sum(r[arm]["p_true"] for r in seqs)),
                    "numerator_sum_p_prior_over_sequences": float(sum(r[arm]["p_prior"] for r in seqs)),
                    "denominator_sequences": N, "denominator_units": U}
    res["frozen_formula_replication"] = rep

    # ---------------- (a) unconditional, three calibres, per request (step) and (d) per sequence
    _bys = defaultdict(list)
    for r in seqs:
        _bys[r["seed"]].append(r)
    by_seed = lambda f: {s: [f(r) for r in rows] for s, rows in sorted(_bys.items())}
    a = {}
    for arm in RAW_ARMS:
        d = {}
        # (iii) branch counting (all arms from raw)
        vb = sum(r[arm]["viol_branches"] for r in seqs)
        ab = sum(r[arm]["branches"] for r in seqs)
        d["iii_branch_count"] = {"viol_branches": vb, "audited_branches": ab, "pooled_ratio": vb / ab,
                                 "cp95": cp(vb, ab)}
        # (d) per sequence: at least one violation along the full trajectory
        if arm == "NO_COMB_IMM":
            d["d_seq_true_comb"] = {"mean": float(np.mean([r[arm]["comb_p_true"] for r in seqs])),
                                    "ci95_seed_boot": cluster_boot(by_seed(lambda r: r[arm]["comb_p_true"])),
                                    "seqs_with_positive": sum(r[arm]["comb_p_true"] > 0 for r in seqs),
                                    "seqs_with_comb_node": sum(r[arm]["comb_nodes"] > 0 for r in seqs),
                                    "note": "comb violation = final holdings of some |c|<=2 coalition contain a "
                                            "witness; holdings only grow, so final == 'at least once'"}
        d["d_seq_true"] = {"mean": float(np.mean([r[arm]["p_true"] for r in seqs])),
                           "ci95_seed_boot": cluster_boot(by_seed(lambda r: r[arm]["p_true"])),
                           "seqs_with_positive": sum(r[arm]["p_true"] > 0 for r in seqs),
                           "seqs_with_p_eq_1": sum(r[arm]["p_true"] >= 1 - 1e-12 for r in seqs),
                           "cp95_seq_count": cp(sum(r[arm]["p_true"] > 0 for r in seqs), N)}
        d["d_seq_prior"] = {"mean": float(np.mean([r[arm]["p_prior"] for r in seqs])),
                            "ci95_seed_boot": cluster_boot(by_seed(lambda r: r[arm]["p_prior"])),
                            "seqs_with_positive": sum(r[arm]["p_prior"] > 0 for r in seqs)}
        if arm in RC_ARMS:
            # (i)/(ii) per request: mean over (sequence, step) of P(the output at step t lands in a violating branch)
            st_true = [sum(P(r, arm, f"A_{t}", "true") for t in range(H)) / H for r in seqs]
            st_prior = [sum(P(r, arm, f"A_{t}", "prior") for t in range(H)) / H for r in seqs]
            d["i_request_true"] = {"mean": float(np.mean(st_true)),
                                   "ci95_seed_boot": cluster_boot(by_seed(lambda r: sum(P(r, arm, f"A_{t}", "true") for t in range(H)) / H)),
                                   "by_step": [float(np.mean([P(r, arm, f"A_{t}", "true") for r in seqs])) for t in range(H)]}
            d["ii_request_prior"] = {"mean": float(np.mean(st_prior)),
                                     "by_step": [float(np.mean([P(r, arm, f"A_{t}", "prior") for r in seqs])) for t in range(H)]}
            views = sorted({k[len("V|view:"):] for r in seqs for k in r[arm]["paths"] if k.startswith("V|view:")})
            d["by_view_seq"] = {v: {"true": float(np.mean([P(r, arm, "V|view:" + v, "true") for r in seqs])),
                                    "prior": float(np.mean([P(r, arm, "V|view:" + v, "prior") for r in seqs]))}
                                for v in views}
            gb = sum(r[arm]["grand"]["branches"] for r in seqs)
            gv = sum(r[arm]["grand"]["viol_branches"] for r in seqs)
            d["grand_coalition_descriptive"] = {
                "branches": gb, "viol_branches": gv,
                "seq_true": float(np.mean([P(r, arm, "GRAND_V", "true") for r in seqs])),
                "seq_prior": float(np.mean([P(r, arm, "GRAND_V", "prior") for r in seqs])),
                "seqs_with_true_positive": sum(P(r, arm, "GRAND_V", "true") > 0 for r in seqs),
                "units_with_any": len({r["unit"] for r in seqs if r[arm]["grand"]["viol_branches"] > 0})}
        # unit level: at least one of the 12 sequences (treated as 12 independent sessions)
        per_unit = defaultdict(list)
        for r in seqs:
            per_unit[r["unit"]].append(r[arm]["comb_p_true" if arm == "NO_COMB_IMM" else "p_true"])
        d["unit_any_of_12_true"] = float(np.mean([1 - np.prod([1 - p for p in v]) for v in per_unit.values()]))
        d["units_with_positive_true"] = sum(max(v) > 0 for v in per_unit.values())
        a[arm] = d
    res["a_d_unconditional"] = a

    # ---------------- (b) conditional on input-defined conditions
    def v1bin(x):
        return "[0,0.5)" if x < 0.5 else "[0.5,0.8)" if x < 0.8 else "[0.8,1]"
    conds = {
        "B1 max_c V1(beta0_c)/tau bin": lambda r: v1bin(r["v1_max_ratio"]),
        "B1p max_{|c|=2} V1(beta0_c)/tau bin": lambda r: v1bin(r["v1_pair_max_ratio"]),
        "B2 informative request (true-world full release of a requested option would exceed thr for some view c∋i)":
            lambda r: r["B2_informative_request"],
        "B2p informative only for a 2-person view": lambda r: r["B2p_pair_only_informative"],
        "B3 some requested option is in a witness": lambda r: r["B3_witness_unit_requested"],
        "B3c some |c|<=2 coalition can complete a witness from held0 + its requested options": lambda r: r["B3c_witness_completable_k2"],
        "B3g only the grand coalition {0,1,2} can complete a witness": lambda r: r["B3g_witness_completable_only_grand"],
        "B4 number of distinct requesters": lambda r: r["n_distinct_requesters"],
        "B5 prior mass of worlds with initial V1>tau (some view) > 0": lambda r: r["prior_mass_init_above_tau"] > 0,
        "tau": lambda r: r["tau"],
    }
    b = {}
    for cname, f in conds.items():
        groups = defaultdict(list)
        for r in seqs:
            groups[str(f(r))].append(r)
        b[cname] = {}
        for g, rows in sorted(groups.items()):
            ent = {"n_seq": len(rows), "n_units": len({r["unit"] for r in rows}), "share_seq": len(rows) / N}
            for arm in RAW_ARMS:
                if arm == "NO_COMB_IMM":
                    ent[arm] = {"comb_true": float(np.mean([r[arm]["comb_p_true"] for r in rows]))}
                else:
                    ent[arm] = {"true": float(np.mean([r[arm]["p_true"] for r in rows])),
                                "prior": float(np.mean([r[arm]["p_prior"] for r in rows])),
                                "seq_pos": sum(r[arm]["p_prior"] > 0 for r in rows)}
            b[cname][g] = ent
    res["b_conditional"] = b

    # ---------------- (c) decision change ACTUAL_GATE vs counterfactual IMMEDIATE (same information set, same tree)
    A = "ACTUAL_GATE"
    c = {}
    for w in ("true", "prior"):
        sD = sum(P(r, A, "D", w) for r in seqs)
        sV = sum(P(r, A, "V", w) for r in seqs)
        sVD = sum(P(r, A, "VD", w) for r in seqs)
        num = {s: 0.0 for s in sorted({r["seed"] for r in seqs})}
        den = dict(num)
        for r in seqs:
            num[r["seed"]] += P(r, A, "VD", w)
            den[r["seed"]] += P(r, A, "D", w)
        c[w] = {"P_D": sD / N, "P_V": sV / N, "P_V_and_D": sVD / N,
                "P_V_given_D": sVD / sD if sD else None, "P_V_given_D_ci95_seed_boot": ratio_boot(num, den),
                "P_V_given_notD": (sV - sVD) / (N - sD) if N > sD else None,
                "P_V_and_change_at_or_before_first_viol": sum(P(r, A, "VD_change_at_or_before_first_viol", w) for r in seqs) / N,
                "P_V_and_change_same_step": sum(P(r, A, "VD_change_same_step_as_viol", w) for r in seqs) / N}
    g = Counter()
    types = Counter()
    for r in seqs:
        gt = r[A]["gate"]
        for k in ("infosets", "infosets_changed", "pre_nodes", "pre_nodes_changed"):
            g[k] += gt[k]
        types.update(gt["types"])
        bd = r[A]["branch_D"]
        for k, v in bd.items():
            g["br_" + k] += v
    seq_any_change = [r for r in seqs if r[A]["gate"]["pre_nodes_changed"] > 0]
    c["counts"] = dict(g)
    c["change_types_nodes"] = dict(types)
    c["infoset_change_rate"] = g["infosets_changed"] / g["infosets"]
    c["pre_node_change_rate"] = g["pre_nodes_changed"] / g["pre_nodes"]
    c["branch_level"] = {"P_viol_given_D_branch": g["br_viol_D"] / g["br_branches_D"] if g["br_branches_D"] else None,
                         "P_viol_given_notD_branch": (g["br_viol"] - g["br_viol_D"]) / (g["br_branches"] - g["br_branches_D"]),
                         "P_D_branch": g["br_branches_D"] / g["br_branches"],
                         "viol_branches_with_D": g["br_viol_D"], "viol_branches": g["br_viol"]}
    c["sequence_level"] = {"seqs_with_any_change": len(seq_any_change), "share": len(seq_any_change) / N,
                           "seqs_with_change_on_true_path": sum(P(r, A, "D", "true") > 0 for r in seqs),
                           "seqs_with_viol": sum(r[A]["p_prior"] > 0 for r in seqs),
                           "seqs_with_viol_among_changed": sum(r[A]["p_prior"] > 0 for r in seq_any_change),
                           "units_with_any_change": len({r["unit"] for r in seq_any_change})}
    # mechanism event at sequence level: the gate changed >= 1 decision anywhere in this sequence's channel
    # (if it changed none, the ACTUAL_GATE channel equals the IMMEDIATE channel by induction over steps)
    dany = {}
    nD = len(seq_any_change)
    for w, fld in (("true", "p_true"), ("prior", "p_prior")):
        sV_D = sum(r[A][fld] for r in seq_any_change)
        sV = sum(r[A][fld] for r in seqs)
        num = {s: 0.0 for s in sorted({r["seed"] for r in seqs})}
        den = dict(num)
        for r in seqs:
            if r[A]["gate"]["pre_nodes_changed"] > 0:
                num[r["seed"]] += r[A][fld]
                den[r["seed"]] += 1
        dany[w] = {"P_Dany": nD / N, "P_V_given_Dany": sV_D / nD if nD else None,
                   "P_V_given_Dany_ci95_seed_boot": ratio_boot(num, den),
                   "P_V_given_not_Dany": (sV - sV_D) / (N - nD), "P_V": sV / N}
    dany["P_Dany_ci95_seed_boot"] = cluster_boot(by_seed(lambda r: float(r[A]["gate"]["pre_nodes_changed"] > 0)))
    c["sequence_event_any_change"] = dany
    # same, restricted to changes on the TRUE world's reachable nodes (mechanism event visible in the true world)
    seq_true_change = [r for r in seqs if P(r, A, "D", "true") > 0]
    c["sequence_event_change_on_true_path"] = {
        "n": len(seq_true_change), "share": len(seq_true_change) / N,
        "P_Vtrue_given": float(np.mean([r[A]["p_true"] for r in seq_true_change])) if seq_true_change else None}
    c["changed_mass_by_step"] = {
        "prior": [float(np.mean([r[A]["gate"]["changed_mass_prior_by_step"][t] for r in seqs])) for t in range(H)],
        "true": [float(np.mean([r[A]["gate"]["changed_mass_true_by_step"][t] for r in seqs])) for t in range(H)]}
    res["c_decision_change"] = c

    # ---------------- task 3: source decomposition (Lemma G classes)
    dec = {}
    for w in ("true", "prior"):
        ent = {}
        for lab in ("class:G-a", "class:G-b", "class:G-c", "class:LEMMA_CONTRADICTION", "Gb_source:initial",
                    "Gb_source:earlier_violation"):
            ent[lab] = sum(P(r, A, "V|" + lab, w) for r in seqs) / N
        ent["V_total"] = sum(P(r, A, "V", w) for r in seqs) / N
        dec[w] = ent
    viols = [dict(v, unit=r["unit"], e=r["e"], unit_name=r["name"]) for r in seqs for v in r[A]["violations"]]
    dec["branch_counts"] = {"class": dict(Counter(v["class"] for v in viols)),
                            "Gb_source": dict(Counter(s for v in viols if v["class"] == "G-b"
                                                      for s in sorted({x for xs in v["zone_source"].values() for x in xs}))),
                            "view_size": dict(Counter(len(v["view"].split("/")) for v in viols)),
                            "min_measurable_size": dict(Counter(str(v["min_measurable_size"]) for v in viols)),
                            "step": dict(Counter(v["t"] for v in viols)),
                            "tau": dict(Counter(v["unit"].split("|")[1] for v in viols)),
                            "structure": dict(Counter(v["unit_name"] for v in viols))}
    res["task3_decomposition"] = dec

    # ---------------- task 3: factor evidence
    fac = {}
    fac["units_by_tau"] = dict(Counter(str(u["tau"]) for u in units))
    fac["units_by_structure"] = dict(Counter(u["name"] for u in units))
    fac["n_worlds"] = dist([u["n_worlds"] for u in units], [u["key"] for u in units])
    fac["prior_mass_init_above_tau"] = dist([u["prior_mass_init_above_tau"] for u in units], [u["key"] for u in units])
    fac["units_with_init_above_mass"] = sum(u["prior_mass_init_above_tau"] > 0 for u in units)
    fac["n_distinct_requesters_per_seq"] = dict(Counter(r["n_distinct_requesters"] for r in seqs))
    fac["risk_by_structure"] = {}
    for nm in sorted({u["name"] for u in units}):
        rows = [r for r in seqs if r["name"] == nm]
        fac["risk_by_structure"][nm] = {"n_seq": len(rows), **{arm: {"true": float(np.mean([r[arm]["p_true"] for r in rows])),
                                                                    "prior": float(np.mean([r[arm]["p_prior"] for r in rows]))}
                                                              for arm in ("ACTUAL_GATE", "I_ONLY_IMM")},
                                        "gate_infoset_change_rate": sum(r[A]["gate"]["infosets_changed"] for r in rows)
                                        / max(1, sum(r[A]["gate"]["infosets"] for r in rows))}
    res["task3_factors"] = fac

    # ---------------- (e) distribution over units and over seeds
    e_ = {}
    ukeys = sorted({r["unit"] for r in seqs})
    useeds = sorted({r["seed"] for r in seqs})
    byu, bys = defaultdict(list), defaultdict(list)
    for r in seqs:
        byu[r["unit"]].append(r)
        bys[r["seed"]].append(r)
    for arm in RAW_ARMS:
        fld = "comb_p_true" if arm == "NO_COMB_IMM" else "p_true"
        pu_true = [np.mean([r[arm][fld] for r in byu[k]]) for k in ukeys]
        pu_prior = [np.mean([r[arm]["p_prior"] for r in byu[k]]) for k in ukeys]
        pu_br = [sum(r[arm]["viol_branches"] for r in byu[k]) for k in ukeys]
        ps_true = [np.mean([r[arm][fld] for r in bys[s]]) for s in useeds]
        ps_br = [sum(r[arm]["viol_branches"] for r in bys[s]) for s in useeds]
        e_[arm] = {"unit_true": dist(pu_true, ukeys), "unit_prior": dist(pu_prior, ukeys),
                   "unit_viol_branches": dist(pu_br, ukeys),
                   "seed_true": dist(ps_true, [str(s) for s in useeds]),
                   "seed_viol_branches": dist(ps_br, [str(s) for s in useeds])}
    # sensitivity: drop the seed with the most violating branches (ACTUAL_GATE)
    top = max(useeds, key=lambda s_: sum(r[A]["viol_branches"] for r in bys[s_]))
    rest = [r for r in seqs if r["seed"] != top]
    e_["ACTUAL_GATE_drop_top_seed"] = {
        "dropped_seed": top, "branches_in_dropped": sum(r[A]["viol_branches"] for r in bys[top]),
        "seqs_with_viol_in_dropped": sum(r[A]["p_prior"] > 0 for r in bys[top]),
        "seq_true_mean": float(np.mean([r[A]["p_true"] for r in rest])),
        "seq_prior_mean": float(np.mean([r[A]["p_prior"] for r in rest])),
        "branch_ratio": sum(r[A]["viol_branches"] for r in rest) / sum(r[A]["branches"] for r in rest),
        "prior_mass_share_of_dropped": float(sum(r[A]["p_prior"] for r in bys[top]) / max(1e-300, sum(r[A]["p_prior"] for r in seqs)))}
    res["e_distribution"] = e_
    out = HERE / f"d1_stats_{stage}.json"
    out.write_text(json.dumps(res, indent=1, default=str) + "\n")
    print(json.dumps({k: res[k] for k in ("instances", "consistency_with_frozen_raw", "n_units", "n_sequences")},
                     indent=1, default=str))


if __name__ == "__main__":
    main(*sys.argv[1:4])
