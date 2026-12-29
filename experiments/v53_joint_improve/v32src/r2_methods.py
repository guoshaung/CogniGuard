# Copied verbatim from commit 39237331, experiments/v32_algorithm_enhancement/r2_methods.py (V53: read-only reuse; only this header line added).
"""v32 round-2 methods on top of the frozen v29 CG-C stack (no frozen file is modified).

1. CG-C-Lite      κ rows dropped ONLY when implied by a cap row of the same LP (row-wise implication check);
                  certification unchanged (p_ok + k2_ok + cap_ok on the executed channel).
2. Fast stage 2   float candidate (HiGHS) -> exact active-set recovery -> exact checks (feasibility of every frozen
                  row, utility >= U*, guards) -> exact certification; fallback: support-restricted exact simplex ->
                  keep CG-C's choice a*.  Exact skip rule: a* already attains the stage-2 lower bound.
3. Objectives     A1-K (round-1 cap-normalised vulnerability), A1-P (privacy normalised excess vulnerability),
                  A1-J (½ K + ½ P normalised excess, per-step Pareto guard), A1-Jmax (max of the two, same guard).
4. Joint-synthesis ablation menus B2/B3/B4/B4mix (B1 = K2|IMM, P|IMM; B5 = CG-C; B6 = CG-C + A1-J).
"""
from __future__ import annotations

import time
from collections import defaultdict
from fractions import Fraction as F

import numpy as np
from scipy.optimize import linprog

from common import A, CG, FA, RP
import exact_bland as EB

XOUT = FA.XOUT
TOL = 1e-9
FAULT = None          # round 3, tests only: f(x_float) -> x_float' injected after the float stage-2 solve


# ================================================================================================ 1. CG-C-Lite
LITE = defaultdict(int)


def lp_rows_lite(ctx, G, r, allowed, U, cons, groups, kappa):
    pol = CG._STATE["policy"]
    assert pol.possibilistic and pol.kappa_rows is None
    xs, idx, c, A_eq, A_ub, xrow, wrow = CG._ORIG["lp_rows"](ctx, G, r, allowed, U, cons, None, kappa)
    if groups is None:
        return xs, idx, c, A_eq, A_ub, xrow, wrow
    caps = CG.cap_constraints(ctx, groups)
    by_g = defaultdict(list)
    for wy, Yv, cap in caps:
        by_g[id(wy)].append((Yv, cap))
    outs = sorted({o for y in xs for o in allowed[y]}, key=repr)
    rows_seen = set()
    for _, _, wy, pre, broken in groups:                       # copy of the frozen [L11] loop + implication test
        if broken:
            ctx.invariant_breaks += 1
            raise A.InvariantError("group already carries a new reconstruction")
        supp = frozenset(wy)
        zg = sum(wy.values())
        for wi, sets in enumerate(ctx.comp):
            if wi in pre:
                continue
            for _, YA in sets:
                inter = supp & YA
                if not inter:
                    continue
                if supp <= YA:
                    ctx.invariant_breaks += 1
                    raise A.InvariantError("compiled witness covers the support but closure does not")
                k_eff = max(kappa, sum(wy[y] for y in inter) / zg)
                implied = any(inter <= Yv and cap <= k_eff for Yv, cap in by_g[id(wy)])
                for o in outs:
                    em = [y for y in wy if (y, o) in idx]
                    if not any(y in YA for y in em):
                        continue
                    row, wr = {}, {}
                    for y in em:
                        row[idx[(y, o)]] = wy[y] * ((1 if y in YA else 0) - k_eff)
                        wr[idx[(y, o)]] = wy[y]
                    key = tuple(sorted(row.items()))
                    if key in rows_seen:
                        continue
                    rows_seen.add(key)
                    if implied:
                        LITE["kappa_dropped"] += 1
                        continue
                    LITE["kappa_kept"] += 1
                    A_ub.append(row)
                    xrow.append(o == XOUT)
                    wrow.append((wr, "kappa"))
    seen = set()
    for wy, Yv, cap in caps:                                    # cap rows exactly as lp_rows_cg
        for o in outs:
            em = [y for y in wy if (y, o) in idx]
            if not any(y in Yv for y in em):
                continue
            row, wr = {}, {}
            for y in em:
                row[idx[(y, o)]] = wy[y] * ((1 if y in Yv else 0) - cap)
                wr[idx[(y, o)]] = wy[y]
            key = tuple(sorted(row.items()))
            if key in seen:
                continue
            seen.add(key)
            A_ub.append(row)
            xrow.append(o == XOUT)
            wrow.append((wr, "kappa"))
    return xs, idx, c, A_eq, A_ub, xrow, wrow


