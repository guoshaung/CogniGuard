"""v32 development methods on top of the frozen v29 CG-C stack (no frozen file is modified).

Every v32 method keeps CG-C's certified feasible set: the frozen menu is built first (same rows, same exact
certification) and IMMEDIATE picks its best item a* with exact value U*.  A v32 method may then replace a* by a
different channel of the SAME option's polytope, found by a second-stage LP, ONLY IF that channel passes the
same exact certification (cert_cg on the executed channel, zero tolerance) and its exact value is >= U* - eps*|U*|
(eps = 0 means "numerically zero loss": exact loss <= 1e-5 relative, reported).  Otherwise a* is kept.
So safety (Safe_K caps, KM-v2, privacy) is exactly CG-C's; only the choice inside the feasible set changes.

Second-stage objectives (minimised), over comb views c ∋ r, their groups g ⊆ G, assets A, outputs o:
  A1  (eps=0)   Σ_{g,A,o} max_v P(Y_v, g, o) / b_v      cap-normalised vulnerability ("expected closeness to cap")
  A4  (eps)     Σ_{g,A,o} max_v P(Y_v, g, o)            Bayes vulnerability (cap-agnostic)
  A2  (eps)     max δ  s.t.  P(Y_v | g, o) <= b_v - δ for every (g, v) not already at its cap   (bisection)
Epigraph: t_{g,A,o} >= Σ_{y∈g∩Y_v} w_y x_{y,o} (/b_v) for every v; objective Σ t.  Linear in x (unnormalised
masses), so the second stage is an LP; the max over v is what makes it non-vacuous (a linear average of
posterior slack is constant by the martingale property).
"""
from __future__ import annotations

import time
from collections import defaultdict
from fractions import Fraction as F

import numpy as np
from scipy.optimize import linprog

from common import A, CG, FA, RP

RFC = FA.FastCfg(max_den=10 ** 12)   # rationalisation of second-stage float solutions

TIGHT = 1e-6          # rows tightened in the float solve so that rationalisation stays feasible (safety = exact cert)
ZERO_LOSS_REL = 1e-5  # "zero loss" acceptance band for eps = 0 (exact loss is recorded)


def option_lp(ctx, G, ti, cfg, oi):
    """the frozen LP of option oi at information set G (same rows as CG-C's LP item)."""
    I = ctx.I
    r, opts = I.types[ti]
    u = opts[oi]
    base = I.agg(G)
    U = lambda o: A.U_eta(I, o, cfg.eta)                                            # noqa: E731
    cons = I.cons(G, r)
    groups = A.km2_groups(ctx, G, r)
    dD = A.use_D(I, cfg)
    allowed = {y: [("R", u, I.val[u][y])] + ([("D", u, I.cls[u][y])] if dD else []) + [FA.XOUT] for y in base}
    xs, idx, c, A_eq, A_ub, xrow, wrow = CG.lp_rows_cg(ctx, G, r, allowed, U, cons, groups, cfg.kappa)
    return dict(r=r, U=U, cons=cons, groups=groups, allowed=allowed, xs=xs, idx=idx, c=c, A_eq=A_eq, A_ub=A_ub,
                xrow=xrow, wrow=wrow)


def _dense(rows, n):
    M = np.zeros((len(rows), n))
    for i, row in enumerate(rows):
        for j, v in row.items():
            M[i, j] = float(v)
    return M


def epigraph_terms(ctx, L, normalise):
    """[(list of (j, coef) per value v)] per (group, asset, output): t >= Σ_j coef_j x_j for each v."""
    caps = CG.cap_constraints(ctx, L["groups"])
    outs = sorted({o for y in L["xs"] for o in L["allowed"][y]}, key=repr)
    blocks = defaultdict(list)                       # (id(wy), asset, o) -> [ {j: coef} per v ]
    tid_of = {Yv: tid for tid, v, Yv in CG._ctx_cache(ctx)["vsets"]}
    for wy, Yv, cap in caps:
        for o in outs:
            row = {}
            for y, w in wy.items():
                j = L["idx"].get((y, o))
                if j is not None and y in Yv:
                    row[j] = float(w) / (float(cap) if normalise else 1.0)
            if row:
                blocks[(id(wy), tid_of[Yv], o)].append(row)
    return list(blocks.values())


