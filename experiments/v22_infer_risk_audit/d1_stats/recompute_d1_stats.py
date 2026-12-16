"""D1 fifth-class statistics audit: offline exact recomputation (read-only use of frozen code; no LLM / API).

Re-runs, with the frozen code imported unchanged, three arms of the D1 fifth-class run
(IMMEDIATE, ACTUAL_GATE, I_ONLY_IMM) on the frozen seed ranges, and records per sequence the quantities that the
frozen raw files do not contain:
  * trajectory-level exact masses (true world / prior) of: any violation (V), violation at step t (A_t),
    violation per Lemma-G class and per view, decision change (D), V and D jointly;
  * ACTUAL_GATE vs the counterfactual IMMEDIATE decision at the SAME information set of the SAME (ACTUAL_GATE) tree
    (separate Ctx, so the ACTUAL_GATE computation is untouched);
  * branch-level counts conditioned on "a pre-step node of the branch had its decision changed";
  * descriptive audit of the unprotected grand coalition {0,1,2};
  * input-defined features of each unit / sequence (used for conditional risks; never the outcome).
Every recomputed sequence record is compared with the frozen raw record (utility, per-view violation counts,
p_viol_true, viol_traj_mass_prior, branches_audited) by aggregate_d1_stats.py.

Usage (from the worktree root, PYTHONPATH=.):
    python experiments/v22_infer_risk_audit/d1_stats/recompute_d1_stats.py {new|old} OUTDIR
"""
from __future__ import annotations

import itertools
import json
import os
import random
import sys
import time
import traceback
from fractions import Fraction
from multiprocessing import Pool
from pathlib import Path

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_20261129 import dual as D
from experiments.cogniguard_ma_dual_20261130 import ma, ma_d1
from experiments.v21_theory_d1fifth import actual_gate_arm as AG
from experiments.v21_theory_d1fifth import run_d1_fifth as RD

STAGES = {"new": list(range(520000, 521000)), "old": list(range(200000, 200400))}
ARMS = ("IMMEDIATE", "ACTUAL_GATE", "I_ONLY_IMM")
GRAND = (0, 1, 2)
F0 = Fraction(0)


def vname(c):
    return "/".join(map(str, c))


# ------------------------------------------------------------------ input-defined features (no outcome used)

def unit_features(inst, tau):
    T, x = inst["T"], inst["x"]
    views = inst["views"]
    v1 = {vname(c): AB.vmax(T, b) for c, b in inst["beta0"].items()}
    # prior mass of worlds whose own initial cell (for some protected view) has V1 > tau  (source of G-b "initial")
    Y = [y for y in range(len(T.prior)) if T.prior[y] > 0]
    tot = float(sum(T.prior[y] for y in Y))
    above = 0.0
    for y in Y:
        hit = False
        for c in views:
            km = 0
            for m in c:
                km |= inst["K0"][m]
            cell = [z for z in Y if T.gid[km, z] == T.gid[km, y]]
            if AB.vmax(T, {z: float(T.prior[z]) for z in cell}) > tau + 1e-12:
                hit = True
                break
        above += float(T.prior[y]) * hit
    return {"v1_init": v1, "v1_max_ratio": max(v1.values()) / tau,
            "v1_pair_max_ratio": max(v for k, v in v1.items() if "/" in k) / tau,
            "prior_mass_init_above_tau": above / tot}