class lite_rows:
    """inside CG.using(MAIN): swap the LP row builder (both the float path and the exact Bland replica)."""
    def __enter__(self):
        self.old = (FA.lp_rows, CG.lp_rows_cg)
        FA.lp_rows = lp_rows_lite
        CG.lp_rows_cg = lp_rows_lite
        return self

    def __exit__(self, *a):
        FA.lp_rows, CG.lp_rows_cg = self.old


# ================================================================================================ helpers
def option_lp(ctx, G, ti, cfg, oi):
    I = ctx.I
    r, opts = I.types[ti]
    u = opts[oi]
    base = I.agg(G)
    U = lambda o: A.U_eta(I, o, cfg.eta)                                            # noqa: E731
    cons = I.cons(G, r)
    groups = A.km2_groups(ctx, G, r)
    dD = A.use_D(I, cfg)
    allowed = {y: [("R", u, I.val[u][y])] + ([("D", u, I.cls[u][y])] if dD else []) + [XOUT] for y in base}
    xs, idx, c, A_eq, A_ub, xrow, wrow = FA.lp_rows(ctx, G, r, allowed, U, cons, groups, cfg.kappa)
    outs = sorted({o for y in xs for o in allowed[y]}, key=repr)
    return dict(r=r, U=U, cons=cons, groups=groups, allowed=allowed, xs=xs, idx=idx, c=c, A_eq=A_eq, A_ub=A_ub,
                outs=outs, n=len(idx))


def x_of(L, mech):
    x = [F(0)] * L["n"]
    for (y, o), j in L["idx"].items():
        x[j] = mech.get(y, {}).get(o, F(0))
    return x


def in_option(L, mech):
    """mech uses only columns of this option's LP (else stage 2 cannot represent it)."""
    return all(o in L["allowed"][y] for y, d in mech.items() for o, p in d.items() if p)


def dot(row, x):
    return sum((v * x[j] for j, v in row.items() if x[j]), F(0))


# ================================================================================================ 2. risk units
def k_units(ctx, L):
    """knowledge units (view c, group, asset tid): [(rows per value {j: w}, M_g, V0, B, pairkey)] for A1-J,
    and the round-1 A1-K blocks."""
    pol = CG._STATE["policy"]
    vsets = CG._ctx_cache(ctx)["vsets"]
    units = []
    for c, ik, wy, pre, _ in L["groups"]:
        Mg = sum(wy.values())
        bytid = defaultdict(list)
        for tid, v, Yv in vsets:
            m = sum((w for y, w in wy.items() if y in Yv), F(0))
            if m == 0:
                continue
            p0 = CG.p0_of(ctx, c, ik, Yv)
            cap = pol.cap(p0) if 0 < p0 < 1 else F(1)
            bytid[tid].append((Yv, m, min(cap, F(1))))
        for tid, lst in bytid.items():
            V0 = max(m for _, m, _ in lst) / Mg
            B = max(b for _, _, b in lst)
            if B <= V0:
                continue
            units.append({"side": "K", "pair": (c, tid), "Mg": Mg, "V0": V0, "B": B,
                          "sets": [(Yv, wy) for Yv, _, _ in lst]})
    return units


def p_units(ctx, L):
    I = ctx.I
    units = []
    for c, b in L["cons"]:
        Mg = sum(b.values())
        thr = I.thr(b)
        ms = defaultdict(F)
        for y, w in b.items():
            ms[I.sec[y]] += w
        V0 = max(ms.values()) / Mg
        if thr <= V0:
            continue
        units.append({"side": "P", "pair": (c,), "Mg": Mg, "V0": V0, "B": thr,
                      "sets": [(frozenset(y for y in b if I.sec[y] == s), b) for s in ms]})
    return units


def unit_rows(L, u):
    """per output o: list of rows (one per value): {j: w_y} for y in value set ∩ group with column (y, o)."""
    out = []
    for o in L["outs"]:
        rows = []
        for Yv, wy in u["sets"]:
            row = {L["idx"][(y, o)]: w for y, w in wy.items() if y in Yv and (y, o) in L["idx"]}
            if row:
                rows.append(row)
        if rows:
            out.append(rows)
    return out


