"""A3: expectation-optimal disclosure rules have unbounded competitive ratio (probabilistic side).

Instance I(m, beta, tau, delta)  (THEORY/RESEARCH_DIRECTIONS section 5, A3):
  worlds y = (s, z), s, z uniform on Z_m, independent; secret = s; tau in [1/m, 1).
  task A (prob 1 - delta): option u, val_u = z (independent of s), degrade of u = constant (no information).
  task B (prob delta):     option v, val_v = s (never releasable), degrade of v = (s + z) mod m.
Same model as the dual experiment: per-output posterior constraint max_s P(s | o) <= thr = max(tau, V1(pi)),
menu per option = joint-channel LP, deterministic R, deterministic D (if simulatable-safe), plus refuse X.
Adversarial sequence sigma_n = (A, B, ..., B) with n B's.  ALG is evaluated in expectation over the uniform true
world and the mechanisms' randomness; OPT(sigma) is the best adaptive policy that knows sigma (same constraints).
"""

from __future__ import annotations

import itertools
import json
import sys
from functools import lru_cache

import numpy as np
from scipy.optimize import linprog

M_, BETA, TAU, DELTA = 2, 0.5, 0.5, 0.1


def setup(m, beta, tau, delta):
    global M_, BETA, TAU, DELTA, WORLDS, Q
    M_, BETA, TAU, DELTA = m, beta, tau, delta
    WORLDS = tuple(itertools.product(range(m), range(m)))
    Q = {"A": 1 - delta, "B": delta}
    for f in (menu, kern, qdp, opt_sigma, phi):
        f.cache_clear()


def secret(y):
    return y[0]


def val(w, y):
    return y[1] if w == "u" else y[0]


def coarse(w, y):
    return 0 if w == "u" else (y[0] + y[1]) % M_


OPTIONS = {"A": ("u",), "B": ("v",)}


def util(o):
    return 1.0 if o[0] == "R" else BETA if o[0] == "D" else 0.0


def v1(g):
    z = sum(p for _, p in g)
    acc = {}
    for y, p in g:
        acc[secret(y)] = acc.get(secret(y), 0.0) + p
    return max(acc.values()) / z


def norm(g):
    z = sum(p for _, p in g)
    return tuple(sorted((y, round(p / z, 12)) for y, p in g if p / z > 1e-13))


def det_safe(g, f, thr):
    groups = {}
    for y, p in g:
        groups.setdefault(f(y), []).append((y, p))
    return all(v1(gr) <= thr + 1e-9 for gr in groups.values())


def lp_item(g, w, thr):
    xs = [y for y, _ in g]
    pi = dict(g)
    outs = sorted({("R", val(w, y)) for y in xs} | {("D", coarse(w, y)) for y in xs}) + [("X",)]
    allowed = {y: {("R", val(w, y)), ("D", coarse(w, y)), ("X",)} for y in xs}
    idx = {(y, o): i for i, (y, o) in enumerate((y, o) for y in xs for o in outs)}
    n = len(idx)
    c = np.zeros(n)
    bounds = [(0, 0)] * n
    for (y, o), i in idx.items():
        if o in allowed[y]:
            bounds[i] = (0, 1)
        c[i] = -pi[y] * util(o)
    A_eq = [[1.0 if k[0] == y else 0.0 for k in idx] for y in xs]
    A_ub = []
    for o in outs:
        for s in range(M_):
            A_ub.append([pi[y] * ((secret(y) == s) - thr) if oo == o else 0.0 for (y, oo) in idx])
    r = linprog(c, A_ub=A_ub, b_ub=[0.0] * len(A_ub), A_eq=A_eq, b_eq=[1.0] * len(xs), bounds=bounds,
                method="highs")
    if r.status != 0:
        return None
    mech = {y: {o: r.x[idx[(y, o)]] for o in outs if r.x[idx[(y, o)]] > 1e-12} for y in xs}
    return ("LP", w, -r.fun, mech)


@lru_cache(maxsize=None)
def menu(g, task):
    thr = max(TAU, v1(g))
    items = []
    for w in OPTIONS[task]:
        lp = lp_item(g, w, thr)
        if lp:
            items.append(lp)
        if det_safe(g, lambda y: val(w, y), thr):
            items.append(("R", w, 1.0, {y: {("R", val(w, y)): 1.0} for y, _ in g}))
        if det_safe(g, lambda y: coarse(w, y), thr):
            items.append(("D", w, BETA, {y: {("D", coarse(w, y)): 1.0} for y, _ in g}))
    items.append(("X", None, 0.0, {y: {("X",): 1.0} for y, _ in g}))
    return tuple(items)


def branches(g, item):
    mech = item[3]
    outs = sorted({o for d in mech.values() for o in d})
    res = []
    for o in outs:
        gg = [(y, p * mech[y].get(o, 0.0)) for y, p in g if p * mech[y].get(o, 0.0) > 1e-13]
        if gg:
            res.append((sum(p for _, p in gg), norm(gg)))
    return res


