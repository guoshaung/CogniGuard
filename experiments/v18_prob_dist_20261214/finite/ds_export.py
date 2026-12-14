"""DS (cogniguard_dual_20261129) + G5 controls: full branch enumeration with exact rational posteriors.

Frozen code is imported unchanged (dual.py, ab_exp.py). Per seed worker:
 1. REPRODUCTION: `dual.run(seed)` (the frozen function) is re-executed and compared field by field with the frozen
    results/dual_raw.json.gz row (per-episode utilities, violation counts, binding stats).
 2. ENUMERATION: for every (instance, tau) unit, every arm, every one of the 12 frozen task sequences, the complete
    output tree of the arm's (public, deterministic) decision rule is enumerated level by level: at each node the arm
    chooses its menu item with the frozen `dual.choose`, and EVERY output with positive probability is expanded
    (same branch space and the same 1e-15 floor as the frozen `dual.branches`/`episode`). No sampling.
    Exact posteriors use Fractions of the binary64 prior and mechanism entries on the frozen support.
    Branch weights: branch_weight = P(history) under the attacker's prior on its K0 cell (exact, sums to 1 per
    step); w_true = P(history | true world x). The frozen sampled trajectory (same RNG stream as `dual.episode`) is
    replayed inside the tree and flagged; its utility / violation counts are checked against the frozen raw data.
 3. MENU COUNTERFACTUALS (OPD_UNI tree nodes): at the same node, every option's unconstrained release/degrade,
    every menu item (LP/R/D), and refuse, with their output posteriors -> same-node release vs degrade vs refuse.
Arms: the 7 frozen arms; UNPROTECTED (derived, not frozen: deterministic release of the first option);
COMB_ONLY_RUNTIME and PROB_ONLY (G5 controls, re-implemented from finite_event_runtime.run_control; checked against
G5 rows.json on its 112 units, see g5_repro.py for the gate-based reproduction).
"""
from __future__ import annotations

import _common as C

import csv
import gzip
import json
import random
import sys
import time
from fractions import Fraction
from multiprocessing import Pool

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_20261129 import dual as D

FROZEN_RAW = C.ROOT + "/experiments/cogniguard_dual_20261129/results/dual_raw.json.gz"
G5_ROWS = "/Users/MBP/Exp/CogniGuard/worktrees/system-integration/results/system_validation/g5_finite_event/rows.json"
ARMS_ALL = D.ARMS + ("UNPROTECTED", "COMB_ONLY_RUNTIME", "PROB_ONLY")
import os as _os
RUN_ARMS = tuple(_os.environ["DS_ARMS"].split(",")) if _os.environ.get("DS_ARMS") else ARMS_ALL   # arm subset
SUFFIX = "_" + "_".join(RUN_ARMS) if _os.environ.get("DS_ARMS") else ""
ROLE = {a: "frozen_main" for a in D.ARMS}
ROLE.update({"OPT_MENU": "frozen_reference", "UNPROTECTED": "derived_unprotected",
             "COMB_ONLY_RUNTIME": "g5_control_no_prob", "PROB_ONLY": "g5_control_no_comb"})
MC_COLS = ["experiment", "instance_id", "structure", "tau", "unit_id", "episode", "node_id", "step", "task_type",
           "node_weight", "node_w_true", "node_on_policy", "action", "action_class", "option_unit", "in_menu",
           "chosen", "output_kind", "output_prob", "prior", "map_posterior", "effective_threshold", "margin", "exceed",
           "comb_violation", "branch_weight", "w_true"]


def U(o):
    return 1.0 if o[0] == "R" else D.BETA if o[0] == "D" else 0.0


def branches_o(pi, held, item):
    """Mirror of dual.branches that also returns the output label (asserted equal below)."""
    _, _, u, _, M = item
    outs = {o for d in M.values() for o in d}
    z = sum(pi.values())
    res = []
    for o in sorted(outs, key=repr):
        g = {y: p * M[y].get(o, 0.0) for y, p in pi.items() if p * M[y].get(o, 0.0) > 1e-15}
        if g:
            res.append((o, sum(g.values()) / z, g, held | {u} if o[0] == "R" else held))
    return res


def det_item(T, kind, u, pi):
    if kind == "R":
        return ("R", 0, u, 1.0, {y: {("R", AB.val(T, u, y)): 1.0} for y in pi})
    if kind == "D":
        cm = AB.coarse_map(T, u, pi)
        return ("D", 0, u, D.BETA, {y: {("D", cm[AB.val(T, u, y)]): 1.0} for y in pi})
    return ("X", -1, None, 0.0, {y: {("X",): 1.0} for y in pi})