def side_coefs(units):
    """coefficient of Σ_o t_{u,o} in the side's mean normalised excess; constant offset."""
    npairs = len({u["pair"] for u in units})
    out = []
    const = F(0)
    for u in units:
        MG = u["MG"]
        a = F(1) / (npairs * MG * (u["B"] - u["V0"]))
        out.append(a)
        const -= u["Mg"] / MG * u["V0"] / (u["B"] - u["V0"]) / npairs
    return out, const


def exact_side(L, units, coefs, const, x):
    val = const
    for u, a in zip(units, coefs):
        for rows in unit_rows(L, u):
            val += a * max(dot(r, x) for r in rows)
    return val


def a1k_blocks(ctx, L):
    """round-1 A1 objective blocks (weight, rows per value {j: w/cap}) per (group, asset, output), identical blocks
    merged with multiplicity weight (lossless); and the exact lower bound Σ_{group,asset} max_v mass(v)/cap_v
    (valid because Σ_o max_v >= max_v Σ_o and every world's outputs sum to 1)."""
    caps = CG.cap_constraints(ctx, L["groups"])
    tid_of = {Yv: tid for tid, v, Yv in CG._ctx_cache(ctx)["vsets"]}
    blocks = defaultdict(list)
    unit_best = defaultdict(F)
    for wy, Yv, cap in caps:
        key_u = (id(wy), tid_of[Yv])
        unit_best[key_u] = max(unit_best[key_u], sum((w for y, w in wy.items() if y in Yv), F(0)) / cap)
        for o in L["outs"]:
            row = {L["idx"][(y, o)]: w / cap for y, w in wy.items() if y in Yv and (y, o) in L["idx"]}
            if row:
                blocks[(id(wy), tid_of[Yv], o)].append(row)
    merged = defaultdict(F)
    for rows in blocks.values():
        key = tuple(sorted(tuple(sorted(r.items())) for r in rows))
        merged[key] += 1
    return [(w, [dict(r) for r in key]) for key, w in merged.items()], sum(unit_best.values(), F(0))


# ================================================================================================ 3. stage-2 solver
def build_problem(ctx, L, kind, a_x):
    """returns blocks [(objective weight, rows)], guards [(list of (block index, coef), bound)], lower bound, info."""
    if kind == "A1K":
        blocks, lb = a1k_blocks(ctx, L)
        return blocks, [], lb, {}
    ku, pu = k_units(ctx, L), p_units(ctx, L)
    MG = sum(L["_base"].values())
    for u in ku + pu:
        u["MG"] = MG
    kc, kconst = side_coefs(ku) if ku else ([], F(0))
    pc, pconst = side_coefs(pu) if pu else ([], F(0))
    wK, wP = {"A1P": (F(0), F(1)), "A1J": (F(1, 2), F(1, 2)), "A1Jmax": (F(0), F(0))}[kind]
    blocks, kidx, pidx = [], [], []
    lb = F(0)
    for side, us, cs, wS, idxl in (("K", ku, kc, wK, kidx), ("P", pu, pc, wP, pidx)):
        for u, a in zip(us, cs):
            lb += wS * a * max(sum(wy[y] for y in Yv if y in wy) for Yv, wy in u["sets"])
            for rows in unit_rows(L, u):
                idxl.append((len(blocks), a))
                blocks.append((wS * a, rows))
    if kind == "A1P":
        blocks = [b for b in blocks if b[0]]
    guards = []
    info = {"nK": len(ku), "nP": len(pu)}
    if kind in ("A1J", "A1Jmax"):
        eK = exact_side(L, ku, kc, kconst, a_x) if ku else F(0)
        eP = exact_side(L, pu, pc, pconst, a_x) if pu else F(0)
        info.update(eK0=eK, eP0=eP)
        if ku:
            guards.append((kidx, eK - kconst))
        if pu:
            guards.append((pidx, eP - pconst))
        if kind == "A1Jmax":
            info["zmax"] = (kidx, kconst, pidx, pconst)
            lb = None
    return blocks, guards, lb, info


def L_base(L):
    return L["_base"]


def objective(blocks, x):
    return sum((w * max(dot(r, x) for r in rows) for w, rows in blocks), F(0))