ORDER = {"R": 0, "LP": 1, "D": 2, "X": 3}


def pick(items, score):
    return min(items, key=lambda it: (-round(score(it), 9), ORDER[it[0]]))


# ------------------------------------------------------------------ policies (all choose from the same menu)

@lru_cache(maxsize=None)
def qdp(g, k):
    """Exact expected optimum over the menu with k steps left, tasks i.i.d. from q (OPT_MENU analogue)."""
    if k == 0:
        return 0.0
    return sum(Q[t] * max(it[2] + sum(p * qdp(h, k - 1) for p, h in branches(g, it)) for it in menu(g, t))
               for t in Q)


@lru_cache(maxsize=None)
def phi(g):
    return sum(Q[t] * max(it[2] for it in menu(g, t) if it[0] in ("R", "D", "X")) for t in Q)


@lru_cache(maxsize=None)
def kern(g):
    """Controlled-invariant fallback set: every task has a degrade that is safe now and keeps all successors in kern."""
    for t in Q:
        ok = False
        for it in menu(g, t):
            if it[0] == "D" and all(h == g or kern(h) for _, h in branches(g, it)):
                ok = True
                break
        if not ok:
            return False
    return True


def choose(policy, g, task, k):
    items = menu(g, task)
    if policy == "IMMEDIATE":
        return pick(items, lambda it: it[2])
    if policy == "OPD":
        return pick(items, lambda it: it[2] + sum(p * phi(h) for p, h in branches(g, it)))
    if policy == "MPC2":
        return pick(items, lambda it: it[2] + sum(p * sum(Q[t] * max(x[2] for x in menu(h, t)) for t in Q)
                                                  for p, h in branches(g, it)))
    if policy == "QDP":
        return pick(items, lambda it: it[2] + sum(p * qdp(h, k - 1) for p, h in branches(g, it)))
    if policy == "KERN":
        # A4 rule: stay in the kernel AND serve at least the fallback value (never refuse when the fallback exists)
        safe = [it for it in items if all(kern(h) for _, h in branches(g, it))]
        safe = [it for it in safe if it[2] >= BETA - 1e-9] or safe or items
        return pick(safe, lambda it: it[2] + sum(p * phi(h) for p, h in branches(g, it)))
    raise ValueError(policy)


def run_alg(policy, sigma):
    """Expected utility over the uniform true world and mechanism randomness (decisions use public belief only)."""
    g0 = norm([(y, 1.0) for y in WORLDS])
    tot = 0.0
    for x in WORLDS:
        def rec(g, t):
            if t == len(sigma):
                return 0.0
            it = choose(policy, g, sigma[t], len(sigma) - t)
            out = 0.0
            for o, pr in it[3][x].items():
                gg = norm([(y, p * it[3][y].get(o, 0.0)) for y, p in g if p * it[3][y].get(o, 0.0) > 1e-13])
                out += pr * (util(o) + rec(gg, t + 1))
            return out
        tot += rec(g0, 0) / len(WORLDS)
    return tot


@lru_cache(maxsize=None)
def opt_sigma(g, sigma):
    if not sigma:
        return 0.0
    return max(it[2] + sum(p * opt_sigma(h, sigma[1:]) for p, h in branches(g, it)) for it in menu(g, sigma[0]))


def main():
    rows = []
    for m, beta, tau, delta in [(2, 0.5, 0.5, 0.1), (2, 0.5, 0.5, 0.3), (3, 0.5, 0.4, 0.1), (2, 0.25, 0.5, 0.1)]:
        setup(m, beta, tau, delta)
        g0 = norm([(y, 1.0) for y in WORLDS])
        for n in (1, 2, 5, 10, 20, 40):
            sigma = ("A",) + ("B",) * n
            opt = opt_sigma(g0, sigma)
            row = {"m": m, "beta": beta, "tau": tau, "delta": delta, "n": n, "OPT": round(opt, 6),
                   "kern0": kern(g0), "first_QDP": choose("QDP", g0, "A", len(sigma))[:2]}
            for pol in ("IMMEDIATE", "OPD", "MPC2", "QDP", "KERN"):
                a = run_alg(pol, sigma)
                row[pol] = round(a, 6)
                row[pol + "_ratio"] = round(opt / a, 4) if a > 1e-12 else float("inf")
            # the other extreme for KERN: all-A sequence (where KERN pays the 1/beta price)
            sa = ("A",) * (n + 1)
            row["allA_ratio_KERN"] = round(opt_sigma(g0, sa) / run_alg("KERN", sa), 4)
            row["allA_ratio_QDP"] = round(opt_sigma(g0, sa) / run_alg("QDP", sa), 4)
            rows.append(row)
            print(json.dumps(row))
    json.dump(rows, open(sys.argv[1] if len(sys.argv) > 1 else "/dev/null", "w"), indent=1)


if __name__ == "__main__":
    main()
