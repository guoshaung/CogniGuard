# Copied unchanged from exp/v32-algorithm-enhancement @ 39237331, experiments/v32_algorithm_enhancement/sep_baselines.py (V49: read-only reuse).
"""v32 round 3: one interface for the joint method and every separated baseline (for reuse by v33).

    trees, stats = run_method(inst, name)        # multi-round execution tree of one method
    log, stats   = per_decision(inst)            # single-step comparison along CG-C's own tree

Every method that claims joint safety certifies its executed channel with the SAME exact predicate
(cert_cg under policy CG-C: privacy posterior p_ok, KM-v2 reconstruction k2_ok, asset cap cap_ok, on the final
executed channel), the same utility U_eta, the same authorisation (allowed outputs R/D/X of the requested units)
and the same IMMEDIATE selection with the frozen tie order.  Methods differ ONLY in how candidates are generated.

  name           candidates                                                    joint final certification
  B1-K           K-only controller (KM-v2 + asset cap rows/cert, no privacy)   no  (K only)
  B1-P           P-only controller (privacy rows/cert, no K)                   no  (P only)
  B2             per-world min(LP_K, LP_P) per option + R/D/X                  no  (combination executed as is)
  SEP-Cert       choice of the K-only and of the P-only controller;            yes; fallback P-choice, else
                 v33 registered fallback                                         K-choice, else X
  SEP-Cert-U     same two choices, higher certified utility                    yes
  B3             R, D, X + per-world min(LP_K, LP_P) per option                yes
  SEP-Select     union of the two single-side menus (R, D, X, LP_K, LP_P)      yes
  B4             SEP-Select + min-combination                                  yes
  B4mix-same     B4 + best certified mixture of ONE option's candidates        yes
  B4mix-cross    B4 + best certified mixture across options (outside CG-C's    yes
                 per-option candidate space: an additional empirical baseline)
  B5 = CG-C      R, D, X + joint LP per option (frozen v29)                    yes
  B6             B5 + A1-J second stage (same utility, joint risk)             yes
"""
from __future__ import annotations

import hashlib
from collections import defaultdict
from fractions import Fraction as F

from common import A, CG, FA, RP
import r2_methods as M
import exact_bland as EB

VERSION = "v32-r3-sep-1"
XOUT = FA.XOUT


def _cfg(code):
    km, sel, mode, eta = RP.METHODS_ALL[code][1]
    return A.Cfg(km, sel, mode, kappa=RP.KAPPA_MAIN, eta=eta)


def _okey():
    from fengine import ORDER
    order = dict(ORDER)
    for k in ("MIX", "MIXX"):
        order.setdefault(k, max(order.values()) + 1)
    return lambda it: (order.get(it[0], 99), it[1])


def _best(items, okey):
    return min(items, key=lambda it: (-it[3], okey(it)))


def _value(I, G, ex, U):
    return A.value(I, G, ex, U)


def menus(ctx, G, ti, st):
    """all candidate menus at one information set; every returned item carries its JOINT certification status."""
    I = ctx.I
    cfg = M.cfg_main()
    okey = _okey()
    r, opts = I.types[ti]
    base = I.agg(G)
    U = lambda o: A.U_eta(I, o, cfg.eta)                                            # noqa: E731
    cons = I.cons(G, r)
    groups = A.km2_groups(ctx, G, r)
    dD = A.use_D(I, cfg)

    def jcert(mech):
        ok, _, ex, cert = FA._cert(ctx, I, G, r, cons, groups, mech, cfg, True, True, True)
        return ok, ex

    Xm = {y: {XOUT: F(1)} for y in base}
    ok, ex = jcert(Xm)
    assert ok, "constant refusal must be jointly certified"
    X = ("X", -1, None, _value(I, G, ex, U), ex, r, ex)
    det, det_mechs = [X], {}
    per_opt = []
    for oi, u in enumerate(opts):
        mechs = {"R": {y: {("R", u, I.val[u][y]): F(1)} for y in base}}
        if dD:
            mechs["D"] = {y: {("D", u, I.cls[u][y]): F(1)} for y in base}
        for k, mm in mechs.items():
            ok, ex = jcert(mm)
            det_mechs[(k, oi)] = mm
            if ok:
                det.append((k, oi, u, _value(I, G, ex, U), ex, r, ex))
        allowed = {y: [("R", u, I.val[u][y])] + ([("D", u, I.cls[u][y])] if dD else []) + [XOUT] for y in base}
        _, mK, _, _ = FA.fast_lp_item(ctx, G, r, allowed, U, [], groups, cfg, FA.FAST, None, [Xm], (False, True, True))
        _, mP, _, _ = FA.fast_lp_item(ctx, G, r, allowed, U, cons, None, cfg, FA.FAST, None, [Xm], (True, False, False))
        mC = M.combine_min(mK, mP) if (mK is not None and mP is not None) else None
        per_opt.append((oi, u, mK, mP, mC, list(mechs.values())))
    # single-side controllers' own choices (their own menus and certification)
    choice = {}
    for side, code in (("K", "K2|IMM"), ("P", "P|IMM")):
        c2 = _cfg(code)
        items = FA.menu(ctx, G, ti, c2, None, FA.FAST)
        choice[side] = _best(items, okey)
    out = defaultdict(list)
    out["B1-K"] = [choice["K"]]
    out["B1-P"] = [choice["P"]]
    sc = []
    for side in ("P", "K"):                                     # registered v33 fallback order: P, then K, then X
        it = choice[side]
        ok, ex = jcert(it[6]) if it[0] != "X" else (True, it[6])
        st[f"sepcert_{side}_joint_ok_{ok}"] += 1
        if ok:
            sc.append((it[0], it[1], it[2], _value(I, G, ex, U), ex, r, ex))
    out["SEP-Cert"] = [sc[0] if sc else X]
    out["SEP-Cert-U"] = [_best(sc, okey)] if sc else [X]
    lpK, lpP, cmb, b2 = [], [], [], []
    pools = {}
    for oi, u, mK, mP, mC, dets in per_opt:
        pool = [Xm] + dets
        for tag, mm, lst in (("LPK", mK, lpK), ("LPP", mP, lpP), ("CMB", mC, cmb)):
            if mm is None:
                continue
            pool.append(mm)
            ok, ex = jcert(mm)
            st[f"{tag}_joint_ok_{ok}"] += 1
            if ok:
                lst.append(("LP", oi, u, _value(I, G, ex, U), ex, r, ex))
        if mC is not None:
            exC = A.final_channel(mC, cfg)
            b2.append(("LP", oi, u, _value(I, G, exC, U), exC, r, exC))
        pools[oi] = pool
    out["B2"] = det + b2
    out["B3"] = det + cmb
    out["SEP-Select"] = det + lpK + lpP
    out["B4"] = det + lpK + lpP + cmb
    same = []
    for oi, pool in pools.items():
        mx = M.best_mixture(ctx, G, r, cons, groups, cfg, [(m_, oi, None) for m_ in pool], U)
        if mx is not None:
            same.append(("MIX",) + mx[1:])
    out["B4mix-same"] = out["B4"] + same
    allpool = [(m_, oi, None) for oi, pool in pools.items() for m_ in pool]
    mx = M.best_mixture(ctx, G, r, cons, groups, cfg, allpool, U)
    out["B4mix-cross"] = out["B4mix-same"] + ([("MIXX",) + mx[1:]] if mx is not None else [])
    return out


