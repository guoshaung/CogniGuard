"""Sparse HiGHS-first LP layer with exact rational reconstruction and exact simplex fallback."""
from __future__ import annotations

import time
from collections import defaultdict
from fractions import Fraction as F
from math import gcd

import numpy as np
import scipy.sparse as sp
from scipy.optimize import linprog


class LPProblem:
    __slots__ = ("n", "c", "eq_rows", "ub_rows", "world_cols", "min_col")

    def __init__(self, n, c, eq_rows, ub_rows, world_cols, min_col):
        self.n = n
        self.c = c
        self.eq_rows = eq_rows
        self.ub_rows = ub_rows
        self.world_cols = world_cols
        self.min_col = min_col


class LPResult:
    __slots__ = ("status", "x", "fun", "slack", "marginals", "eq_marginals", "solver_time")

    def __init__(self, status, x=None, fun=None, slack=None, marginals=None,
                 eq_marginals=None, solver_time=0.0):
        self.status = status
        self.x = x
        self.fun = fun
        self.slack = slack
        self.marginals = marginals
        self.eq_marginals = eq_marginals
        self.solver_time = solver_time


def _to_csr(rows, n, scales=None):
    data, ri, ci = [], [], []
    for i, row in enumerate(rows):
        s = 1.0 if scales is None else scales[i]
        for j, v in row.items():
            data.append(float(v) / s)
            ri.append(i)
            ci.append(j)
    return sp.csr_matrix((np.asarray(data, dtype=float),
                          (np.asarray(ri, dtype=np.int32), np.asarray(ci, dtype=np.int32))),
                         shape=(len(rows), n))


def solve_float(problem: LPProblem, method="highs-ds", options=None, time_limit=None):
    t0 = time.perf_counter()
    n = problem.n
    cf = -np.asarray([float(v) for v in problem.c], dtype=float)
    Aeq = _to_csr(problem.eq_rows, n) if problem.eq_rows else None
    beq = np.ones(len(problem.eq_rows), dtype=float) if problem.eq_rows else None
    scales = []
    for row in problem.ub_rows:
        m = max((abs(v) for v in row.values()), default=F(1))
        scales.append(float(m) if m else 1.0)
    Aub = _to_csr(problem.ub_rows, n, scales) if problem.ub_rows else None
    bub = np.zeros(len(problem.ub_rows), dtype=float) if problem.ub_rows else None
    kw = {}
    if options:
        kw.update(options)
    if time_limit:
        kw["time_limit"] = time_limit
    res = linprog(cf, A_ub=Aub, b_ub=bub, A_eq=Aeq, b_eq=beq, bounds=(0, None),
                  method=method, options=kw or None)
    slack = None
    marginals = None
    eq_marg = None
    if res.status == 0:
        if res.ineqlin is not None:
            slack = np.asarray(res.ineqlin.residual, dtype=float)
            marginals = np.asarray(res.ineqlin.marginals, dtype=float)
        if res.eqlin is not None:
            eq_marg = np.asarray(res.eqlin.marginals, dtype=float)
    return LPResult(int(res.status), res.x, res.fun, slack, marginals, eq_marg,
                    time.perf_counter() - t0)


def dot_exact(row, x):
    return sum((v * x[j] for j, v in row.items() if x[j]), F(0))


def exact_feasible(x, problem: LPProblem):
    if any(v < 0 for v in x):
        return False
    if any(dot_exact(r, x) != 1 for r in problem.eq_rows):
        return False
    return all(dot_exact(r, x) <= 0 for r in problem.ub_rows)


def eliminate_sparse(eqs, target):
    """Exact sparse Gauss-Jordan; stops at rank target.  Returns [(pivot, reduced_row, rhs)]."""
    piv = []
    for row, rhs in eqs:
        if len(piv) >= target:
            break
        row = dict(row)
        for pv, prow, prhs in piv:
            a = row.get(pv)
            if a:
                for j, v in prow.items():
                    nv = row.get(j, F(0)) - a * v
                    if nv:
                        row[j] = nv
                    else:
                        row.pop(j, None)
                rhs = rhs - a * prhs
        if not row:
            continue
        pv = max(row, key=lambda j: abs(float(row[j])))
        a = row[pv]
        row = {j: v / a for j, v in row.items()}
        rhs = rhs / a
        new = []
        for qv, qrow, qrhs in piv:
            b = qrow.get(pv)
            if b:
                qrow = dict(qrow)
                for j, v in row.items():
                    nv = qrow.get(j, F(0)) - b * v
                    if nv:
                        qrow[j] = nv
                    else:
                        qrow.pop(j, None)
                qrhs = qrhs - b * rhs
            new.append((qv, qrow, qrhs))
        piv = new + [(pv, row, rhs)]
    return piv