def make_chooser(arm, T, W, types, q, tau):
    if arm in D.ARMS:
        ctx = D.Ctx(T, W, types, q, tau)
        memo = {}

        def ch(pi, held, ti, left):
            try:
                return D.choose(arm, ctx, pi, held, ti, left, memo)
            except OverflowError:                      # memo cap: values are state functions, recompute fresh
                memo.clear()
                return D.choose(arm, ctx, pi, held, ti, left, memo)
        return ch, ctx
    if arm == "PROB_ONLY":
        ctx = D.Ctx(T, (), types, q, tau)
        return (lambda pi, held, ti, left: D.choose("IMMEDIATE", ctx, pi, held, ti, left, {})), ctx
    if arm == "COMB_ONLY_RUNTIME":
        def ch(pi, held, ti, left):
            for u in types[ti]:
                if D.comb_ok(W, held, u):
                    return det_item(T, "R", u, pi)
            return det_item(T, "X", None, pi)
        return ch, None
    if arm == "UNPROTECTED":
        return (lambda pi, held, ti, left: det_item(T, "R", types[ti][0], pi)), None
    raise ValueError(arm)


def hist_id(hist):
    return ";".join(f"{u}={o[0]}{'' if len(o) == 1 else o[1]}" for u, o in hist) or "root"


def enumerate_unit(seed, inst, tau, arm, seqs, want_mc):
    T, x, pi0, types, q, W, held0 = inst
    s_true = int(T.sidx[x])
    tau_q = Fraction(str(tau))
    v0 = C.vmax_ex(T, {y: Fraction(p) for y, p in pi0.items()})
    Z0 = sum(Fraction(p) for p in pi0.values())
    chooser, _ = make_chooser(arm, T, W, types, q, tau)
    ctx_mc = D.Ctx(T, W, types, q, tau)
    rows, mc_rows = [], []
    check = []                                 # per episode (sampled util, pviol, cviol, exact expected util)
    stats = {"float_floor_dropped_outputs": 0, "branch_mismatch": 0}
    for e, seq in enumerate(seqs):
        if arm == "PROB_ONLY":                 # finite_event_runtime.run_control builds a fresh Ctx per episode
            chooser, _ = make_chooser(arm, T, W, types, q, tau)
        rng = random.Random(f"dual/out/{seed}/{e}")
        level = [((), dict(pi0), held0, {y: Fraction(p) for y, p in pi0.items()}, Fraction(1))]
        samp = ()
        s_util = 0.0
        s_pv = s_cv = 0
        eu = Fraction(0)
        for t, ti in enumerate(seq):
            nxt = []
            samp_next = None
            for hist, pi, held, ex, wt in level:
                it = chooser(pi, held, ti, len(seq) - t)
                thr_f = max(tau, AB.vmax(T, pi))
                v_pre = C.vmax_ex(T, ex)
                thr_e = max(tau_q, v_pre)
                br = branches_o(pi, held, it)
                if arm in D.ARMS and [(p, g, h) for _, p, g, h in br] != D.branches(pi, held, it):
                    stats["branch_mismatch"] += 1
                M = it[4]
                outs_all = {o for y in pi for o, pp in M[y].items() if pp > 0}
                stats["float_floor_dropped_outputs"] += len(outs_all) - len(br)
                on_samp = hist == samp
                if on_samp:
                    so = list(M[x])
                    o_s = so[rng.choices(range(len(so)), weights=[M[x][k] for k in so])[0]]
                    samp_next = hist + ((it[2], o_s),)
                    s_util += U(o_s)
                    g = {y: p * M[y].get(o_s, 0.0) for y, p in pi.items() if p * M[y].get(o_s, 0.0) > 1e-15}
                    h2 = held | {it[2]} if o_s[0] == "R" else held
                    s_pv += AB.vmax(T, g) - thr_f > 1e-7
                    s_cv += any(w <= h2 for w in W)
                if want_mc and arm == "OPD_UNI":
                    mc_rows.extend(menu_cf(ctx_mc, seed, T, W, types, q, tau, tau_q, inst, e, t, ti, hist, pi, held, ex, wt,
                                           it, Z0, x))
                for o, p, g, h2 in br:
                    ex2 = {y: ex[y] * Fraction(M[y][o]) for y in g}
                    wt2 = wt * Fraction(M[x].get(o, 0.0)) if x in pi else Fraction(0)
                    hist2 = hist + ((it[2], o),)
                    v_post = C.vmax_ex(T, ex2)
                    w_att = sum(ex2.values()) / Z0
                    eu += wt2 * Fraction(U(o))
                    cv = any(w <= h2 for w in W)
                    rows.append(["DS", arm, ROLE[arm], seed, T.st.name, tau, f"{seed}|{tau}", e, hist_id(hist2), t + 1,
                                 0, ti, 1, "0", True, it[0], "" if it[2] is None else it[2], o[0], C.f(v0),
                                 C.f(v_pre), C.f(C.p_secret_ex(T, ex2, s_true)), C.f(v_post), str(tau_q), C.f(thr_e),
                                 C.f(v_post - thr_e), v_post > thr_e, AB.vmax(T, g) - thr_f > 1e-7,
                                 v0 <= tau_q and v_post > tau_q, C.decision_of(o[0]), C.f(w_att), C.f(wt2), wt2 > 0,
                                 None, cv, C.short(v_post), C.short(thr_e)])
                    rows[-1][32] = "__S__" + hist_id(hist2)   # resolved after the sampled path is known
                    nxt.append((hist2, g, h2, ex2, wt2))
            samp = samp_next if samp_next is not None else samp
            level = nxt
        # resolve sampled flags of this episode
        sp = [hist_id(samp[:k]) for k in range(1, len(samp) + 1)]
        spset = set(sp)
        for r in rows:
            if isinstance(r[32], str) and r[32].startswith("__S__") and r[7] == e:
                r[32] = r[32][5:] in spset
        check.append({"u_sampled": s_util / len(seq), "pviol": s_pv, "cviol": s_cv, "u_exact": float(eu / len(seq)),
                      "sample_len": len(samp)})
    return rows, mc_rows, check, stats


