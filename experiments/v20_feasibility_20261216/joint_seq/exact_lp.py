"""Exact rational LP (two-phase simplex, Bland's rule) for the small menu LPs of the joint/sequential study.

maximize c.x  s.t.  A_ub x <= b_ub (b_ub >= 0),  A_eq x = b_eq (b_eq >= 0),  x >= 0.
Returns (value, x) or None if infeasible. Pure Python, fractions.Fraction only.
"""
from __future__ import annotations

from fractions import Fraction as F


def lp_max(c, A_ub, b_ub, A_eq, b_eq):
    n, m1, m2 = len(c), len(A_ub), len(A_eq)
    assert all(b >= 0 for b in b_ub) and all(b >= 0 for b in b_eq)
    N = n + m1 + m2                                   # x | slacks | artificials
    rows, basis = [], []
    for i in range(m1):
        r = [F(v) for v in A_ub[i]] + [F(0)] * (m1 + m2) + [F(b_ub[i])]
        r[n + i] = F(1)
        rows.append(r)
        basis.append(n + i)
    for j in range(m2):
        r = [F(v) for v in A_eq[j]] + [F(0)] * (m1 + m2) + [F(b_eq[j])]
        r[n + m1 + j] = F(1)
        rows.append(r)
        basis.append(n + m1 + j)

    def pivot(pr, pc):
        piv = rows[pr][pc]
        rows[pr] = [v / piv for v in rows[pr]]
        for i in range(len(rows)):
            if i != pr and rows[i][pc] != 0:
                f = rows[i][pc]
                rows[i] = [a - f * b for a, b in zip(rows[i], rows[pr])]
        basis[pr] = pc

    def run(obj, allowed):
        """Maximize obj (length N) over current tableau; columns restricted to `allowed`."""
        while True:
            # reduced costs: obj_j - sum_i obj_basis_i * a_ij
            red = {}
            for j in allowed:
                if j in basis:
                    continue
                rc = obj[j] - sum(obj[basis[i]] * rows[i][j] for i in range(len(rows)))
                if rc > 0:
                    red[j] = rc
            if not red:
                return
            pc = min(red)                                 # Bland: smallest index entering
            best, pr = None, None
            for i in range(len(rows)):
                a = rows[i][pc]
                if a > 0:
                    ratio = rows[i][-1] / a
                    if best is None or ratio < best or (ratio == best and basis[i] < basis[pr]):
                        best, pr = ratio, i
            if pr is None:
                raise ValueError("unbounded")
            pivot(pr, pc)

    # phase 1
    obj1 = [F(0)] * N
    for j in range(n + m1, N):
        obj1[j] = F(-1)
    run(obj1, list(range(N)))
    if any(basis[i] >= n + m1 and rows[i][-1] != 0 for i in range(len(rows))):
        return None
    # drive zero-level artificials out of the basis (or drop redundant rows)
    i = 0
    while i < len(rows):
        if basis[i] >= n + m1:
            pc = next((j for j in range(n + m1) if rows[i][j] != 0), None)
            if pc is None:
                del rows[i]
                del basis[i]
                continue
            pivot(i, pc)
        i += 1
    obj2 = [F(v) for v in c] + [F(0)] * (m1 + m2)
    run(obj2, list(range(n + m1)))
    x = [F(0)] * n
    for i, b in enumerate(basis):
        if b < n:
            x[b] = rows[i][-1]
    return sum(F(ci) * xi for ci, xi in zip(c, x)), x


if __name__ == "__main__":
    # tiny self-test: max x+y s.t. x+2y<=4, 3x+y<=6 -> (8/5, 6/5), value 14/5
    v, x = lp_max([1, 1], [[1, 2], [3, 1]], [4, 6], [], [])
    assert v == F(14, 5) and x == [F(8, 5), F(6, 5)], (v, x)
    # equality: max x s.t. x+y = 1, x - y <= 0 -> x = 1/2
    v, x = lp_max([1, 0], [[1, -1]], [0], [[1, 1]], [1])
    assert v == F(1, 2), (v, x)
    assert lp_max([1], [], [], [[1], [1]], [1, 2]) is None
    print("exact_lp self-test ok")