def float_stage2(L, blocks, guards, Ustar, zmax):
    n, nb = L["n"], len(blocks)
    nz = 1 if zmax else 0
    N = n + nb + nz
    rows_ub, b_ub = [], []
    for row in L["A_ub"]:
        s = float(max(abs(v) for v in row.values())) or 1.0
        rr = np.zeros(N)
        for j, v in row.items():
            rr[j] = float(v) / s
        rows_ub.append(rr)
        b_ub.append(0.0)
    for k, (w, rows) in enumerate(blocks):
        for row in rows:
            rr = np.zeros(N)
            for j, v in row.items():
                rr[j] = float(v)
            rr[n + k] = -1.0
            rows_ub.append(rr)
            b_ub.append(0.0)
    for idxs, bound in guards:
        rr = np.zeros(N)
        for k, a in idxs:
            rr[n + k] += float(a)
        rows_ub.append(rr)
        b_ub.append(float(bound) + 1e-12)
    if zmax:
        kidx, kconst, pidx, pconst = zmax
        for idxs, const in ((kidx, kconst), (pidx, pconst)):
            if not idxs:
                continue
            rr = np.zeros(N)
            for k, a in idxs:
                rr[n + k] += float(a)
            rr[N - 1] = -1.0
            rows_ub.append(rr)
            b_ub.append(-float(const))
    rows_eq, b_eq = [], []
    for row in L["A_eq"]:
        rr = np.zeros(N)
        for j, v in row.items():
            rr[j] = float(v)
        rows_eq.append(rr)
        b_eq.append(1.0)
    rr = np.zeros(N)
    for j, v in enumerate(L["c"]):
        rr[j] = float(v)
    rows_eq.append(rr)
    b_eq.append(float(Ustar))
    obj = np.zeros(N)
    for k, (w, _) in enumerate(blocks):
        obj[n + k] = float(w)
    if zmax:
        obj[N - 1] = 1.0
    res = linprog(obj, A_ub=np.array(rows_ub) if rows_ub else None, b_ub=np.array(b_ub) if b_ub else None,
                  A_eq=np.array(rows_eq), b_eq=np.array(b_eq), bounds=(0, None), method="highs-ds")
    return res


def recover(L, blocks, res, Ustar):
    """exact active-set recovery of x from the float stage-2 solution (unknowns: x on its support, all t)."""
    n, nb = L["n"], len(blocks)
    xf = np.asarray(res.x)
    supp = [j for j in range(n) if xf[j] > TOL]
    sset = set(supp)
    eqs = []
    for row in L["A_eq"]:
        eqs.append(({j: v for j, v in row.items() if j in sset and v}, F(1)))
    eqs.append(({j: L["c"][j] for j in supp if L["c"][j]}, Ustar))
    slack = np.asarray(res.ineqlin.residual) if res.ineqlin is not None else np.zeros(0)
    m0 = len(L["A_ub"])
    for i, row in enumerate(L["A_ub"]):
        if slack[i] <= TOL:
            eqs.append(({j: v for j, v in row.items() if j in sset and v}, F(0)))
    i = m0
    for k, (w, rows) in enumerate(blocks):
        for row in rows:
            if slack[i] <= TOL:
                d = {j: v for j, v in row.items() if j in sset and v}
                d[n + k] = F(-1)
                eqs.append((d, F(0)))
            i += 1
    unk = len(supp) + nb
    piv = FA.eliminate(eqs, unk)
    pivset = {pv for pv, _, _ in piv}
    vals = {}
    for j in supp + [n + k for k in range(nb)]:
        if j not in pivset:
            vals[j] = F(float(xf[j])).limit_denominator(10 ** 9)
    for pv, prow, prhs in piv:
        vals[pv] = prhs - sum((v * vals.get(j, F(0)) for j, v in prow.items() if j != pv), F(0))
    x = [F(0)] * n
    for j in supp:
        x[j] = vals.get(j, F(0))
    return x


