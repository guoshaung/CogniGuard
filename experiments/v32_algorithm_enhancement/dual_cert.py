"""Exact LP-duality optimality certificate for the second stage (verification only; never changes a choice).

The certified LP ("stage-2 LP" of one decision) is written completely, in exact rationals:

    minimise   c·v
    subject to A v <= b        (every frozen CG-C row of the option LP; every epigraph row; utility row
                                -U(x) <= -U*; Pareto guards; for A1-Jmax the z rows)
               E v  = e        (row sum 1 for every world)
               v >= 0          (all variables: channel x, epigraph t, [z]; no upper bounds; x <= 1 is implied)

Dual (for this sign convention):  maximise e·mu - b·lam   s.t.  r = c + A^T lam - E^T mu >= 0,  lam >= 0, mu free.
Certificate (lam, mu) for a point v is VALID iff, exactly:
    (1) v is primal feasible for EVERY row (A v <= b, E v = e, v >= 0);
    (2) lam >= 0 componentwise;            (3) r_j >= 0 for EVERY column j;
    (4) c·v == e·mu - b·lam                 (zero duality gap; complementary slackness then follows).
(1)-(4) prove v optimal by weak duality.  Degenerate optimal faces are fine: any dual optimal solution certifies
every primal optimal point.  The float solver is used ONLY to guess (lam, mu); the guess is repaired exactly on the
support columns and then checked against the FULL LP, so a wrong guess can only yield "not proven", never a false
proof.
"""
from __future__ import annotations

from fractions import Fraction as F

import numpy as np
import scipy.sparse as sp
from scipy.optimize import linprog

import algos_fast as FA

Z = F(0)


class LP:
    """exact LP container: ub rows [(dict, rhs)], eq rows [(dict, rhs)], cost dict, n variables."""

    def __init__(self, n, cost, ub, eq):
        self.n, self.cost, self.ub, self.eq = n, cost, ub, eq

    def obj(self, v):
        return sum((c * v[j] for j, c in self.cost.items()), Z)


def dot(d, v):
    return sum((a * v[j] for j, a in d.items() if v[j]), Z)


def stage2_lp(L, blocks, guards, Ustar, zmax):
    """the complete stage-2 LP of r2_methods (same rows as exact_restricted over all columns, utility as <=)."""
    n, nb = L["n"], len(blocks)
    N = n + nb + (1 if zmax else 0)
    ub = [(dict(row), Z) for row in L["A_ub"]]
    for k, (w, rows) in enumerate(blocks):
        for row in rows:
            d = dict(row)
            d[n + k] = F(-1)
            ub.append((d, Z))
    for idxs, bound in guards:
        d = {}
        for k, a in idxs:
            d[n + k] = d.get(n + k, Z) + a
        ub.append((d, bound))
    if zmax:
        kidx, kconst, pidx, pconst = zmax
        for idxs, const in ((kidx, kconst), (pidx, pconst)):
            if not idxs:
                continue
            d = {}
            for k, a in idxs:
                d[n + k] = d.get(n + k, Z) + a
            d[N - 1] = F(-1)
            ub.append((d, -const))
    ub.append(({j: -L["c"][j] for j in range(n) if L["c"][j]}, -Ustar))
    eq = [(dict(row), F(1)) for row in L["A_eq"]]
    cost = {n + k: w for k, (w, _) in enumerate(blocks) if w}
    if zmax:
        cost[N - 1] = F(1)
    return LP(N, cost, ub, eq)


def complete_point(L, blocks, zmax, x):
    """v = (x, t, [z]) with t_k = max_row row·x (exact) and z = max side value."""
    n, nb = L["n"], len(blocks)
    v = list(x) + [max(sum((a * x[j] for j, a in r.items()), Z) for r in rows) for _, rows in blocks]
    if zmax:
        kidx, kconst, pidx, pconst = zmax
        vals = [c + sum((a * v[n + k] for k, a in idxs), Z) for idxs, c in ((kidx, kconst), (pidx, pconst)) if idxs]
        v.append(max(max(vals) if vals else Z, Z))
    return v


