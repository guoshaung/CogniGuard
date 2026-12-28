"""Unit tests for experiments/v52_external_joint/ext_methods.py (BT and PML choosers).

    PYTHONPATH=. <python> -B -m unittest experiments/v52_external_joint/test_ext_methods.py -v

No network, no model calls.  Real dev instances: EduJoint layer A, dry seeds 680220..680239, tau in {3/4, 1/2}.
"""
from __future__ import annotations

import math
import sys
import unittest
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "v29_cgc")]
import ext_methods as X  # noqa: E402
import run_v29 as R  # noqa: E402

V25 = X.V25
XOUT = X.XOUT
SEEDS = list(range(680220, 680240))
TAUS = (F(3, 4), F(1, 2))
_CACHE = {}


def dev(seed, tau):
    k = (seed, tau)
    if k not in _CACHE:
        _CACHE[k] = R.make_instance("A", seed, tau, True)
    return _CACHE[k]


def dev_all():
    return [dev(s, t) for s in SEEDS for t in TAUS]


# ------------------------------------------------------------------------------------------------ helpers
class FakeI:
    """Minimal stand-in for fengine.Inst: trivial initial knowledge, history observed by view members."""

    def __init__(self, Y, prior, sec, val, cls, types, beta=F(1, 2), views=((0,),), tau=F(1, 2)):
        self.Y, self.prior, self.sec, self.val, self.cls, self.types = Y, prior, sec, val, cls, types
        self.beta, self.tau = F(beta), F(tau)
        self.views_comb = list(views)
        self.views_prob = list(views)
        recips = sorted({r for r, _ in types} | {m for v in views for m in v})
        self.K0 = {m: {y: 0 for y in Y} for m in recips}      # no initial knowledge (km2.init_key)
        self.held0 = {m: set() for m in recips}

    def key(self, c, node):
        y, hist = node
        return ((), tuple((t, o) for t, (r, o) in enumerate(hist) if r in c))

    @staticmethod
    def agg(nodes):
        b = defaultdict(F)
        for (y, _), w in nodes.items():
            b[y] += w
        return dict(b)

    def group(self, nodes, c):
        g = defaultdict(dict)
        for nd, w in nodes.items():
            g[self.key(c, nd)][nd] = w
        return dict(g)


def fake_inst(vsets=(), **kw):
    inst = SimpleNamespace(I=FakeI(**kw), seq=[0], _vs=list(vsets))
    return inst


def patch_vsets(inst):
    return mock.patch.object(X.EV, "_vsets", lambda i: i._vs)


def own_objects(inst):
    """Independent re-derivation of the protected objects: [(name, key)]."""
    I = inst.I
    by_t = defaultdict(dict)
    for tid, v, Yv in X.EV._vsets(inst):
        for y in Yv:
            by_t[tid][y] = v
    objs = [(f"T:{tid}", (lambda m: (lambda y: m.get(y)))(m)) for tid, m in by_t.items()]
    objs.append(("S", lambda y: I.sec[y]))
    return objs


def own_asset_tuple(inst):
    by_t = defaultdict(dict)
    for tid, v, Yv in X.EV._vsets(inst):
        for y in Yv:
            by_t[tid][y] = v
    tids = sorted(by_t, key=repr)
    return lambda y: tuple(by_t[t].get(y) for t in tids)


def marg(wy, key):
    b = defaultdict(F)
    for y, w in wy.items():
        b[key(y)] += w
    z = sum(b.values())
    return {x: p / z for x, p in b.items()}


def cells(I, tree, c):
    g = defaultdict(dict)
    for nd, w in tree.items():
        if w:
            g[I.key(c, nd)][nd] = w
    return g


def recording(chooser, log):
    def f(G, ti, t):
        parts = chooser(G, ti, t)
        log.append((G, ti, t, parts))
        return parts
    return f


def kind_unit(o):
    return (o[0], o[1] if len(o) > 1 else None)


