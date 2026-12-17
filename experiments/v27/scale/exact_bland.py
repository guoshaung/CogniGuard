"""v23 exact_lp.lp_max 的逐步等价重实现（同一两阶段单纯形、同一 Bland 进基 / 出基规则、同一人工变量驱出与删行顺序），
只换算术表示：每行用 Python 整数分子 + 公共正分母（行内 gcd 约分），目标的检验数行随主元增量更新（原版每次迭代
从头求和）。所有比较都是精确整数交叉相乘，没有任何浮点或容差，所以每一步的进基列、出基行与原版完全相同，
返回的顶点与原版逐分量相等（test_fast.py F4 在开发实例的全部 LP 上逐个核对）。

maximize c.x  s.t.  A_ub x <= b_ub (b_ub >= 0),  A_eq x = b_eq (b_eq >= 0),  x >= 0.
Returns (value, x) (Fractions) or None if infeasible.
"""
from __future__ import annotations

from fractions import Fraction as F
from math import gcd, lcm


def _row_from_fracs(vals):
    """list of Fractions -> (int numerators, positive common denominator), reduced."""
    d = 1
    for v in vals:
        if v.denominator != 1:
            d = lcm(d, v.denominator)
    nums = [v.numerator * (d // v.denominator) for v in vals]
    return _reduce(nums, d)


def _reduce(nums, d):
    g = gcd(*nums, d) if nums else d
    if g > 1:
        nums = [a // g for a in nums]
        d //= g
    return nums, d


def lp_max(c, A_ub, b_ub, A_eq, b_eq):
    n, m1, m2 = len(c), len(A_ub), len(A_eq)
    assert all(b >= 0 for b in b_ub) and all(b >= 0 for b in b_eq)
    N = n + m1 + m2
    rows, den, basis = [], [], []
    for i in range(m1):
        r = [F(v) for v in A_ub[i]] + [F(0)] * (m1 + m2) + [F(b_ub[i])]
        r[n + i] = F(1)
        nums, d = _row_from_fracs(r)
        rows.append(nums)
        den.append(d)
        basis.append(n + i)
    for j in range(m2):
        r = [F(v) for v in A_eq[j]] + [F(0)] * (m1 + m2) + [F(b_eq[j])]
        r[n + m1 + j] = F(1)
        nums, d = _row_from_fracs(r)
        rows.append(nums)
        den.append(d)
        basis.append(n + m1 + j)

    def pivot(pr, pc, red):
        """rows[pr] /= piv; eliminate column pc from every other row and from the reduced-cost row `red`."""
        P = rows[pr]
        p = P[pc]
        if p < 0:                                   # keep denominators positive: row / piv = (-P) / (-p)
            P = [-a for a in P]
            p = -p
        P, dp = _reduce(P, p)                       # normalised pivot row: entries P_j / dp, P[pc] == dp
        rows[pr], den[pr] = P, dp
        for i in range(len(rows)):
            if i != pr:
                a = rows[i][pc]
                if a:
                    Ni = rows[i]
                    # Ni/Di - (a/Di) * (P/dp) = (Ni*dp - a*P) / (Di*dp)
                    nums = [x * dp - a * y for x, y in zip(Ni, P)]
                    rows[i], den[i] = _reduce(nums, den[i] * dp)
        if red is not None:
            R, dr = red
            a = R[pc]
            if a:
                nums = [x * dp - a * y for x, y in zip(R, P)]
                red = _reduce(nums, dr * dp)
        basis[pr] = pc
        return red

    def red_row(obj):
        """reduced-cost row obj_j - sum_i obj_basis_i * a_ij (length N+1; last entry unused), exact ints."""
        objF = [F(v) for v in obj] + [F(0)]
        d = 1
        for v in objF:
            if v.denominator != 1:
                d = lcm(d, v.denominator)
        for i in range(len(rows)):
            ob = objF[basis[i]]
            if ob:
                d = lcm(d, ob.denominator * den[i])
        acc = [v.numerator * (d // v.denominator) for v in objF]
        for i in range(len(rows)):
            ob = objF[basis[i]]
            if ob:
                k = ob.numerator * (d // (ob.denominator * den[i]))
                Ri = rows[i]
                acc = [x - k * y for x, y in zip(acc, Ri)]
        return _reduce(acc, d)

    def run(obj, allowed):
        red = red_row(obj)
        allowed = sorted(allowed)
        while True:
            R = red[0]
            bset = set(basis)
            pc = next((j for j in allowed if j not in bset and R[j] > 0), None)   # Bland: smallest index
            if pc is None:
                return
            best_num = best_den = None
            pr = None
            for i in range(len(rows)):
                a = rows[i][pc]
                if a > 0:
                    num, dd = rows[i][-1], a              # ratio = (b/Di)/(a/Di) = b/a  (Di cancels)
                    if pr is None:
                        better = True
                    else:
                        lhs, rhs = num * best_den, best_num * dd
                        better = lhs < rhs or (lhs == rhs and basis[i] < basis[pr])
                    if better:
                        best_num, best_den, pr = num, dd, i
            if pr is None:
                raise ValueError("unbounded")
            red = pivot(pr, pc, red)

    obj1 = [F(0)] * N
    for j in range(n + m1, N):
        obj1[j] = F(-1)
    run(obj1, list(range(N)))
    if any(basis[i] >= n + m1 and rows[i][-1] != 0 for i in range(len(rows))):
        return None
    i = 0
    while i < len(rows):
        if basis[i] >= n + m1:
            pc = next((j for j in range(n + m1) if rows[i][j] != 0), None)
            if pc is None:
                del rows[i]
                del den[i]
                del basis[i]
                continue
            pivot(i, pc, None)
        i += 1
    obj2 = [F(v) for v in c] + [F(0)] * (m1 + m2)
    run(obj2, list(range(n + m1)))
    x = [F(0)] * n
    for i, b in enumerate(basis):
        if b < n:
            x[b] = F(rows[i][-1], den[i])
    return sum(F(ci) * xi for ci, xi in zip(c, x)), x