def exact_restricted(L, blocks, guards, Ustar, cols, zmax):
    """exact rational stage 2 on the columns `cols` (other x fixed at 0); empty rows dropped."""
    cset = sorted(cols)
    pos = {j: i for i, j in enumerate(cset)}
    n2, nb = len(cset), len(blocks)
    nz = 1 if zmax else 0
    N = n2 + nb + nz + 1                                   # last = utility slack
    zero = F(0)
    A_ub, b_ub, A_eq, b_eq = [], [], [], []

    def mk(d):
        r = [zero] * N
        for j, v in d.items():
            r[j] = v
        return r
    for row in L["A_ub"]:
        d = {pos[j]: v for j, v in row.items() if j in pos}
        if d and any(v > 0 for v in d.values()):
            A_ub.append(mk(d))
            b_ub.append(zero)
    for k, (w, rows) in enumerate(blocks):
        for row in rows:
            d = {pos[j]: v for j, v in row.items() if j in pos}
            if d:
                d[n2 + k] = F(-1)
                A_ub.append(mk(d))
                b_ub.append(zero)
    for idxs, bound in guards:
        d = defaultdict(F)
        for k, a in idxs:
            d[n2 + k] += a
        A_ub.append(mk(d))
        b_ub.append(bound)                                  # bound >= 0 (sum of non-negative terms at a*)
    if zmax:
        kidx, kconst, pidx, pconst = zmax
        for idxs, const in ((kidx, kconst), (pidx, pconst)):
            if not idxs:
                continue
            d = defaultdict(F)
            for k, a in idxs:
                d[n2 + k] += a
            d[n2 + nb] = F(-1)
            if const <= 0:                                   # Σ a t - z <= -const  (rhs >= 0)
                A_ub.append(mk(d))
                b_ub.append(-const)
            else:
                return None
    for row in L["A_eq"]:
        d = {pos[j]: v for j, v in row.items() if j in pos}
        if not d:
            return None
        A_eq.append(mk(d))
        b_eq.append(F(1))
    d = {pos[j]: L["c"][j] for j in cset if L["c"][j]}
    d[N - 1] = F(-1)
    A_eq.append(mk(d))
    b_eq.append(Ustar)
    c = [zero] * N
    for k, (w, _) in enumerate(blocks):
        c[n2 + k] = -w
    if zmax:
        c[n2 + nb] = F(-1)
    res = EB.lp_max(c, A_ub, b_ub, A_eq, b_eq)
    if res is None:
        return None
    x = [F(0)] * L["n"]
    for j, i in pos.items():
        x[j] = res[1][i]
    return x


def check_exact(L, x, Ustar, guards, blocks):
    if any(v < 0 for v in x):
        return "neg"
    if any(dot(row, x) != 1 for row in L["A_eq"]):
        return "rowsum"
    if any(dot(row, x) > 0 for row in L["A_ub"]):
        return "row"
    if sum((L["c"][j] * x[j] for j in range(L["n"])), F(0)) < Ustar:
        return "utility"
    for idxs, bound in guards:
        if sum((a * max(dot(r, x) for r in blocks[k][1]) for k, a in idxs), F(0)) > bound:
            return "guard"
    return None


def cert_x(ctx, G, cfg, L, x):
    mech = FA.to_mech(x, L["xs"], L["idx"], L["allowed"])
    ok, why, ex, cert = FA._cert(ctx, ctx.I, G, L["r"], L["cons"], L["groups"], mech, cfg, True, True, True)
    return (mech, ex, cert) if ok else None


