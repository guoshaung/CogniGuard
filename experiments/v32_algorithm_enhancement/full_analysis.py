"""Round-4 investigation of FULL (one joint LP over the union of all options' outputs) vs CG-C (per-option joint LP)
and the separated baselines, with a SHARED refusal X and with DISTINGUISHABLE refusals X_i (refusal reveals which
option was refused).  Development comparison only; CG-C is not replaced.

Per decision along CG-C's own tree (same states for all methods): best certified immediate utility of
  B5 (CG-C), SEP-Select, B4mix-same, B4mix-cross, FULL, and with distinguishable refusals B4mix-cross-Xi, FULL-Xi
(B5 / SEP-Select / B4mix-same are unchanged by relabelling X, since each of their channels uses one option only).
Multi-round: FULL with shared X run as its own tree (chooser = CG-C menu ∪ {FULL item}, FULL taken only if strictly
better).  Every channel is certified with the same cert_cg on the executed channel.
Usage: python full_analysis.py dev FIRST LAST | v33"""
import json
import sys
import time
from collections import defaultdict
from fractions import Fraction as F

from common import CG, A, FA, EV, RP, HERE
import r2_methods as M
import sep_baselines as SB

XOUT = FA.XOUT


def full_item(ctx, G, ti, cfg, distinct):
    I = ctx.I
    r, opts = I.types[ti]
    base = I.agg(G)
    U = lambda o: A.U_eta(I, o, cfg.eta)                                            # noqa: E731
    cons = I.cons(G, r)
    groups = A.km2_groups(ctx, G, r)
    dD = A.use_D(I, cfg)
    allowed = {}
    for y in base:
        outs = []
        for oi, u in enumerate(opts):
            outs.append(("R", u, I.val[u][y]))
            if dD:
                outs.append(("D", u, I.cls[u][y]))
            if distinct:
                outs.append(("XI", oi))
        if not distinct:
            outs.append(XOUT)
        allowed[y] = outs
    Xm = {y: {(("XI", 0) if distinct else XOUT): F(1)} for y in base}
    lvl, mech, ex, cert = FA.fast_lp_item(ctx, G, r, allowed, U, cons, groups, cfg, FA.FAST, None, [Xm],
                                         (True, True, True))
    if mech is None:
        return None, lvl
    return ("FULL", -3, None, A.value(I, G, cert, U), cert, r, ex), lvl


def relabel(mech, oi):
    return {y: {(("XI", oi) if o == XOUT else o): p for o, p in d.items()} for y, d in mech.items()}


def cross_xi(ctx, G, ti, cfg):
    """B4mix-cross with distinguishable refusals: every option's candidates use X_i."""
    I = ctx.I
    r, opts = I.types[ti]
    base = I.agg(G)
    U = lambda o: A.U_eta(I, o, cfg.eta)                                            # noqa: E731
    cons = I.cons(G, r)
    groups = A.km2_groups(ctx, G, r)
    dD = A.use_D(I, cfg)
    pool = []
    for oi, u in enumerate(opts):
        allowed = {y: [("R", u, I.val[u][y])] + ([("D", u, I.cls[u][y])] if dD else []) + [XOUT] for y in base}
        Xm = {y: {XOUT: F(1)} for y in base}
        _, mK, _, _ = FA.fast_lp_item(ctx, G, r, allowed, U, [], groups, cfg, FA.FAST, None, [Xm], (False, True, True))
        _, mP, _, _ = FA.fast_lp_item(ctx, G, r, allowed, U, cons, None, cfg, FA.FAST, None, [Xm], (True, False, False))
        cands = [Xm, {y: {("R", u, I.val[u][y]): F(1)} for y in base}]
        if dD:
            cands.append({y: {("D", u, I.cls[u][y]): F(1)} for y in base})
        cands += [m for m in (mK, mP) if m is not None]
        if mK is not None and mP is not None:
            cands.append(M.combine_min(mK, mP))
        pool += [(relabel(m, oi), oi, u) for m in cands]
    mx = M.best_mixture(ctx, G, r, cons, groups, cfg, pool, U)
    return None if mx is None else mx[3]