def menu_cf(ctx, seed, T, W, types, q, tau, tau_q, inst, e, t, ti, hist, pi, held, ex, wt, chosen, Z0, x):
    """Same-node counterfactual actions at one OPD_UNI tree node (ctx: a fresh frozen Ctx, caches only)."""
    items = D.menu(ctx, pi, held, ti)
    acts = []
    for u in types[ti]:
        acts.append((f"RAW_R:{u}", "release_unconstrained", u, False, det_item(T, "R", u, pi)))
        acts.append((f"RAW_D:{u}", "degrade_unconstrained", u, False, det_item(T, "D", u, pi)))
    for it in items:
        cls = {"LP": "lp_mixed", "R": "release_safe", "D": "degrade_safe", "X": "refuse"}[it[0]]
        acts.append((f"{it[0]}:{'' if it[2] is None else it[2]}", cls, it[2], True, it))
    v_pre = C.vmax_ex(T, ex)
    thr_e = max(tau_q, v_pre)
    node_w = sum(ex.values()) / Z0
    out = []
    ch_key = (chosen[0], chosen[2])
    for name, cls, u, in_menu, it in acts:
        M = it[4]
        for o, p, g, h2 in branches_o(pi, held, it):
            ex2 = {y: ex[y] * Fraction(M[y][o]) for y in g}
            v_post = C.vmax_ex(T, ex2)
            wt2 = wt * Fraction(M[x].get(o, 0.0)) if x in pi else Fraction(0)
            out.append(["DS", seed, T.st.name, tau, f"{seed}|{tau}", e, hist_id(hist), t + 1, ti, C.f(node_w),
                        C.f(wt), wt > 0, name, cls, "" if u is None else u, in_menu,
                        in_menu and (it[0], it[2]) == ch_key, o[0], repr(p), C.f(v_pre), C.f(v_post), C.f(thr_e),
                        C.f(v_post - thr_e), v_post > thr_e, any(w <= h2 for w in W),
                        C.f(sum(ex2.values()) / Z0), C.f(wt2)])
    return out


def seqs_of(seed, q):
    out = []
    for e in range(D.E):
        srng = random.Random(f"dual/seq/{seed}/{e}")
        out.append([srng.choices(range(len(q)), weights=q)[0] for _ in range(D.H)])
    return out


def work(seed):
    t0 = time.time()
    inst = D.make(seed)
    if inst is None:
        return None
    rep = D.run(seed)                                  # frozen function, unchanged
    T, x, pi0, types, q, W, held0 = inst
    res = {"seed": seed, "frozen_rerun": rep, "units": {}}
    rows, mc = [], []
    for tau in D.TAUS:
        if AB.vmax(T, pi0) > tau - 1e-9:
            continue
        seqs = seqs_of(seed, q)
        u = {}
        for arm in RUN_ARMS:
            r, m, chk, st = enumerate_unit(seed, inst, tau, arm, seqs, want_mc=True)
            rows.extend(r)
            mc.extend(m)
            u[arm] = {"check": chk, "stats": st, "n_rows": len(r)}
        res["units"][str(tau)] = u
    res["sec"] = time.time() - t0
    return res, rows, mc