def seq_features(inst, tau, seq):
    T, x, W = inst["T"], inst["x"], inst["W"]
    reqs = [inst["req"][ti] for ti in seq]
    views = inst["views"]
    held = inst["held0"]
    informative = informative_pair_only = False
    wit_unit = False
    for t, ti in enumerate(seq):
        i = reqs[t]
        for u in inst["types"][ti]:
            if any(u in w for w in W):
                wit_unit = True
            single_bad = pair_bad = False
            for c in views:
                if i not in c:
                    continue
                b = inst["beta0"][c]
                thr = max(tau, AB.vmax(T, b))
                sub = {y: p for y, p in b.items() if AB.val(T, u, y) == AB.val(T, u, x)}
                if AB.vmax(T, sub) > thr + 1e-9:
                    if len(c) == 1:
                        single_bad = True
                    else:
                        pair_bad = True
            informative |= single_bad or pair_bad
            informative_pair_only |= pair_bad and not single_bad

    def completable(c):
        hc = frozenset().union(*(held[m] for m in c))
        uc = {u for t, ti in enumerate(seq) if reqs[t] in c for u in inst["types"][ti]}
        return any(w <= hc | uc for w in W)
    comp_prot = any(completable(c) for c in views)
    comp_grand = completable(GRAND)
    return {"seq": list(seq), "reqs": reqs, "n_distinct_requesters": len(set(reqs)),
            "B2_informative_request": informative, "B2p_pair_only_informative": informative_pair_only,
            "B3_witness_unit_requested": wit_unit, "B3c_witness_completable_k2": comp_prot,
            "B3g_witness_completable_only_grand": comp_grand and not comp_prot}


# ------------------------------------------------------------------ trajectory masses

def group_any(ctx, nodes, V):
    g = {}
    for nd, w in nodes:
        g.setdefault(RD.key_any(ctx, V, nd), []).append((nd, w))
    return g


def grand_viol_nodes(ctx, trees, exs):
    """Descriptive: branches of the (unprotected) grand coalition whose V1 exceeds max(tau, V1(pre))."""
    T, tau = ctx.T, ctx.tau_q
    flagged, n_br, n_v = [], 0, 0
    for t in range(len(ctx.seq)):
        gp = {kk: ma_d1.agg_ex(g, exs[t]) for kk, g in group_any(ctx, trees[t], GRAND).items()}
        fl = set()
        for kk, g in group_any(ctx, trees[t + 1], GRAND).items():
            b = ma_d1.agg_ex(g, exs[t + 1])
            prek = (kk[0], kk[1][:-1])
            thr = max(tau, ma_d1.vmax_ex(T, gp[prek]))
            n_br += 1
            if ma_d1.vmax_ex(T, b) > thr:
                n_v += 1
                fl.update(nd for nd, _ in g)
        flagged.append(fl)
    return flagged, n_br, n_v


def path_masses(ctx, exs, x, F, labels, changed=None, grandF=None):
    """F[t]: set of post-step nodes (at depth t+1) in a violating protected branch created at step t.
    labels[(t, node)]: set of labels (class / view) of the violating branches containing that node.
    changed[t]: set of pre-step nodes (depth t) whose ACTUAL_GATE decision differs from the counterfactual IMMEDIATE.
    Returns exact masses (true-world conditional and prior) of trajectory events."""
    H = len(ctx.seq)
    final = exs[-1]
    total = sum(exs[0].values())
    ztrue = sum(p for (y, _), p in final.items() if y == x)
    acc = {}

    def add(key, p, is_true):
        a = acc.setdefault(key, [F0, F0])
        a[0] += p
        if is_true:
            a[1] += p
    for (y, h), p in final.items():
        is_true = y == x
        path = [(y, h[:s]) for s in range(H + 1)]
        vsteps = [t for t in range(H) if path[t + 1] in F[t]]
        add("ALL", p, is_true)
        if vsteps:
            add("V", p, is_true)
            labs = set()
            for t in vsteps:
                add(f"A_{t}", p, is_true)
                labs |= labels[(t, path[t + 1])]
            for lb in labs:
                add("V|" + lb, p, is_true)
        if changed is not None:
            dsteps = [t for t in range(H) if path[t] in changed[t]]
            if dsteps:
                add("D", p, is_true)
                if vsteps:
                    add("VD", p, is_true)
                    if min(dsteps) <= min(vsteps):
                        add("VD_change_at_or_before_first_viol", p, is_true)
                    if set(dsteps) & set(vsteps):
                        add("VD_change_same_step_as_viol", p, is_true)
        if grandF is not None and any(path[t + 1] in grandF[t] for t in range(H)):
            add("GRAND_V", p, is_true)
    out = {}
    for k, (pa, pt) in acc.items():
        out[k] = {"prior": float(pa / total), "true": float(pt / ztrue)}
    return out