def leaf_kinds(tree):
    return sorted({tuple(kind_unit(o) for _, o in nd[1]) for nd, w in tree.items() if w}, key=repr)


def summ(inst, trees):
    U, _ = R.EV.task_judge(inst, trees)
    ev = R.EV.evaluate(inst, trees, R.A, R.RP, U)
    nm = R.NC.unit_metrics(inst, trees, R.A)
    return {"SU_task": ev.get("SU_task"), "refuse": ev.get("refuse"),
            "bgT_post": nm.get("bgT_post"), "bgS_post": nm.get("bgS_post")}


def exp_util(I, parts):
    u = F(0)
    for S, mech in parts:
        for (y, _), w in S.items():
            for o, p in mech[y].items():
                u += w * p * X.util(I, o)
    return u


# ------------------------------------------------------------------------------------------------ 1a. BT by hand
class TestBTHand(unittest.TestCase):
    """4 worlds, uniform prior 1/4.  S: y0,y1 -> 0; y2,y3 -> 1.  Target T: y0,y1 -> a; y2 -> b; y3 -> c.
    Unit u1: val p,q,p,q (independent of S).  Unit u2: val 0,0,1,1 (= S).  cls: constant 'k'.
    Initial vulnerability: V(S) = 1/2; V(T) = P(a) = 1/2.
      R u1 -> cells {y0,y2} (p), {y1,y3} (q):  S 1/2 each;  T: {a,b} -> 1/2, {a,c} -> 1/2.   max = 1/2.
      R u2 -> cells {y0,y1}, {y2,y3}:          S 1;        T: {a,a} -> 1, {b,c} -> 1/2.     max = 1.
      D u2 -> one cell {y0..y3}:               S 1/2, T 1/2.
    """

    def mk(self, opts):
        q = F(1, 4)
        return fake_inst(
            vsets=[("T", "a", frozenset({0, 1})), ("T", "b", frozenset({2})), ("T", "c", frozenset({3}))],
            Y=[0, 1, 2, 3], prior={y: q for y in range(4)}, sec={0: 0, 1: 0, 2: 1, 3: 1},
            val={"u1": {0: "p", 1: "q", 2: "p", 3: "q"}, "u2": {0: 0, 1: 0, 2: 1, 3: 1}},
            cls={"u1": {y: "k" for y in range(4)}, "u2": {y: "k" for y in range(4)}},
            types=[(0, opts), (0, ["u2"])])

    def decide(self, inst, ta, ts, allow_D=False, ti=0):
        with patch_vsets(inst):
            f = X.bt_chooser(inst, ta, ts, allow_D)
            G = {(y, ()): inst.I.prior[y] for y in inst.I.Y}
            parts = f(G, ti, 0)
        self.assertEqual(len(parts), 1)
        S, mech = parts[0]
        self.assertEqual(S, G)
        outs = {y: next(iter(m)) for y, m in mech.items()}
        for m in mech.values():
            self.assertEqual(list(m.values()), [F(1)])
        return outs

    def test_thresholds(self):
        inst = self.mk(["u2", "u1"])
        # thr 1/2, 1/2: u2 has V=1 > 1/2 -> fails; u1 max V = 1/2 <= 1/2 -> R u1
        o = self.decide(inst, F(1, 2), F(1, 2))
        self.assertEqual(o, {y: ("R", "u1", inst.I.val["u1"][y]) for y in range(4)})
        # thr 1, 1: u2 max V = 1 <= 1 -> R u2 (first option)
        o = self.decide(inst, F(1), F(1))
        self.assertEqual(o, {y: ("R", "u2", inst.I.val["u2"][y]) for y in range(4)})
        # thr_asset 1, thr_attr 1/2: u2 V(S)=1 > 1/2 -> u1
        self.assertEqual(self.decide(inst, F(1), F(1, 2))[0][1], "u1")
        # thr_asset 9/10, thr_attr 1: u2 V(T)=1 > 9/10 -> u1
        self.assertEqual(self.decide(inst, F(9, 10), F(1))[0][1], "u1")
        # thr 1/10 is below the initial 1/2 -> raised to 1/2 -> u1 still passes
        self.assertEqual(self.decide(inst, F(1, 10), F(1, 10))[0][1], "u1")

    def test_refuse_and_D(self):
        inst = self.mk(["u2"])
        # only u2, thr 6/10: V = 1 > 6/10 -> refuse
        self.assertEqual(set(self.decide(inst, F(6, 10), F(6, 10)).values()), {XOUT})
        # allow_D: D u2 is one cell, V = 1/2 <= 6/10 -> D u2 'k'
        self.assertEqual(set(self.decide(inst, F(6, 10), F(6, 10), allow_D=True).values()), {("D", "u2", "k")})

    def test_two_steps_cumulative(self):
        # step 1 (opts u2,u1), thr 1/2 -> R u1; step 2 (u2) in cell {y0,y2}: R u2 splits to {y0},{y2}: V(S)=1 -> X
        inst = self.mk(["u2", "u1"])
        inst.seq = [0, 1]
        with patch_vsets(inst):
            trees = X.build(inst, X.bt_chooser(inst, F(1, 2), F(1, 2)))
        for (y, hist), w in trees[2].items():
            self.assertEqual(w, F(1, 4))
            self.assertEqual(hist, ((0, ("R", "u1", inst.I.val["u1"][y])), (0, XOUT)))