def per_decision_full(inst):
    okey = SB._okey()
    cfg = M.cfg_main()
    st = defaultdict(float)
    ctx = A.Ctx(inst)
    log = []

    def chooser(G, ti):
        items = FA.menu(ctx, G, ti, cfg, None, FA.FAST)
        best = SB._best(items, okey)
        ms = SB.menus(ctx, G, ti, st)
        row = {"t": len(next(iter(G))[1]), "mass": float(sum(G.values())), "n_options": len(ctx.I.types[ti][1]),
               "B5": float(best[3])}
        for k in ("SEP-Select", "B4mix-same", "B4mix-cross"):
            row[k] = float(max(it[3] for it in ms[k]))
        fi, lvl = full_item(ctx, G, ti, cfg, False)
        row["FULL"] = float(fi[3]) if fi else None
        row["FULL_level"] = lvl
        fx, lvlx = full_item(ctx, G, ti, cfg, True)
        row["FULL-Xi"] = float(fx[3]) if fx else None
        cx = cross_xi(ctx, G, ti, cfg)
        row["B4mix-cross-Xi"] = float(cx) if cx is not None else None
        # how many options does the FULL channel actually use with positive probability (non-refusal outputs)?
        if fi:
            used = {o[1] for d in fi[4].values() for o, p in d.items() if p and o[0] in ("R", "D")}
            row["FULL_options_used"] = len(used)
        log.append(row)
        return best
    with CG.using(CG.MAIN, CG.Stats()):
        FA.build_rec(ctx, inst.seq, cfg, chooser, FA.FStats())
    return log


def run_full_tree(inst):
    okey = SB._okey()
    cfg = M.cfg_main()
    ctx = A.Ctx(inst)
    st = defaultdict(int)

    def chooser(G, ti):
        items = FA.menu(ctx, G, ti, cfg, None, FA.FAST)
        best = SB._best(items, okey)
        fi, _ = full_item(ctx, G, ti, cfg, False)
        if fi is not None and fi[3] > best[3]:
            st["full_strictly_better"] += 1
            return fi
        return best
    with CG.using(CG.MAIN, CG.Stats()):
        trees, _ = FA.build_rec(ctx, inst.seq, cfg, chooser, FA.FStats())
    return trees, dict(st)


def metrics(inst, trees):
    import near_certainty as NC
    Ut, cov = EV.task_judge(inst, trees)
    ev = EV.evaluate(inst, trees, A, RP, Ut)
    ev2 = EV.evaluate_v2(inst, trees, A, RP, Ut)
    nm = NC.unit_metrics(inst, trees, A)
    f = lambda v: None if v is None else float(v)                                         # noqa: E731
    return {"SU_task": f(ev.get("SU_task")), "refuse": f(ev.get("refuse")), "R_exact": f(ev2.get("R_exact")),
            "viol": f(ev2.get("R_C0.75x3:viol")), "PVR": f(ev2.get("PVR")), "bgT_post": f(nm.get("bgT_post")),
            "bgS_post": f(nm.get("bgS_post"))}


def main():
    import gen32
    import v33_compat as VC  # noqa: F401  (adds near_certainty to sys.path)
    out_p = HERE / "results" / "full_analysis.jsonl"
    jobs = []
    if sys.argv[1] == "dev":
        order = gen32.run_order(3)
        for pos in range(int(sys.argv[2]), int(sys.argv[3]) + 1):
            j, i = order[pos]
            jobs.append((f"dev{pos}:{gen32.STRATA[j][0]}", lambda j=j, i=i: gen32.make(j, i)))
    else:
        MC, commit, sha = VC.load_moot()
        for case in ("C1", "C2"):
            for dec in (False, True):
                jobs.append((f"v33:{case}{'-decoupled' if dec else ''}", lambda c=case, d=dec: MC.instance(c, decouple=d)))
    for name, mk in jobs:
        inst = mk()
        c0 = time.process_time()
        rec = {"name": name, "n_options_max": max(len(o) for _, o in inst.I.types)}
        try:
            rec["per_decision"] = per_decision_full(inst)
            trees, st = run_full_tree(inst)
            _, raw, _ = CG.run(inst, CG.MAIN)
            rec["full_tree"] = {**metrics(inst, trees), **st}
            rec["cgc_tree"] = metrics(inst, raw["trees"])
            rec["status"] = "ok"
        except Exception as e:                                                   # noqa: BLE001
            rec["status"] = "error"
            rec["error"] = repr(e)[:300]
        rec["cpu_s"] = time.process_time() - c0
        with out_p.open("a") as f:
            f.write(json.dumps(rec, default=str) + "\n")
        print(name, rec["status"], round(rec["cpu_s"], 1), flush=True)


if __name__ == "__main__":
    main()