# ------------------------------------------------------------------ one unit

def run_unit(inst, tau, seed):
    T, x = inst["T"], inst["x"]
    unit = {"tau": tau, "features": unit_features(inst, tau), "episodes": []}
    ctxs = {arm: ma_d1.Ctx(inst, tau, [0] * ma.H, RD.FLAGS.get(arm, ())) for arm in ARMS}
    ctx_cf = ma_d1.Ctx(inst, tau, [0] * ma.H, ())
    for e in range(ma.E):
        srng = random.Random(f"dual/seq/{seed}/{e}")
        seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(ma.H)]
        ep = {"features": seq_features(inst, tau, seq), "arms": {}}
        for arm in ARMS:
            ctx = ctxs[arm]
            ctx.reset_seq(seq)
            if arm == "ACTUAL_GATE":
                trees, exs, varying, decs, gst = AG.build_act_traced(ctx, x)
                gst["varying_names"] = varying
                rec = RD.ep_record(ctx, arm, trees, exs, x, decs, gst)
            else:
                trees, exs, _, _ = ma_d1.build(ctx, arm, x)
                rec = RD.ep_record(ctx, arm, trees, exs, x)
            viols = RD.audit_detail(ctx, trees, exs)
            H = len(seq)
            F = [set() for _ in range(H)]
            labels = {}
            vkeys = set()
            for j, v in enumerate(viols):
                labs = {"view:" + vname(v["c"])}
                if arm == "ACTUAL_GATE":
                    d = rec["violations"][j]
                    assert d["t"] == v["t"] and d["view"] == vname(v["c"])
                    labs.add("class:" + d["class"])
                    if d["class"] == "G-b":
                        for src in sorted({s for ss in d["zone_source"].values() for s in ss}):
                            labs.add("Gb_source:" + src)
                for nd in v["post_nodes"]:
                    F[v["t"]].add(nd)
                    labels.setdefault((v["t"], nd), set()).update(labs)
                vkeys.add((v["t"], v["c"], v["obs"]))
            grandF, g_br, g_v = grand_viol_nodes(ctx, trees, exs)
            out = {"cmp": {k: rec[k] for k in ("utility", "prob_viol_branches", "viol_by_view", "branches_audited",
                                                "p_viol_true", "viol_traj_mass_prior", "comb_viol_nodes",
                                                "comb_p_viol_true", "max_excess")},
                   "grand": {"branches": g_br, "viol_branches": g_v}}
            changed = None
            if arm == "ACTUAL_GATE":
                ctx_cf.reset_seq(seq)
                changed, cst = [], {"infosets": 0, "infosets_changed": 0, "pre_nodes": 0, "pre_nodes_changed": 0,
                                    "changed_mass_prior_by_step": [], "changed_mass_true_by_step": [], "types": {}}
                total = sum(exs[0].values())
                for t, ti in enumerate(seq):
                    i = ctx.reqs[t]
                    ch = set()
                    ztrue_t = sum(p for (y, _), p in exs[t].items() if y == x)
                    mp = mt = F0
                    for ki, G in ctx.group(trees[t], (i,)).items():
                        items = ma_d1.menu_cert(ctx_cf, G, ti, exs[t])
                        it = min(items, key=lambda it: (-it[3], ma.order_key(it)))
                        mid = AG.mech_id(ctx_cf, it)
                        cst["infosets"] += 1
                        any_ch = False
                        for nd, _ in G:
                            cst["pre_nodes"] += 1
                            if decs[t][nd] != mid:
                                any_ch = True
                                ch.add(nd)
                                cst["pre_nodes_changed"] += 1
                                mp += exs[t][nd]
                                if nd[0] == x:
                                    mt += exs[t][nd]
                                tk = f"{it[0]}->{decs[t][nd][0]}"
                                cst["types"][tk] = cst["types"].get(tk, 0) + 1
                        cst["infosets_changed"] += any_ch
                    cst["changed_mass_prior_by_step"].append(float(mp / total))
                    cst["changed_mass_true_by_step"].append(float(mt / ztrue_t))
                    changed.append(ch)
                # branch-level: audited protected branches whose pre-step nodes include a changed node
                bc = {"branches": 0, "branches_D": 0, "viol": 0, "viol_D": 0}
                for t in range(H):
                    i = ctx.reqs[t]
                    for c in ctx.vin(i):
                        for kk, g in ctx.group(trees[t + 1], c).items():
                            isD = any((nd[0], nd[1][:-1]) in changed[t] for nd, _ in g)
                            isV = (t, c, repr(kk)) in vkeys
                            bc["branches"] += 1
                            bc["branches_D"] += isD
                            bc["viol"] += isV
                            bc["viol_D"] += isV and isD
                assert bc["branches"] == rec["branches_audited"] and bc["viol"] == rec["prob_viol_branches"]
                out["gate"] = cst
                out["branch_D"] = bc
                out["gate_frozen_counter"] = rec["gate"]
                out["violations"] = [{k: d[k] for k in ("t", "view", "class", "zone_source", "V1", "thr",
                                                        "branch_mass", "min_measurable_size")} for d in rec["violations"]]
            pm = path_masses(ctx, exs, x, F, labels, changed, grandF)
            # consistency with the frozen trajectory masses
            assert abs(pm.get("V", {"prior": 0.0})["prior"] - rec["viol_traj_mass_prior"]) < 1e-12
            assert abs(pm.get("V", {"true": 0.0})["true"] - rec["p_viol_true"]) < 1e-12
            out["paths"] = pm
            out["steps"] = H
            ep["arms"][arm] = out
        unit["episodes"].append(ep)
    return unit