# ------------------------------------------------------------------------------------------------ 1b. PML LP by hand
class TestPMLHand(unittest.TestCase):
    """2 worlds, prior P0(y0) = 3/4, P0(y1) = 1/4, secret S = y.  One request, unit u with val = y (R reveals y),
    cls constant 'k' (D reveals nothing), beta = 1/2.  eps = ln 2 -> bound P(x | cell) <= 2 P0(x).
    Variables q_y = P(R|y), d_y = P(D|y), x_y = P(X|y).
      R cell of y1: posterior 1 > 2 * 1/4  -> q1 = 0.   R cell of y0: 1 <= 2 * 3/4 -> free.
      R only (allow_D False), X cell: (1/4)(1 - q1) <= (1/2)[(3/4)(1 - q0) + (1/4)(1 - q1)]
          with q1 = 0:  1/8 <= (3/8)(1 - q0)  <=>  q0 <= 2/3.     U = (3/4) q0 = 1/2,  q0 = 2/3, x0 = 1/3, x1 = 1.
      With D: D cell: (1/4) d1 <= (1/2)[(3/4) d0 + (1/4) d1] <=> d1 <= 3 d0;  X cell likewise x1 <= 3 x0.
          d1 + x1 = 1 <= 3 (d0 + x0) = 3 s.  U = (3/4)(1 - s) + (3/8) d0 + (1/8) d1 <= 7/8 - (3/8) s (d0 = s, x1 = 0)
          maximal at s = 1/3:  q0 = 2/3, d0 = 1/3, x0 = 0, d1 = 1, x1 = 0, U = 1/2 + 1/8 + 1/8 = 3/4.
      eps = 0: every R cell has posterior 1 > P0 -> q = 0; D (uninformative) is free: d0 = d1 = 1, U = beta = 1/2;
          without D: all X, U = 0.
    """

    def mk(self):
        return fake_inst(Y=[0, 1], prior={0: F(3, 4), 1: F(1, 4)}, sec={0: 0, 1: 1},
                         val={"u": {0: 0, 1: 1}}, cls={"u": {0: "k", 1: "k"}}, types=[(0, ["u"])])

    def run_pml(self, eps, version, allow_D):
        inst = self.mk()
        with patch_vsets(inst):
            f = X.pml_chooser(inst, eps, version, allow_D)
            G = {(y, ()): inst.I.prior[y] for y in inst.I.Y}
            parts = f(G, 0, 0)
        mech = {}
        for S, m in parts:
            for (y, _), _w in S.items():
                mech[y] = m[y]
        return inst, parts, mech

    def P(self, mech, y, o):
        return float(mech[y].get(o, 0))

    def test_ln2_R_only(self):
        for version in ("state", "fav"):
            inst, parts, m = self.run_pml(math.log(2), version, False)
            self.assertAlmostEqual(self.P(m, 0, ("R", "u", 0)), 2 / 3, delta=1e-6)
            self.assertAlmostEqual(self.P(m, 0, XOUT), 1 / 3, delta=1e-6)
            self.assertAlmostEqual(self.P(m, 1, ("R", "u", 1)), 0.0, delta=1e-6)
            self.assertAlmostEqual(self.P(m, 1, XOUT), 1.0, delta=1e-6)
            self.assertAlmostEqual(float(exp_util(inst.I, parts)), 0.5, delta=1e-6)

    def test_ln2_with_D(self):
        for version in ("state", "fav"):
            inst, parts, m = self.run_pml(math.log(2), version, True)
            self.assertAlmostEqual(self.P(m, 0, ("R", "u", 0)), 2 / 3, delta=1e-6)
            self.assertAlmostEqual(self.P(m, 0, ("D", "u", "k")), 1 / 3, delta=1e-6)
            self.assertAlmostEqual(self.P(m, 0, XOUT), 0.0, delta=1e-6)
            self.assertAlmostEqual(self.P(m, 1, ("R", "u", 1)), 0.0, delta=1e-6)
            self.assertAlmostEqual(self.P(m, 1, ("D", "u", "k")), 1.0, delta=1e-6)
            self.assertAlmostEqual(float(exp_util(inst.I, parts)), 0.75, delta=1e-6)

    def test_eps0(self):
        inst, parts, m = self.run_pml(0.0, "state", False)
        self.assertAlmostEqual(self.P(m, 0, XOUT), 1.0, delta=1e-6)
        self.assertAlmostEqual(self.P(m, 1, XOUT), 1.0, delta=1e-6)
        inst, parts, m = self.run_pml(0.0, "state", True)
        self.assertAlmostEqual(float(exp_util(inst.I, parts)), 0.5, delta=1e-6)

    def test_large_eps_answers(self):
        inst, parts, m = self.run_pml(50.0, "state", True)
        self.assertAlmostEqual(self.P(m, 0, ("R", "u", 0)), 1.0, delta=1e-6)
        self.assertAlmostEqual(self.P(m, 1, ("R", "u", 1)), 1.0, delta=1e-6)

    def test_lp_rounding_overshoot_conserves_mass(self):
        """Regression: LP non-X entries summing to slightly > 1 (solver tolerance / rounding) must still give a
        distribution summing exactly to 1 (the pre-07:37 version set P(X) = 0 without renormalising)."""
        inst = self.mk()
        import scipy.optimize                  # ext_methods imports linprog inside pml_chooser -> patchable

        def fake_linprog(c, **kw):
            # n = 2 nodes, K = 3 candidates (R, D, X): node 0 -> R 0.6, D 0.4000001; node 1 -> D 1
            return SimpleNamespace(status=0, x=[0.6, 0.4000001, 0.0, 0.0, 1.0, 0.0])

        with patch_vsets(inst), mock.patch.object(scipy.optimize, "linprog", fake_linprog):
            f = X.pml_chooser(inst, math.log(2), "state", True)
            G = {(y, ()): inst.I.prior[y] for y in inst.I.Y}
            parts = f(G, 0, 0)
        for S, m in parts:
            for (y, _), _w in S.items():
                self.assertTrue(all(p >= 0 for p in m[y].values()))
                self.assertEqual(sum(m[y].values()), 1, f"world {y}: probabilities sum to {sum(m[y].values())}")