def _solve(L, extra_ub, extra_b, obj_x, n_t, t_rows, U_lo):
    """min obj_x·x + Σ t  s.t. frozen rows (tightened), row sums = 1, c·x >= U_lo, t >= coef·x."""
    n = len(L["idx"])
    rows = FA.tightened(L["A_ub"], L["xrow"], L["wrow"], TIGHT, "all")
    Aub = _dense(rows, n + n_t) if rows else np.zeros((0, n + n_t))
    bub = np.zeros(len(rows))
    cvec = np.array([float(v) for v in L["c"]] + [0.0] * n_t)
    blocks = [Aub, -cvec[None, :]]
    bs = [bub, np.array([-U_lo])]
    if t_rows:
        T = np.zeros((len(t_rows), n + n_t))
        for i, (k, row) in enumerate(t_rows):
            for j, v in row.items():
                T[i, j] = v
            T[i, n + k] = -1.0
        blocks.append(T)
        bs.append(np.zeros(len(t_rows)))
    if extra_ub is not None:
        blocks.append(np.hstack([extra_ub, np.zeros((extra_ub.shape[0], n_t))]))
        bs.append(extra_b)
    Aeq = np.hstack([_dense(L["A_eq"], n), np.zeros((len(L["A_eq"]), n_t))])
    beq = np.ones(len(L["A_eq"]))
    obj = np.concatenate([obj_x, np.ones(n_t)])
    res = linprog(obj, A_ub=np.vstack(blocks), b_ub=np.concatenate(bs), A_eq=Aeq, b_eq=beq,
                  bounds=[(0, None)] * (n + n_t), method="highs-ds")
    return res


def _certify(ctx, G, cfg, L, xf):
    I = ctx.I
    x = FA.recon_round(np.asarray(xf[:len(L["idx"])]), L["xs"], L["idx"], L["allowed"], RFC)
    if x is None:
        return None
    mech = FA.to_mech(x, L["xs"], L["idx"], L["allowed"])
    ok, why, ex, cert = FA._cert(ctx, I, G, L["r"], L["cons"], L["groups"], mech, cfg, True, True, True)
    if not ok:
        return None
    return mech, ex, cert, A.value(I, G, cert, L["U"])


import exact_bland as EB  # noqa: E402  (frozen exact rational simplex, same as CG-C's tie rule)

A2_DELTAS = (F(1, 10), F(1, 20), F(1, 50), F(1, 100))


def _exact(L, Ulo, t_blocks, extra_rows):
    """exact rational second stage: maximise -Σt  s.t.  frozen rows (A_ub x <= 0), row sums = 1,
    c·x - s = Ulo (s >= 0), coef·x - t_k <= 0 per epigraph term, extra rows (x-part) <= 0.
    Returns the x-part (Fractions) or None if infeasible."""
    n = len(L["idx"])
    nt = len(t_blocks)
    N = n + nt + 1
    zero = F(0)
    A_ub, b_ub = [], []
    for row in L["A_ub"]:
        r = [zero] * N
        for j, v in row.items():
            r[j] = v
        A_ub.append(r)
        b_ub.append(zero)
    for k, blk in enumerate(t_blocks):
        for row in blk:
            r = [zero] * N
            for j, v in row.items():
                r[j] = v
            r[n + k] = F(-1)
            A_ub.append(r)
            b_ub.append(zero)
    for row in extra_rows:
        r = [zero] * N
        for j, v in row.items():
            r[j] = v
        A_ub.append(r)
        b_ub.append(zero)
    A_eq, b_eq = [], []
    for row in L["A_eq"]:
        r = [zero] * N
        for j, v in row.items():
            r[j] = v
        A_eq.append(r)
        b_eq.append(F(1))
    r = [zero] * N
    for j, v in enumerate(L["c"]):
        r[j] = v
    r[N - 1] = F(-1)
    A_eq.append(r)
    b_eq.append(Ulo)
    c = [zero] * n + [F(-1)] * nt + [zero]
    res = EB.lp_max(c, A_ub, b_ub, A_eq, b_eq)
    return None if res is None else res[1][:n]


def _exact_terms(ctx, L, normalise):
    """epigraph blocks with exact Fraction coefficients."""
    caps = CG.cap_constraints(ctx, L["groups"])
    outs = sorted({o for y in L["xs"] for o in L["allowed"][y]}, key=repr)
    tid_of = {Yv: tid for tid, v, Yv in CG._ctx_cache(ctx)["vsets"]}
    blocks = defaultdict(list)
    for wy, Yv, cap in caps:
        for o in outs:
            row = {}
            for y, w in wy.items():
                j = L["idx"].get((y, o))
                if j is not None and y in Yv:
                    row[j] = w / cap if normalise else w
            if row:
                blocks[(id(wy), tid_of[Yv], o)].append(row)
    return list(blocks.values())