def run_method(inst, name, policy=None):
    """multi-round tree of one method.  B5 / B6 / A1-* / CG-C-Lite / GP-C / TT-* are delegated to r2_methods / CG."""
    policy = policy or CG.MAIN
    if name in ("B5", "CG-C"):
        _, raw, s = CG.run(inst, policy)
        return raw["trees"], dict(s)
    if name in ("B6", "A1-J", "A1-K", "A1-P", "A1-Jmax"):
        return M.run_stage2(inst, {"B6": "A1J", "A1-J": "A1J", "A1-K": "A1K", "A1-P": "A1P", "A1-Jmax": "A1Jmax"}[name],
                            "fast")
    if name == "CG-C-Lite":
        return M.run_lite(inst)
    if name in ("B1-K", "B1-P"):                 # single-side controllers: their own menus and certification
        with CG.using(policy, CG.Stats()):
            _, raw = RP.run_method({"B1-K": "K2|IMM", "B1-P": "P|IMM"}[name], inst, "fast")
        return raw["trees"], {}
    okey = _okey()
    cfg = M.cfg_main()
    st = defaultdict(float)
    ctx = A.Ctx(inst)

    def chooser(G, ti):
        return _best(menus(ctx, G, ti, st)[name], okey)
    with CG.using(policy, CG.Stats()):
        trees, _ = FA.build_rec(ctx, inst.seq, cfg, chooser, FA.FStats())
    return trees, dict(st)


PD_METHODS = ("SEP-Cert", "SEP-Cert-U", "B3", "SEP-Select", "B4", "B4mix-same", "B4mix-cross")


def per_decision(inst):
    """along CG-C's own tree: per information set, visit probability (mass), best immediate utility of every
    certified method and of the uncertified B2 combination."""
    okey = _okey()
    cfg = M.cfg_main()
    st = defaultdict(float)
    ctx = A.Ctx(inst)
    log = []

    def chooser(G, ti):
        items = FA.menu(ctx, G, ti, cfg, None, FA.FAST)
        best = _best(items, okey)
        ms = menus(ctx, G, ti, st)
        row = {"t": len(next(iter(G))[1]), "mass": float(sum(G.values())), "B5": float(best[3])}
        for k in PD_METHODS + ("B2",):
            row[k] = float(max(it[3] for it in ms[k]))
        row["B5_kind"] = best[0]
        log.append(row)
        return best
    with CG.using(CG.MAIN, CG.Stats()):
        FA.build_rec(ctx, inst.seq, cfg, chooser, FA.FStats())
    return log, dict(st)


def infoset_consistency(inst, trees):
    """every node of one requester information set receives the same channel for its world (decision depends on
    the requester's information set only).  Returns number of violations."""
    I = inst.I
    bad = 0
    for t, ti in enumerate(inst.seq):
        r = I.types[ti][0]
        kids = defaultdict(lambda: defaultdict(F))
        for (y, h), w in trees[t + 1].items():
            kids[(y, h[:-1])][h[-1]] += w
        par = trees[t]
        chan = {}
        for (y, h), d in kids.items():
            z = par[(y, h)]
            chan[(y, h)] = {o: p / z for o, p in d.items()}
        groups = I.group(par, (r,))
        for G in groups.values():
            seen = {}
            for (y, h) in G:
                c = tuple(sorted(chan.get((y, h), {}).items(), key=repr))
                if y in seen and seen[y] != c:
                    bad += 1
                seen[y] = c
    return bad


def version_info():
    import r2_methods
    import inspect
    src = inspect.getsource(r2_methods) + open(__file__).read()
    return {"version": VERSION, "sha256_src": hashlib.sha256(src.encode()).hexdigest()[:16]}