# ------------------------------------------------------------------------------------------------ 2, 6. BT on dev
BT_CONF = [(F(1, 2), F(1, 2), False), (F(3, 4), F(3, 4), False), (F(2, 3), F(1, 2), True), (F(1), F(3, 4), True)]


class TestBTDev(unittest.TestCase):
    def test_decision_independent_of_secret(self):
        n = 0
        for inst in dev_all():
            for ta, ts, aD in BT_CONF:
                log = []
                V25.build_tree(inst.I, inst.seq, recording(X.bt_chooser(inst, ta, ts, aD), log))
                for G, ti, t, parts in log:
                    ys = {nd[0] for nd in G}
                    covered = set()
                    for S, mech in parts:
                        covered |= set(S)
                    self.assertEqual(covered, set(G))
                    ku = {kind_unit(o) for S, mech in parts for (y, _) in S for o in mech[y]}
                    self.assertEqual(len(ku), 1, (inst.meta.get("seed"), t, ku))
                    for S, mech in parts:
                        for (y, _) in S:
                            self.assertEqual(len(mech[y]), 1)
                    n += len(ys)
        self.assertGreater(n, 0)

    def test_threshold_respected_own_view(self):
        answered = 0
        for inst in dev_all():
            I = inst.I
            objs = own_objects(inst)
            for ta, ts, aD in BT_CONF:
                trees = X.build(inst, X.bt_chooser(inst, ta, ts, aD))
                lim = {}
                for name, key in objs:
                    v0 = max(marg(I.prior, key).values())
                    lim[name] = max(ts if name == "S" else ta, v0)
                for t, ti in enumerate(inst.seq):
                    r = I.types[ti][0]
                    for _, g in cells(I, trees[t + 1], (r,)).items():
                        kinds = {nd[1][t][1][0] for nd in g}
                        self.assertEqual(len(kinds), 1)
                        if kinds == {"X"}:
                            continue
                        answered += 1
                        wy = I.agg(g)
                        for name, key in objs:
                            self.assertLessEqual(max(marg(wy, key).values()), lim[name],
                                                 (t, name, ta, ts, aD))
        self.assertGreater(answered, 0)