def stage2(ctx, G, ti, cfg, best, kind, st, mode="fast"):
    """replacement item or None (keep a*).  mode: fast (float+recovery, fallback restricted exact), exact (round 1:
    full exact simplex), fastonly (no exact fallback)."""
    if best[0] == "X" or best[3] == 0:
        st["s2_skip_X_or_zero"] += 1
        return None
    t0 = time.process_time()
    L = option_lp(ctx, G, ti, cfg, best[1])
    L["_base"] = ctx.I.agg(G)
    if not in_option(L, best[4]):
        st["s2_skip_not_option"] += 1
        return None
    ax = x_of(L, best[4])
    Ustar = sum((L["c"][j] * ax[j] for j in range(L["n"])), F(0))
    blocks, guards, lb, info = build_problem(ctx, L, kind, ax)
    if not blocks:
        st["s2_skip_noblocks"] += 1
        st["t_s2"] += time.process_time() - t0
        return None
    zmax = info.get("zmax")

    def obj_of(x):
        if not zmax:
            return objective(blocks, x)
        kidx, kconst, pidx, pconst = zmax
        vals = []
        for idxs, const in ((kidx, kconst), (pidx, pconst)):
            if idxs:
                vals.append(const + sum((a * max(dot(r, x) for r in blocks[k][1]) for k, a in idxs), F(0)))
        return max(vals) if vals else F(0)
    obj0 = obj_of(ax)
    # exact skip rule: per block, max_v row·x >= 0; per unit, Σ_o max_v >= max_v Σ_o (fixed masses).  We use the
    # simpler sufficient test: a* is optimal for stage 2 if its objective equals the unit-level lower bound.
    if lb is not None and obj0 <= lb:
        st["s2_skip_lb"] += 1
        st["t_s2"] += time.process_time() - t0
        return None
    x, how = None, None
    if mode == "exact":
        x = exact_restricted(L, blocks, guards, Ustar, range(L["n"]), zmax)
        how = "exact_full"
    else:
        try:
            res = float_stage2(L, blocks, guards, Ustar, zmax)
        except Exception:                                               # noqa: BLE001
            res = None
        if res is not None and res.status == 0 and FAULT is not None:
            res.x = FAULT(np.asarray(res.x))
            st["s2_fault_injected"] += 1
        if res is not None and res.status == 0:
            try:
                x = recover(L, blocks, res, Ustar)
            except Exception:                                           # noqa: BLE001
                x = None
            how = "recover"
            if x is not None and check_exact(L, x, Ustar, guards, blocks) is not None:
                st["s2_recover_fail_" + check_exact(L, x, Ustar, guards, blocks)] += 1
                x = None
            if x is None and mode == "fast":
                supp = {j for j in range(L["n"]) if res.x[j] > TOL} | {j for j in range(L["n"]) if ax[j]}
                x = exact_restricted(L, blocks, guards, Ustar, supp, zmax)
                how = "exact_restricted"
        else:
            st["s2_float_fail"] += 1
    if x is not None and check_exact(L, x, Ustar, guards, blocks) is not None:
        st["s2_exactcheck_fail"] += 1
        x = None
    got = cert_x(ctx, G, cfg, L, x) if x is not None else None
    st["t_s2"] += time.process_time() - t0
    if got is None:
        st["s2_keep_astar"] += 1
        return None
    obj1 = obj_of(x)
    if obj1 >= obj0:
        st["s2_noimprove"] += 1
        return None
    mech, ex, cert = got
    val = A.value(ctx.I, G, cert, L["U"])
    assert val >= best[3], (val, best[3])
    st["s2_used_" + how] += 1
    st["s2_gain"] += float(obj0 - obj1)
    return ("LP2", best[1], best[2], val, cert, best[5], ex)


# ================================================================================================ chooser / runner
def make_chooser(ctx, cfg, kind, st, mode="fast"):
    from fengine import ORDER
    okey = lambda it: (ORDER[it[0]], it[1])                                                 # noqa: E731

    def chooser(G, ti):
        items = FA.menu(ctx, G, ti, cfg, None, FA.FAST)
        best = min(items, key=lambda it: (-it[3], okey(it)))
        st["decisions"] += 1
        if kind is None:
            return best
        alt = stage2(ctx, G, ti, cfg, best, kind, st, mode)
        return alt if alt is not None else best
    return chooser


def cfg_main():
    _, spec = RP.METHODS_ALL["J2|IMM"]
    km, sel, mode, eta = spec
    return A.Cfg(km, sel, mode, kappa=RP.KAPPA_MAIN, eta=eta)


def run_stage2(inst, kind, mode="fast", lite=False):
    cfg = cfg_main()
    st = defaultdict(float)
    ctx = A.Ctx(inst)
    with CG.using(CG.MAIN, CG.Stats()):
        if lite:
            with lite_rows():
                trees, _ = FA.build_rec(ctx, inst.seq, cfg, make_chooser(ctx, cfg, kind, st, mode), FA.FStats())
        else:
            trees, _ = FA.build_rec(ctx, inst.seq, cfg, make_chooser(ctx, cfg, kind, st, mode), FA.FStats())
    return trees, dict(st)


def run_lite(inst):
    LITE.clear()
    with CG.using(CG.MAIN, CG.Stats()):
        with lite_rows():
            _, raw = RP.run_method("J2|IMM", inst, "fast")
    return raw["trees"], dict(LITE)


# ================================================================================================ 4. joint-synthesis menus
def _cert_joint(ctx, G, r, cons, groups, cfg, mech):
    return FA._cert(ctx, ctx.I, G, r, cons, groups, mech, cfg, True, True, True)


def combine_min(mK, mP):
    out = {}
    for y in mK:
        d = {}
        for o in set(mK[y]) | set(mP[y]):
            if o == XOUT:
                continue
            p = min(mK[y].get(o, F(0)), mP[y].get(o, F(0)))
            if p:
                d[o] = p
        rest = 1 - sum(d.values())
        if rest:
            d[XOUT] = rest
        out[y] = d
    return out