def primal_feasible(lp, v):
    if len(v) != lp.n or any(x < 0 for x in v):
        return False, "bound"
    for i, (d, b) in enumerate(lp.ub):
        if dot(d, v) > b:
            return False, f"ub{i}"
    for i, (d, e) in enumerate(lp.eq):
        if dot(d, v) != e:
            return False, f"eq{i}"
    return True, None


def check_certificate(lp, v, lam, mu):
    """exact check (1)-(4).  Returns (valid, reason, primal_obj, dual_obj)."""
    ok, why = primal_feasible(lp, v)
    P = lp.obj(v) if len(v) == lp.n else None
    if not ok:
        return False, "primal_" + why, P, None
    if len(lam) != len(lp.ub) or len(mu) != len(lp.eq):
        return False, "shape", P, None
    if any(l < 0 for l in lam):
        return False, "lam_negative", P, None
    r = [lp.cost.get(j, Z) for j in range(lp.n)]
    for (d, _), l in zip(lp.ub, lam):
        if l:
            for j, a in d.items():
                r[j] += l * a
    for (d, _), m in zip(lp.eq, mu):
        if m:
            for j, a in d.items():
                r[j] -= m * a
    if any(x < 0 for x in r):
        return False, "reduced_cost_negative", P, None
    D = sum((m * e for (_, e), m in zip(lp.eq, mu)), Z) - sum((l * b for (_, b), l in zip(lp.ub, lam)), Z)
    if P != D:
        return False, "duality_gap", P, D
    return True, None, P, D


def float_duals(lp):
    """HiGHS solve of the same LP (float) -> (lam guess, mu guess, status)."""
    n = lp.n

    def mat(rows):
        data, ri, ci = [], [], []
        for i, (d, _) in enumerate(rows):
            for j, a in d.items():
                data.append(float(a))
                ri.append(i)
                ci.append(j)
        return sp.csr_matrix((data, (ri, ci)), shape=(len(rows), n))
    c = np.zeros(n)
    for j, a in lp.cost.items():
        c[j] = float(a)
    res = linprog(c, A_ub=mat(lp.ub), b_ub=np.array([float(b) for _, b in lp.ub]), A_eq=mat(lp.eq),
                  b_eq=np.array([float(e) for _, e in lp.eq]), bounds=(0, None), method="highs-ds")
    if res.status != 0:
        return None, None, res.status
    lam = [-float(m) for m in res.ineqlin.marginals]        # scipy: d obj / d b_ub (<= 0 for a min problem)
    mu = [float(m) for m in res.eqlin.marginals]
    return lam, mu, 0


def build_certificate(lp, v, lam_f, mu_f, tol=1e-9, max_den=10 ** 9, active="marginal"):
    """exact repair of a float dual guess on the support columns of v.  active = 'marginal' (rows tight at v whose
    float multiplier is non-zero) or 'tight' (all rows tight at v)."""
    tight = [i for i, (d, b) in enumerate(lp.ub) if dot(d, v) == b]
    if active == "marginal":
        unk_l = [i for i in tight if abs(lam_f[i]) > tol]
    else:
        unk_l = tight
    unk = [("m", i) for i in range(len(lp.eq))] + [("l", i) for i in unk_l]
    pos = {u: k for k, u in enumerate(unk)}
    col = {}
    for (d, _), i in zip(lp.eq, range(len(lp.eq))):
        for j, a in d.items():
            col.setdefault(j, {})[pos[("m", i)]] = -a
    for i in unk_l:
        for j, a in lp.ub[i][0].items():
            col.setdefault(j, {})[pos[("l", i)]] = col.get(j, {}).get(pos[("l", i)], Z) + a
    supp = [j for j in range(lp.n) if v[j] > 0]
    eqs = [({k: a for k, a in col.get(j, {}).items() if a}, -lp.cost.get(j, Z)) for j in supp]
    piv = FA.eliminate(eqs, len(unk))
    pivset = {p for p, _, _ in piv}
    val = {}
    for u, k in pos.items():
        if k not in pivset:
            g = mu_f[u[1]] if u[0] == "m" else max(lam_f[u[1]], 0.0)
            val[k] = F(g).limit_denominator(max_den)
    for p, prow, prhs in piv:
        val[p] = prhs - sum((a * val.get(q, Z) for q, a in prow.items() if q != p), Z)
    lam = [Z] * len(lp.ub)
    mu = [Z] * len(lp.eq)
    for u, k in pos.items():
        if u[0] == "m":
            mu[u[1]] = val[k]
        else:
            lam[u[1]] = val[k]
    return lam, mu