# ------------------------------------------------------------------------------------------------ 3, 4, 5, 7. PML on dev
class TestPMLDev(unittest.TestCase):
    def test_large_eps_equals_none(self):
        for seed in SEEDS[:8]:
            for tau in TAUS:
                inst = dev(seed, tau)
                tn = R.run_arm(inst, "NONE")[1]["trees"]
                a = summ(inst, tn)
                for version in ("fav", "state"):
                    tp = X.build(inst, X.pml_chooser(inst, 50.0, version))
                    b = summ(inst, tp)
                    for k in a:
                        if a[k] is None:
                            self.assertIsNone(b[k], k)
                        else:
                            self.assertAlmostEqual(a[k], b[k], delta=1e-9, msg=(seed, tau, version, k))
                    self.assertEqual(leaf_kinds(tn[-1]), leaf_kinds(tp[-1]))
                    first_R = all(o[:2] == ("R", inst.I.types[ti][1][0])
                                  for nd in tn[-1] for (ti, (_, o)) in zip(inst.seq, nd[1]))
                    if first_R:
                        self.assertEqual(set(tn[-1]), set(tp[-1]))

    def _check_ratio(self, inst, trees, keys, bound, tol):
        """max over steps, views, cells, x of P(x|cell)/P0(x) must be <= bound + tol; returns that max."""
        I = inst.I
        views = sorted({tuple(sorted(c)) for c in list(I.views_comb) + list(I.views_prob)}, key=repr)
        P0s = [marg(I.prior, k) for k in keys]
        worst = 0.0
        for t in range(len(trees)):
            for c in views:
                for _, g in cells(I, trees[t], c).items():
                    wy = I.agg(g)
                    for key, P0 in zip(keys, P0s):
                        for x, p in marg(wy, key).items():
                            worst = max(worst, float(p / P0[x]))
                            self.assertLessEqual(float(p / P0[x]), bound + tol, (t, c, x))
        return worst

    def test_eps0_leaks_nothing(self):
        for seed in SEEDS[:10]:
            for tau in TAUS:
                inst = dev(seed, tau)
                I = inst.I
                for version, keys in (("state", [lambda y: y]),
                                      ("fav", [own_asset_tuple(inst), lambda y: I.sec[y]])):
                    trees = X.build(inst, X.pml_chooser(inst, 0.0, version))
                    views = sorted({tuple(sorted(c)) for c in list(I.views_comb) + list(I.views_prob)}, key=repr)
                    for t in range(len(trees)):
                        for c in views:
                            for _, g in cells(I, trees[t], c).items():
                                wy = I.agg(g)
                                for key in keys:
                                    P0 = marg(I.prior, key)
                                    post = marg(wy, key)
                                    for x, p0 in P0.items():
                                        self.assertAlmostEqual(float(post.get(x, 0)), float(p0), delta=1e-9,
                                                               msg=(seed, tau, version, t, c, x))

    def test_ln2_bound_holds(self):
        # eps = ln 2 (required) plus 0.5 and 1.0 (regression: these broke the pre-07:37 rounding)
        for inst in dev_all():
            I = inst.I
            for eps, version, keys in [(e, *vk) for e in (math.log(2), 0.5, 1.0) for vk in (
                    ("state", [lambda y: y]),
                    ("fav", [own_asset_tuple(inst), lambda y: I.sec[y]]))]:
                trees = X.build(inst, X.pml_chooser(inst, eps, version))
                self._check_ratio(inst, trees, keys, math.exp(eps), 1e-9)

    def test_valid_probabilities_and_mass(self):
        for seed in SEEDS[:10]:
            for tau in TAUS:
                inst = dev(seed, tau)
                for eps in (0.0, 0.5, math.log(2), 1.0, 50.0):
                    for version in ("fav", "state"):
                        for aD in (True, False):
                            log = []
                            trees, _ = V25.build_tree(inst.I, inst.seq,
                                                      recording(X.pml_chooser(inst, eps, version, aD), log))
                            for tr in trees:
                                self.assertEqual(sum(tr.values()), 1)
                                self.assertTrue(all(w >= 0 for w in tr.values()))
                            for G, ti, t, parts in log:
                                seen = []
                                for S, mech in parts:
                                    seen += list(S)
                                    for (y, _) in S:
                                        self.assertTrue(all(p >= 0 for p in mech[y].values()))
                                        self.assertEqual(sum(mech[y].values()), 1)
                                self.assertEqual(sorted(seen, key=repr), sorted(G, key=repr))