def _cert_exact(ctx, G, cfg, L, x):
    mech = FA.to_mech(x, L["xs"], L["idx"], L["allowed"])
    ok, why, ex, cert = FA._cert(ctx, ctx.I, G, L["r"], L["cons"], L["groups"], mech, cfg, True, True, True)
    if not ok:
        return None, why
    return (mech, ex, cert, A.value(ctx.I, G, cert, L["U"])), None


def stage2(ctx, G, ti, cfg, best, kind, eps, st):
    """returns a replacement item tuple (same format as menu items) or None (keep best).  Exact rational LP,
    so eps = 0 is exactly zero utility loss."""
    if best[0] == "X" or best[3] == 0:
        return None
    t0 = time.process_time()
    L = option_lp(ctx, G, ti, cfg, best[1])
    Ustar = best[3]
    Ulo = Ustar * (1 - F(eps).limit_denominator(10 ** 6))
    x = None
    if kind in ("A1", "A4"):
        x = _exact(L, Ulo, _exact_terms(ctx, L, normalise=(kind == "A1")), [])
        st["lp2"] += 1
    elif kind == "A2":
        caps = [(wy, Yv, cap) for wy, Yv, cap in CG.cap_constraints(ctx, L["groups"])
                if sum(w for y, w in wy.items() if y in Yv) / sum(wy.values()) < cap]
        outs = sorted({o for y in L["xs"] for o in L["allowed"][y]}, key=repr)
        for d in A2_DELTAS:
            rows = []
            for wy, Yv, cap in caps:
                for o in outs:
                    row = {}
                    for y, w in wy.items():
                        j = L["idx"].get((y, o))
                        if j is not None:
                            row[j] = w * ((1 if y in Yv else 0) - (cap - d))
                    if row:
                        rows.append(row)
            x = _exact(L, Ulo, [], rows)
            st["lp2"] += 1
            if x is not None:
                st[f"A2_delta_{d}"] += 1
                break
    got, why = (None, "infeasible") if x is None else _cert_exact(ctx, G, cfg, L, x)
    st["t_stage2"] += time.process_time() - t0
    if got is None:
        st[f"stage2_keep_{why}"] += 1
        return None
    mech, ex, cert, val = got
    assert val >= Ulo, (val, Ulo)
    if cert == best[4]:
        st["stage2_same"] += 1
        return None
    st["stage2_used"] += 1
    st["stage2_loss_sum"] += float(Ustar - val)
    return ("LP2", best[1], best[2], val, cert, best[5], ex)


def make_chooser(ctx, cfg, kind, eps, st):
    from fengine import ORDER
    okey = lambda it: (ORDER[it[0]], it[1])                                                 # noqa: E731

    def chooser(G, ti):
        items = FA.menu(ctx, G, ti, cfg, None, FA.FAST)
        best = min(items, key=lambda it: (-it[3], okey(it)))
        st["decisions"] += 1
        if kind is None:
            return best
        alt = stage2(ctx, G, ti, cfg, best, kind, eps, st)
        return alt if alt is not None else best
    return chooser


def run_v32(inst, policy, kind=None, eps=0.0):
    """CG-C(policy) with an optional second stage. Returns (trees, stats)."""
    code = "J2|IMM"
    _, spec = RP.METHODS_ALL[code]
    km, sel, mode, eta = spec
    cfg = A.Cfg(km, sel, mode, kappa=RP.KAPPA_MAIN, eta=eta)
    assert not cfg.fail_rate and cfg.post_filter is None
    st = defaultdict(float)
    ctx = A.Ctx(inst)
    with CG.using(policy, CG.Stats()):
        trees, recs = FA.build_rec(ctx, inst.seq, cfg, make_chooser(ctx, cfg, kind, eps, st), FA.FStats())
    return trees, recs, dict(st)


# ------------------------------------------------------------------------------------------------ saturation decomposition
SAT_DELTA = F(1, 10 ** 6)          # "strictly below the cap" approximated by cap - 1e-6
SAT_LOSSES = (F(0), F(1, 100), F(5, 100), F(10, 100))