def main(lo=200000, hi=200400, procs=9):
    frozen = {r["seed"]: r for r in json.load(gzip.open(FROZEN_RAW, "rt"))}
    g5 = {(r["seed"], r["tau"]): r for r in json.load(open(G5_ROWS))}
    out_main = gzip.open(C.ARCHIVE + f"/ds_branches{SUFFIX}.csv.gz", "wt", newline="")
    out_mc = gzip.open(C.ARCHIVE + f"/ds_menu_counterfactual{SUFFIX}.csv.gz", "wt", newline="")
    wm, wc = csv.writer(out_main), csv.writer(out_mc)
    wm.writerow(C.COLUMNS)
    wc.writerow(MC_COLS)
    summary = {"seeds_valid": 0, "rerun_identical": 0, "rerun_diff": [], "sampled_path_match": {}, "g5": {},
               "n_rows": 0, "n_mc_rows": 0, "exact_expected_utility": {}, "stats": {}}
    t0 = time.time()
    with Pool(procs) as pool:
        for got in pool.imap_unordered(work, range(lo, hi), chunksize=1):
            if got is None:
                continue
            res, rows, mc = got
            seed = res["seed"]
            summary["seeds_valid"] += 1
            fr = frozen.get(seed)
            if fr == json.loads(json.dumps(res["frozen_rerun"], default=lambda o: o.item() if hasattr(o, "item") else str(o))):
                summary["rerun_identical"] += 1
            else:
                summary["rerun_diff"].append(seed)
            for tau, u in res["units"].items():
                for arm, d in u.items():
                    ok = None
                    if arm in D.ARMS:
                        fa = fr["res"][tau]["arms"][arm]
                        ok = (sum(c["pviol"] for c in d["check"]) == fa["prob_violations"] and
                              sum(c["cviol"] for c in d["check"]) == fa["comb_violations"] and
                              all(abs(c["u_sampled"] - pe) < 1e-12 for c, pe in zip(d["check"], fa["per_episode"])))
                    elif (seed, float(tau)) in g5 and arm != "UNPROTECTED":
                        ga = g5[(seed, float(tau))]["controls"][arm]
                        us = sum(c["u_sampled"] for c in d["check"]) / len(d["check"])
                        ok = (abs(us - ga["utility"]) < 1e-12 and sum(c["pviol"] for c in d["check"]) == ga["prob_violations"]
                              and sum(c["cviol"] for c in d["check"]) == ga["comb_violations"])
                        g = summary["g5"].setdefault(arm, {"units": 0, "pviol": 0, "cviol": 0, "match": 0})
                        g["units"] += 1
                        g["pviol"] += sum(c["pviol"] for c in d["check"])
                        g["cviol"] += sum(c["cviol"] for c in d["check"])
                        g["match"] += bool(ok)
                    s = summary["sampled_path_match"].setdefault(arm, {"units": 0, "match": 0, "na": 0})
                    s["units"] += 1
                    s["match"] += ok is True
                    s["na"] += ok is None
                    eu = summary["exact_expected_utility"].setdefault(arm, [])
                    eu.append(sum(c["u_exact"] for c in d["check"]) / len(d["check"]))
                    st = summary["stats"].setdefault(arm, {"float_floor_dropped_outputs": 0, "branch_mismatch": 0})
                    for k in st:
                        st[k] += d["stats"][k]
            wm.writerows(rows)
            wc.writerows(mc)
            summary["n_rows"] += len(rows)
            summary["n_mc_rows"] += len(mc)
            print(seed, round(res["sec"], 1), len(rows), len(mc), round(time.time() - t0), flush=True)
    out_main.close()
    out_mc.close()
    summary["exact_expected_utility"] = {a: {"units": len(v), "mean": sum(v) / len(v)}
                                         for a, v in summary["exact_expected_utility"].items()}
    json.dump(summary, open(C.HERE + f"/ds_repro{SUFFIX}.json", "w"), indent=1)
    print(json.dumps(summary, indent=1)[:4000])


if __name__ == "__main__":
    main(*(int(a) for a in sys.argv[1:4]))   # env DS_ARMS=a,b re-runs an arm subset into *_a_b files