def run_seed(seed):
    got = D.make(seed)
    if got is None:
        return {"seed": seed, "status": "no_instance", "units": []}
    inst = ma.md.make(seed, 3, 2)
    if inst is None:
        return {"seed": seed, "status": "witness_held_initially", "units": []}
    T, x = inst["T"], inst["x"]
    out = {"seed": seed, "status": "valid", "name": T.st.name, "n_worlds": int((T.prior > 0).sum()),
           "n_secret_values": len({int(T.sidx[y]) for y in range(len(T.prior)) if T.prior[y] > 0}),
           "prior_true_world": float(T.prior[x]), "W": [sorted(w) for w in inst["W"]],
           "held0": [sorted(h) for h in inst["held0"]], "req": inst["req"], "types": [list(t) for t in inst["types"]],
           "tau_filter": {}, "units": []}
    for tau in ma.TAUS:
        v1 = {vname(c): AB.vmax(T, b) for c, b in inst["beta0"].items()}
        skip = any(AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values())
        out["tau_filter"][str(tau)] = {"skipped": skip, "v1_init": v1}
        if skip:
            continue
        out["units"].append(run_unit(inst, tau, seed))
    return out


def _run(args):
    seed, outdir = args
    path = Path(outdir) / f"{seed}.json"
    if path.exists():
        return seed, "skip"
    t0 = time.time()
    try:
        res = run_seed(seed)
    except Exception as e:  # recorded, never silently dropped
        res = {"seed": seed, "error": repr(e), "tb": traceback.format_exc()}
    res["seconds"] = time.time() - t0
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(res, default=str))
    os.replace(tmp, path)
    return seed, "error" if "error" in res else "ok"


def main(stage, outdir, nproc=9):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    seeds = STAGES[stage] if len(sys.argv) < 4 else STAGES[stage][:int(sys.argv[3])]
    done = 0
    with Pool(nproc) as pool:
        for seed, st in pool.imap_unordered(_run, [(s, str(outdir)) for s in seeds], chunksize=1):
            done += 1
            if st == "error" or done % 100 == 0:
                print(time.strftime("%H:%M:%S"), stage, done, len(seeds), seed, st, flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