def b_menu(ctx, G, ti, cfg, st):
    """returns dict variant -> list of items (same tuple format) for B2, B3, B4, B4mix (B5 = frozen menu)."""
    I = ctx.I
    r, opts = I.types[ti]
    base = I.agg(G)
    U = lambda o: A.U_eta(I, o, cfg.eta)                                            # noqa: E731
    cons = I.cons(G, r)
    groups = A.km2_groups(ctx, G, r)
    dD = A.use_D(I, cfg)
    Xmech = {y: {XOUT: F(1)} for y in base}
    ok, _, ex, cert = _cert_joint(ctx, G, r, cons, groups, cfg, Xmech)
    assert ok
    xitem = ("X", -1, None, A.value(I, G, cert, U), cert, r, ex)
    det, b2, b3, b4, pool = [xitem], [], [], [], [(Xmech, -1, None)]
    for oi, u in enumerate(opts):
        Rm = {y: {("R", u, I.val[u][y]): F(1)} for y in base}
        Dm = {y: {("D", u, I.cls[u][y]): F(1)} for y in base}
        for kind, mech in (("R", Rm), ("D", Dm)) if dD else (("R", Rm),):
            ok, _, ex, cert = _cert_joint(ctx, G, r, cons, groups, cfg, mech)
            if ok:
                det.append((kind, oi, u, A.value(I, G, cert, U), cert, r, ex))
            pool.append((mech, oi, u))
        allowed = {y: [("R", u, I.val[u][y])] + ([("D", u, I.cls[u][y])] if dD else []) + [XOUT] for y in base}
        partners = [Xmech]
        _, mK, _, _ = FA.fast_lp_item(ctx, G, r, allowed, U, [], groups, cfg, FA.FAST, None, partners,
                                      (False, True, True))
        _, mP, _, _ = FA.fast_lp_item(ctx, G, r, allowed, U, cons, None, cfg, FA.FAST, None, partners,
                                      (True, False, False))
        cands = []
        if mK is not None:
            cands.append(("LPK", mK))
        if mP is not None:
            cands.append(("LPP", mP))
        if mK is not None and mP is not None:
            mC = combine_min(mK, mP)
            cands.append(("CMB", mC))
            exC = A.final_channel(mC, cfg)
            b2.append(("LP", oi, u, A.value(I, G, exC, U), exC, r, exC))            # executed without joint cert
        for tag, m in cands:
            pool.append((m, oi, u))
            ok, _, ex, cert = _cert_joint(ctx, G, r, cons, groups, cfg, m)
            st[f"B_{tag}_cert_{ok}"] += 1
            if ok:
                it = ("LP", oi, u, A.value(I, G, cert, U), cert, r, ex)
                b4.append(it)
                if tag == "CMB":
                    b3.append(it)
    mix = best_mixture(ctx, G, r, cons, groups, cfg, pool, U)
    out = {"B2": det + b2, "B3": det + b3, "B4": det + b4, "B4mix": det + b4 + ([mix] if mix else [])}
    return out


def best_mixture(ctx, G, r, cons, groups, cfg, pool, U):
    """max utility over the convex hull of the independent candidates (all options' R/D, LP_K, LP_P, CMB, X)
    intersected with the joint constraint rows; exact LP over mixture weights; executed only if certified.
    The joint rows are the CG-C LP rows written over the full output alphabet (privacy rows + κ rows + cap rows)."""
    I = ctx.I
    base = I.agg(G)
    allowed = defaultdict(set)
    for m, _, _ in pool:
        for y, d in m.items():
            allowed[y] |= {o for o, p in d.items() if p}
    allowed = {y: sorted(allowed[y], key=repr) for y in base}
    xs, idx, c, A_eq, A_ub, _, _ = FA.lp_rows(ctx, G, r, allowed, U, cons, groups, cfg.kappa)
    k = len(pool)
    cols = []
    for m, _, _ in pool:
        x = [F(0)] * len(idx)
        for (y, o), j in idx.items():
            x[j] = m[y].get(o, F(0))
        cols.append(x)
    zero = F(0)
    Aub = []
    for row in A_ub:
        Aub.append([dot(row, cols[i]) for i in range(k)])
    cvec = [dot(dict(enumerate(c)), cols[i]) for i in range(k)]
    res = EB.lp_max(cvec, Aub, [zero] * len(Aub), [[F(1)] * k], [F(1)])
    if res is None:
        return None
    lam = res[1]
    mech = defaultdict(lambda: defaultdict(F))
    for i, (m, _, _) in enumerate(pool):
        if lam[i]:
            for y, d in m.items():
                for o, p in d.items():
                    mech[y][o] += lam[i] * p
    mech = {y: {o: p for o, p in d.items() if p} for y, d in mech.items()}
    ok, _, ex, cert = _cert_joint(ctx, G, r, cons, groups, cfg, mech)
    if not ok:
        return None
    return ("MIX", -2, None, A.value(I, G, cert, U), cert, r, ex)