def exact_dual_lp(lp, v):
    """third repair: exact feasibility LP for the dual restricted by complementary slackness at v:
    unknowns lam_i >= 0 for rows tight at v, mu = mu+ - mu- free; reduced cost == 0 on supp(v), >= 0 elsewhere.
    Solved with the frozen exact Bland simplex (no float).  Returns (lam, mu) or None."""
    import exact_bland as EB
    tight = [i for i, (d, b) in enumerate(lp.ub) if dot(d, v) == b]
    m = len(lp.eq)
    nl = len(tight)
    N = nl + 2 * m
    colmap = {}
    for k, i in enumerate(tight):
        for j, a in lp.ub[i][0].items():
            colmap.setdefault(j, {})[k] = colmap.get(j, {}).get(k, Z) + a
    for y, (d, _) in enumerate(lp.eq):
        for j, a in d.items():
            colmap.setdefault(j, {})[nl + y] = colmap.get(j, {}).get(nl + y, Z) - a
            colmap.setdefault(j, {})[nl + m + y] = colmap.get(j, {}).get(nl + m + y, Z) + a
    A_ub, b_ub, A_eq, b_eq = [], [], [], []
    for j in range(lp.n):
        coef = colmap.get(j, {})
        cj = lp.cost.get(j, Z)
        row = [Z] * N
        if v[j] > 0:                       # c_j + coef·u = 0  ->  (-coef)·u = c_j  (c_j >= 0)
            for k, a in coef.items():
                row[k] = -a
            A_eq.append(row)
            b_eq.append(cj)
        elif coef:                         # c_j + coef·u >= 0  ->  (-coef)·u <= c_j
            for k, a in coef.items():
                row[k] = -a
            A_ub.append(row)
            b_ub.append(cj)
        elif cj < 0:
            return None
    if any(b < 0 for b in b_eq + b_ub):
        return None
    res = EB.lp_max([Z] * N, A_ub, b_ub, A_eq, b_eq)
    if res is None:
        return None
    u = res[1]
    lam = [Z] * len(lp.ub)
    for k, i in enumerate(tight):
        lam[i] = u[k]
    mu = [u[nl + y] - u[nl + m + y] for y in range(m)]
    return lam, mu


def certify(lp, v):
    """returns (valid, detail dict).  Tries the marginal-based and the tight-row-based repair."""
    lam_f, mu_f, status = float_duals(lp)
    last = None
    modes = ("marginal", "tight") if lam_f is not None else ()
    if lam_f is None:
        last = f"float_status_{status}"
    for mode in modes:
        lam, mu = build_certificate(lp, v, lam_f, mu_f, active=mode)
        ok, why, P, D = check_certificate(lp, v, lam, mu)
        if ok:
            return True, {"mode": mode, "objective": str(P)}
        last = why
    got = exact_dual_lp(lp, v)
    if got is not None:
        ok, why, P, D = check_certificate(lp, v, *got)
        if ok:
            return True, {"mode": "exact_dual_lp", "objective": str(P)}
        last = why
    else:
        last = f"{last}; exact_dual_lp infeasible"
    return False, {"reason": last}
