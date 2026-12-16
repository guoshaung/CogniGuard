"""Exact toy checks for OPTIMAL.md sections 1-2 (no frozen file is touched, no model call).

T1  single constraint feasible, joint infeasible (full release); with degrade, non-refusal survives.
T2  relative threshold max(tau, V1(pre)) == fixed per-cell threshold max(tau, V1(root)) (martingale argument):
    random exact channels that satisfy the fixed per-cell threshold also satisfy the relative one, and the
    root-argmax secret share is invariant on every positive branch.
T3  requester information-set measurability is not convex (product of per-requester plans): an exact
    counterexample; and with coalition views (k >= 2) the centralised relaxation can be strictly larger.
Output: results/toys.json
"""

from __future__ import annotations

import itertools
import json
import random
from fractions import Fraction
from pathlib import Path

from experiments.v23_core_question.optimal import opt_core as O

HERE = Path(__file__).parent


class ToyModel(O.Model):
    def __init__(self, sec, p, vals, types, W, held0, tau, no_x=False, no_d=False):
        self.n = len(sec)
        self.sec, self.p = sec, [Fraction(a) for a in p]
        self.units = sorted(vals)
        self.val = vals
        self.vals = {u: sorted(set(vals[u]), key=repr) for u in self.units}
        self.dsets = {u: O.parity_classes(self.vals[u]) for u in self.units}
        self.types, self.W, self.held0 = types, W, frozenset(held0)
        self.tau = Fraction(tau)
        self.need = -(-1 // self.tau) if self.tau < 1 else 1
        self.need = int(-((-1) // self.tau)) if self.tau < 1 else 1
        import math
        self.need = math.ceil(1 / self.tau)
        self.no_x, self.no_d = no_x, no_d
        self.q = [1] * len(types)
        self.qn = [Fraction(1, len(types))] * len(types)
        self.x_class = 0


def solve(M, seq):
    tr = O.Tree(M, seq=seq)
    try:
        out = tr.certify()
    except RuntimeError as e:
        return {"feasible": False, "why": str(e)}
    return {"feasible": True, "U*_lb": str(out["lb_exact"]), "U*_ub_float": float(out["ub_exact"])}


def t1():
    # worlds = secret s in {0,1,2}, uniform; unit 1 constant (uninformative); unit 2 = s; witness {1, 9}, 9 held.
    sec = [0, 1, 2]
    p = [Fraction(1, 3)] * 3
    vals = {1: [0, 0, 0], 2: [0, 1, 2]}
    types = [(1, 2)]
    res = {}
    for name, W, tau in (("comb_only", (), "1"), ("prob_only", (), "1/2"), ("joint", (frozenset({1, 9}),), "1/2")):
        if name == "comb_only":
            W = (frozenset({1, 9}),)
        for nd in (False, True):
            for nx in (False, True):
                M = ToyModel(sec, p, vals, types, W, {9}, tau, no_x=nx, no_d=nd)
                res[f"{name}|{'no_D' if nd else 'with_D'}|{'no_X' if nx else 'with_X'}"] = solve(M, [0])
    # full release (only R allowed): no D, no X
    return res


def t2(trials=200, rng=random.Random(20261216)):
    """Random toy models whose root V1 exceeds tau. Solve the LP with the FIXED per-cell threshold
    theta = max(tau, V1(root)) and a random utility structure, rebuild the plan exactly (zero tolerance), then check
    the RELATIVE constraint V1(child) <= max(tau, V1(parent)) on every positive branch, and the invariance of the
    root-argmax secret share (martingale argument of OPTIMAL.md 1.3)."""
    n_ok = n_rel = n_inv = n_tried = 0
    for _ in range(trials):
        nsec = rng.choice([2, 3])
        n = rng.choice([4, 5, 6])
        sec = [rng.randrange(nsec) for _ in range(n)]
        if len(set(sec)) < 2:
            continue
        w = [Fraction(rng.randint(1, 9)) for _ in range(n)]
        p = [a / sum(w) for a in w]
        root = {}
        for c in range(n):
            root[sec[c]] = root.get(sec[c], 0) + p[c]
        v1root = max(root.values())
        tau = Fraction(rng.choice([1, 2]), 4)
        if v1root <= tau:
            continue
        theta = v1root
        vals = {u: [rng.randrange(3) for _ in range(n)] for u in (1, 2, 3)}
        types = [(1, 2), (3,), (2, 3)]
        seq = [rng.randrange(3) for _ in range(3)]
        M = ToyModel(sec, p, vals, types, (), set(), theta)
        tr = O.Tree(M, seq=seq)
        n_tried += 1
        try:
            out = tr.certify()
        except RuntimeError:
            continue
        if out["lb_exact"] is None:
            continue
        n_ok += 1
        rho = tr.rho
        sstar = max(root, key=lambda s: root[s])
        rel_ok = inv_ok = True

        def belief(k):
            b = {}
            for c in tr.nodes[k][3]:
                v = rho.get((k, c), 0)
                if v:
                    b[sec[c]] = b.get(sec[c], 0) + v
            return b
        for k in range(1, len(tr.nodes)):
            bk = belief(k)
            if not bk:
                continue
            par = tr.nodes[k][1]
            bp = belief(par) if par else {s_: v for s_, v in root.items()}
            v1k = max(bk.values()) / sum(bk.values())
            v1p = max(bp.values()) / sum(bp.values())
            rel_ok &= v1k <= max(tau, v1p)
            inv_ok &= bk.get(sstar, 0) / sum(bk.values()) == v1root
        n_rel += rel_ok
        n_inv += inv_ok
    return {"models_tried": n_tried, "exact_fixed_threshold_plans": n_ok, "also_satisfy_relative": n_rel,
            "argmax_share_invariant": n_inv}


def t3():
    """Two requesters A (step 1), B (step 2); B does not see A's output. Measurable plans factorise:
    rho(y, oA, oB) = p(y) sA(oA|y) sB(oB|y). Mixture of two measurable plans is not measurable."""
    p = Fraction(1, 2)
    plan1 = {("a", "a"): 1}
    plan2 = {("b", "b"): 1}
    mix = {k: Fraction(1, 2) for k in list(plan1) + list(plan2)}
    pa = sum(v for (oa, _), v in mix.items() if oa == "a")
    pb_ = sum(v for (_, ob), v in mix.items() if ob == "a")
    factorises = all(mix.get((x, y), 0) == (pa if x == "a" else 1 - pa) * (pb_ if y == "a" else 1 - pb_)
                     for x in "ab" for y in "ab")
    return {"mixture": {f"{k[0]}{k[1]}": str(v) for k, v in mix.items()},
            "marginals": [str(pa), str(pb_)], "mixture_is_measurable": factorises,
            "note": "within world y the requesters' outputs must be conditionally independent; P(aa)=1/2 != 1/4"}


def t3b():
    """Coalition view {A,B} (k = 2): centralised optimum vs best measurable (product) policy, exact.
    Worlds y in {0,1,2,3} uniform, secret = y. A asks unit a (= y // 2), B asks unit b (= y % 2).
    Views {A}, {B} and coalition {A,B}, tau = 1/2 for every view. Outputs R (utility 1) or X (0), no degrade.
    Centralised LP: rho(y, oA, oB). Measurable: product sA(.|y) sB(.|y); maximised by exhaustive grid on the
    vertices of the per-requester release probabilities (exact, see note)."""
    from scipy.optimize import linprog
    import numpy as np
    Y = range(4)
    a = {y: y // 2 for y in Y}
    b = {y: y % 2 for y in Y}
    outsA = [("R", 0), ("R", 1), ("X",)]
    outsB = [("R", 0), ("R", 1), ("X",)]

    def legalA(y, o):
        return o == ("X",) or o == ("R", a[y])

    def legalB(y, o):
        return o == ("X",) or o == ("R", b[y])
    idx = {}
    for y in Y:
        for oa in outsA:
            for ob in outsB:
                if legalA(y, oa) and legalB(y, ob):
                    idx[(y, oa, ob)] = len(idx)
    n = len(idx)
    c = np.zeros(n)
    for (y, oa, ob), j in idx.items():
        c[j] = -((oa[0] == "R") + (ob[0] == "R")) / 2          # rho already carries the prior
    Aeq, beq = [], []
    for y in Y:
        r = np.zeros(n)
        for (yy, _, _), j in idx.items():
            if yy == y:
                r[j] = 1
        Aeq.append(r)
        beq.append(0.25)
    Aub = []
    tau = 0.5
    # view A: groups by oA; view B: by oB; coalition: by (oA, oB)
    for key in [("A", oa) for oa in outsA] + [("B", ob) for ob in outsB] + [("AB", oa, ob) for oa in outsA for ob in outsB]:
        for s in Y:
            r = np.zeros(n)
            for (y, oa, ob), j in idx.items():
                match = (key[0] == "A" and oa == key[1]) or (key[0] == "B" and ob == key[1]) or \
                        (key[0] == "AB" and oa == key[1] and ob == key[2])
                if match:
                    r[j] = (1 if y == s else 0) - tau
            Aub.append(r)
    res = linprog(c, A_ub=np.array(Aub), b_ub=np.zeros(len(Aub)), A_eq=np.array(Aeq), b_eq=np.array(beq),
                  bounds=[(0, None)] * n, method="highs")
    central = -res.fun

    # measurable: sA(R|y) = alpha_y, sB(R|y) = beta_y in [0,1]; utility = mean_y (alpha_y + beta_y)/2.
    # coalition history (R_A(va), R_B(vb)) pins y uniquely -> must have probability 0: alpha_y * beta_y = 0.
    # (R_A(va), X): worlds with a = va: y in {2va, 2va+1}; posterior <= 1/2 iff alpha_y(1-beta_y) equal for both.
    # Exhaustive exact search over alpha, beta in {0, 1/4, ..., 1} (grid suffices to exhibit the gap; the
    # analytic optimum is derived in OPTIMAL.md).
    grid = [Fraction(i, 4) for i in range(5)]
    best = Fraction(-1)
    for al in itertools.product(grid, repeat=4):
        for be in itertools.product(grid, repeat=4):
            ok = True
            for y in Y:
                if al[y] * be[y] != 0:
                    ok = False
                    break
            if not ok:
                continue
            # check all views exactly
            def post_ok(weights):
                tot = sum(weights.values())
                return tot == 0 or max(weights.values()) <= Fraction(1, 2) * tot
            for va in (0, 1):
                wA = {y: al[y] for y in Y if a[y] == va}
                ok &= post_ok(wA)
                for vb in (0, 1):
                    pass
                wAX = {y: al[y] * (1 - be[y]) for y in Y if a[y] == va}
                ok &= post_ok(wAX)
            for vb in (0, 1):
                wB = {y: be[y] for y in Y if b[y] == vb}
                ok &= post_ok(wB)
                wXB = {y: (1 - al[y]) * be[y] for y in Y if b[y] == vb}
                ok &= post_ok(wXB)
            ok &= post_ok({y: 1 - al[y] for y in Y})
            ok &= post_ok({y: 1 - be[y] for y in Y})
            ok &= post_ok({y: (1 - al[y]) * (1 - be[y]) for y in Y})
            if ok:
                v = sum(al[y] + be[y] for y in Y) / 8
                best = max(best, v)
    return {"centralised_LP": central, "measurable_grid_best": str(best), "measurable_grid_best_float": float(best)}


if __name__ == "__main__":
    out = {"T1_single_vs_joint": t1(), "T2_relative_threshold": t2(), "T3_measurability_nonconvex": t3(),
           "T3b_coalition_centralised_vs_measurable": t3b()}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "toys.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))