def run_b(inst, variant):
    """multi-round tree of one ablation variant (B2, B3, B4, B4mix)."""
    from fengine import ORDER
    order = dict(ORDER)
    order.setdefault("MIX", max(order.values()) + 1)
    okey = lambda it: (order.get(it[0], 99), it[1])                                       # noqa: E731
    cfg = cfg_main()
    st = defaultdict(float)
    ctx = A.Ctx(inst)

    def chooser(G, ti):
        items = b_menu(ctx, G, ti, cfg, st)[variant]
        return min(items, key=lambda it: (-it[3], okey(it)))
    with CG.using(CG.MAIN, CG.Stats()):
        trees, _ = FA.build_rec(ctx, inst.seq, cfg, chooser, FA.FStats())
    return trees, dict(st)


def per_decision_compare(inst):
    """along CG-C's own tree: at each information set, best utility of B3, B4, B4mix menus vs B5 (frozen menu)."""
    from fengine import ORDER
    okey = lambda it: (ORDER.get(it[0], 99), it[1])                                       # noqa: E731
    cfg = cfg_main()
    st = defaultdict(float)
    ctx = A.Ctx(inst)
    log = []

    def chooser(G, ti):
        items = FA.menu(ctx, G, ti, cfg, None, FA.FAST)
        best = min(items, key=lambda it: (-it[3], okey(it)))
        bm = b_menu(ctx, G, ti, cfg, st)
        row = {"mass": float(sum(G.values())), "B5": best[3]}
        for v in ("B3", "B4", "B4mix"):
            row[v] = max(it[3] for it in bm[v])
        row["B2_raw"] = max(it[3] for it in bm["B2"])
        log.append(row)
        return best
    with CG.using(CG.MAIN, CG.Stats()):
        FA.build_rec(ctx, inst.seq, cfg, chooser, FA.FStats())
    return log, dict(st)


# ================================================================================================ 5. saturation decomposition
def decomp2(inst):
    """along CG-C's own tree: for every new saturation event, (a) smallest loss in {0,1,5,10}% at which a certified
    channel of the SAME option avoids every new saturation of this step (round-1 test), (b) whether ANY option's
    polytope (or a certified deterministic item / X) avoids them at zero loss.  Scope: this information set, given
    the realised history, within CG-C's candidate space (option polytopes); earlier decisions are not changed."""
    import v32_methods as M1
    from fengine import ORDER
    okey = lambda it: (ORDER.get(it[0], 99), it[1])                                       # noqa: E731
    cfg = cfg_main()
    st = defaultdict(float)
    ctx = A.Ctx(inst)
    log = []

    def chooser(G, ti):
        items = FA.menu(ctx, G, ti, cfg, None, FA.FAST)
        best = min(items, key=lambda it: (-it[3], okey(it)))
        r = ctx.I.types[ti][0]
        groups = A.km2_groups(ctx, G, r)
        sat = M1.new_saturation(ctx, groups, best[4])
        if sat:
            loss = M1.avoidable(ctx, G, ti, cfg, best, st) if best[0] != "X" else None
            any0 = loss == 0
            if not any0:
                for it in items:                        # certified items of the menu with the same utility
                    if it[3] >= best[3] and not M1.new_saturation(ctx, groups, it[4]):
                        any0 = True
                        break
            if not any0:
                for oi in range(len(ctx.I.types[ti][1])):
                    if oi == best[1]:
                        continue
                    fake = ("LP", oi, None, best[3], None, r, None)
                    if M1.avoidable_at(ctx, G, ti, cfg, fake, F(0), st):
                        any0 = True
                        break
            log.append({"t": len(G and next(iter(G))[1]), "mass": float(sum(G.values())), "U": float(best[3]),
                        "kinds": sorted({k for k, _ in sat}), "same_option_loss": None if loss is None else float(loss),
                        "any_option_zero_loss": any0})
        return best
    with CG.using(CG.MAIN, CG.Stats()):
        FA.build_rec(ctx, inst.seq, cfg, chooser, FA.FStats())
    return log, dict(st)