# ------------------------------------------------------------------------------------------------ rounding bug (real data)
class TestPMLRoundingBug(unittest.TestCase):
    """Regression for the rounding bug found on the pre-07:37 ext_methods.py: each LP entry was rounded with
    limit_denominator(10**9) independently and X took the remainder 1 - sum(non-X).  (a) rounded non-X sum > 1
    (by ~5.6e-17) -> X = 0, no renormalisation -> build_tree 'mass not conserved' (28/80 dev runs at eps = 1.0);
    (b) sum < 1 -> X got an unconstrained ~1e-18 remainder -> tiny refusal cells violating the PML bound
    (ratio 12 vs e^0.5 at 680226)."""

    def test_eps1_mass_conserved_on_dev(self):
        # old code: dev 680220, tau 3/4, eps 1.0, 'fav', allow_D: step 0, world 4: R zA 272854277/379870778 +
        # R hintA 199396302/707786441 = 1 + 15/268867386000521098 -> AssertionError in build_tree
        inst = dev(680220, F(3, 4))
        X.build(inst, X.pml_chooser(inst, 1.0, "fav", True))

    def test_eps_half_bound_holds_on_dev(self):
        # old code: dev 680226, tau 3/4, eps 0.5, 'state', allow_D: after step 1 a view-(0,) X cell of mass
        # ~1.8e-18 held a single world -> P(x|cell)/P0(x) = 12 > e^0.5 = 1.6487
        inst = dev(680226, F(3, 4))
        trees = X.build(inst, X.pml_chooser(inst, 0.5, "state", True))
        TestPMLDev._check_ratio(self, inst, trees, [lambda y: y], math.exp(0.5), 1e-9)


if __name__ == "__main__":
    unittest.main()