def new_saturation(ctx, groups, chan):
    """(g, v) pairs whose share is below the cap before the step and exactly AT the cap after some positive-
    probability output; returns list of (cap_kind, mass) with cap_kind in {abs, rel, both}."""
    pol = CG._STATE["policy"]
    out = []
    for c, ik, wy, pre, _ in groups:
        zg = sum(wy.values())
        for tid, v, Yv in CG._ctx_cache(ctx)["vsets"]:
            if not any(y in Yv for y in wy):
                continue
            p0 = CG.p0_of(ctx, c, ik, Yv)
            if p0 >= 1 or p0 == 0:
                continue
            cap = pol.cap(p0)
            if cap >= 1 or sum(wy[y] for y in wy if y in Yv) / zg >= cap:
                continue
            num, den = defaultdict(F), defaultdict(F)
            for y, w in wy.items():
                for o, p in chan[y].items():
                    if p:
                        den[o] += w * p
                        if y in Yv:
                            num[o] += w * p
            for o, d in den.items():
                if num[o] == cap * d:
                    a, rl = max(pol.theta, p0), pol.lam * p0
                    kind = "both" if a == rl else ("abs" if a < rl else "rel")
                    out.append((kind, d))
    return out


def avoidable(ctx, G, ti, cfg, best, st):
    """smallest registered utility loss at which some certified-feasible channel of the same option avoids every
    new saturation at this step; None if not avoidable even at 10 % (X avoids it at 100 % loss)."""
    L = option_lp(ctx, G, ti, cfg, best[1])
    caps = [(wy, Yv, cap) for wy, Yv, cap in CG.cap_constraints(ctx, L["groups"])
            if sum(w for y, w in wy.items() if y in Yv) / sum(wy.values()) < cap]
    outs = sorted({o for y in L["xs"] for o in L["allowed"][y]}, key=repr)
    rows = []
    for wy, Yv, cap in caps:
        for o in outs:
            row = {}
            for y, w in wy.items():
                j = L["idx"].get((y, o))
                if j is not None:
                    row[j] = w * ((1 if y in Yv else 0) - (cap - SAT_DELTA))
            if row:
                rows.append(row)
    for loss in SAT_LOSSES:
        st["lp_decomp"] += 1
        if _exact(L, best[3] * (1 - loss), [], rows) is not None:
            return loss
    return None


def avoidable_at(ctx, G, ti, cfg, best, loss, st):
    """(round 2) True if option best[1]'s certified LP polytope has a channel with utility >= best[3]*(1-loss)
    that keeps every non-saturated (group, value) strictly below its cap (cap - 1e-6)."""
    L = option_lp(ctx, G, ti, cfg, best[1])
    caps = [(wy, Yv, cap) for wy, Yv, cap in CG.cap_constraints(ctx, L["groups"])
            if sum(w for y, w in wy.items() if y in Yv) / sum(wy.values()) < cap]
    outs = sorted({o for y in L["xs"] for o in L["allowed"][y]}, key=repr)
    rows = []
    for wy, Yv, cap in caps:
        for o in outs:
            row = {}
            for y, w in wy.items():
                j = L["idx"].get((y, o))
                if j is not None:
                    row[j] = w * ((1 if y in Yv else 0) - (cap - SAT_DELTA))
            if row:
                rows.append(row)
    st["lp_decomp"] += 1
    return _exact(L, best[3] * (1 - loss), [], rows) is not None


def make_decomp_chooser(ctx, cfg, st, log):
    from fengine import ORDER
    okey = lambda it: (ORDER[it[0]], it[1])                                                 # noqa: E731

    def chooser(G, ti):
        items = FA.menu(ctx, G, ti, cfg, None, FA.FAST)
        best = min(items, key=lambda it: (-it[3], okey(it)))
        r = ctx.I.types[ti][0]
        sat = new_saturation(ctx, A.km2_groups(ctx, G, r), best[4])
        if sat:
            loss = avoidable(ctx, G, ti, cfg, best, st) if best[0] != "X" else None
            log.append({"mass": float(sum(G.values())), "item": best[0], "U": float(best[3]),
                        "kinds": sorted({k for k, _ in sat}), "avoid_loss": None if loss is None else float(loss)})
        return best
    return chooser


def run_decomp(inst, policy):
    _, spec = RP.METHODS_ALL["J2|IMM"]
    km, sel, mode, eta = spec
    cfg = A.Cfg(km, sel, mode, kappa=RP.KAPPA_MAIN, eta=eta)
    st, log = defaultdict(float), []
    ctx = A.Ctx(inst)
    with CG.using(policy, CG.Stats()):
        trees, _ = FA.build_rec(ctx, inst.seq, cfg, make_decomp_chooser(ctx, cfg, st, log), FA.FStats())
    return trees, log, dict(st)