def active_reconstruct(problem: LPProblem, res: LPResult, tol_supp=1e-9, tol_tight=1e-9,
                       max_den=10 ** 9):
    n = problem.n
    xf = np.asarray(res.x, dtype=float)
    supp = [j for j in range(n) if xf[j] > tol_supp]
    if not supp:
        return None
    sset = set(supp)
    eqs = []
    for row in problem.eq_rows:
        rr = {j: v for j, v in row.items() if j in sset and v}
        if rr:
            eqs.append((rr, F(1)))
    if problem.ub_rows:
        slack = res.slack if res.slack is not None else np.zeros(len(problem.ub_rows))
        marg = np.abs(res.marginals) if res.marginals is not None else np.zeros(len(problem.ub_rows))
        active = [i for i in range(len(problem.ub_rows)) if slack[i] <= tol_tight]
        active.sort(key=lambda i: -marg[i])
        for i in active:
            rr = {j: v for j, v in problem.ub_rows[i].items() if j in sset and v}
            if rr:
                eqs.append((rr, F(0)))
    piv = eliminate_sparse(eqs, len(supp))
    x = [F(0)] * n
    pivset = {pv for pv, _, _ in piv}
    for j in supp:
        if j not in pivset:
            x[j] = F(float(xf[j])).limit_denominator(max_den)
    for pv, prow, prhs in piv:
        x[pv] = prhs - sum((v * x[j] for j, v in prow.items() if j != pv), F(0))
    if exact_feasible(x, problem):
        return x
    return None


def round_reconstruct(problem: LPProblem, res: LPResult, tol_supp=1e-9, max_den=10 ** 9):
    n = problem.n
    xf = np.asarray(res.x, dtype=float)
    x = [F(0)] * n
    for y, js in problem.world_cols.items():
        keep = [j for j in js if xf[j] > tol_supp]
        if not keep:
            return None
        for j in keep:
            x[j] = F(float(xf[j])).limit_denominator(max_den)
        big = max(keep, key=lambda j: x[j])
        x[big] += F(1) - sum(x[j] for j in keep)
        if x[big] < 0:
            return None
    if exact_feasible(x, problem):
        return x
    return None


def to_mech(x, idx, allowed):
    # idx maps (y,o)->col; invert once
    out = {y: {} for y in allowed}
    for (y, o), j in idx.items():
        if x[j]:
            out[y][o] = x[j]
    return out


# ------------------------------------------------------------------------------------------------ exact simplex fallback
def exact_lp_max(c, problem: LPProblem):
    """Two-phase exact rational simplex with Bland's rule (fallback / verification mode).
    max c.x s.t. eq_rows x = 1, ub_rows x <= 0, x >= 0. Returns (value, x) or None."""
    n = problem.n
    m1, m2 = len(problem.ub_rows), len(problem.eq_rows)
    # constraint matrix rows: [A | slack/artificial]
    N = n + m1 + m2
    rows, basis = [], []
    for i, row in enumerate(problem.ub_rows):                 # A x + s = 0, s=0 -> b=0
        r = [F(0)] * (N + 1)
        for j, v in row.items():
            r[j] = F(v)
        r[n + i] = F(1)
        r[-1] = F(0)
        rows.append(r)
        basis.append(n + i)
    for k, row in enumerate(problem.eq_rows):                # A x + a = 1, a artificial
        r = [F(0)] * (N + 1)
        for j, v in row.items():
            r[j] = F(v)
        r[n + m1 + k] = F(1)
        r[-1] = F(1)
        rows.append(r)
        basis.append(n + m1 + k)

    def pivot(pr, pc):
        P = rows[pr]
        piv = P[pc]
        if piv != 1:
            P = [v / piv for v in P]
            rows[pr] = P
        for i in range(len(rows)):
            if i == pr:
                continue
            a = rows[i][pc]
            if a:
                Ri = rows[i]
                rows[i] = [x - a * y for x, y in zip(Ri, P)]
        basis[pr] = pc

    def reduced(obj):
        R = list(obj) + [F(0)]
        for i, b in enumerate(basis):
            ob = obj[b]
            if ob:
                Ri = rows[i]
                R = [x - ob * y for x, y in zip(R, Ri)]
        return R

    def simplex(obj, allowed_cols, max_iter=200000):
        allowed = sorted(allowed_cols)
        for _ in range(max_iter):
            R = reduced(obj)
            bset = set(basis)
            pc = next((j for j in allowed if j not in bset and R[j] > 0), None)
            if pc is None:
                return True
            pr = None
            best = None
            for i in range(len(rows)):
                a = rows[i][pc]
                if a > 0:
                    rhs = rows[i][-1]
                    if pr is None:
                        pr, best = i, (rhs, a)
                    else:
                        br, ba = best
                        lhs, rhs_cmp = rhs * ba, br * a
                        if lhs < rhs_cmp or (lhs == rhs_cmp and basis[i] < basis[pr]):
                            pr, best = i, (rhs, a)
            if pr is None:
                raise RuntimeError("unbounded LP")
            pivot(pr, pc)
        raise RuntimeError("simplex iteration limit")

    # phase 1: maximize -sum artificials
    obj1 = [F(0)] * N
    for j in range(n + m1, N):
        obj1[j] = F(-1)
    simplex(obj1, range(N))
    if any(rows[i][-1] != 0 for i in range(len(rows)) if basis[i] >= n + m1):
        return None
    # drive artificial variables out
    i = 0
    while i < len(rows):
        if basis[i] >= n + m1:
            pc = next((j for j in range(n + m1) if rows[i][j] != 0), None)
            if pc is None:
                del rows[i], basis[i]
                continue
            pivot(i, pc)
        i += 1
    # phase 2
    obj2 = [F(v) for v in c] + [F(0)] * (m1 + m2)
    simplex(obj2, range(n + m1))
    x = [F(0)] * n
    for i, b in enumerate(basis):
        if b < n:
            x[b] = rows[i][-1]
    return sum((c[j] * x[j] for j in range(n)), F(0)), x
