"""V60 engines: R-CG-C and RMIX (V59, in-option mixture) on one grid of planning levels (K, delta).
  K      number of Dirichlet candidate priors (prior_v54, nested draws); the reference prior is always included
  delta  asset margin: planning cap max(p0, C(p0) - delta) under every candidate (V54 `Tight`); privacy limit unchanged
Differences from the V59 engines, both methods alike (V54 rule): no exact-simplex fallback for an option LP whose float
solution cannot be certified; it is solved once more by interior point (n_retry) and dropped if that fails (n_none).
RMIX weights: same exact LP as V59, solved by row generation: exact simplex on a subset of rows, then an exact check of
all rows, add the most violated ones, repeat.  A relaxation optimum that satisfies every row is an optimum of the full LP,
so the value is exactly the V59 value (the vertex may differ when optima tie)."""
from __future__ import annotations

import sys
from collections import defaultdict
from dataclasses import dataclass, replace
from fractions import Fraction as F
from math import gcd, lcm
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "v59_robust_mixing"))
import exact_bland as EB  # noqa: E402
import robust_mix as RM  # noqa: E402
from shared_rows import SharedRows  # noqa: E402
from experiments.v41_core_engine.engine.engine import Policy  # noqa: E402
from experiments.v43_robust_prior.robust import CG, RobustEngine, cfg  # noqa: E402

K_GRID = (5, 10, 20, 40)
D_GRID = (F(0), F(1, 50), F(1, 20))
GRID = tuple((k, d) for k in K_GRID for d in D_GRID)
RETRY = {"highs-ds": "highs-ipm", "highs-ipm": "highs-ds"}


def tag(k, d):
    return f"K{k}/d{float(d):g}"


@dataclass(frozen=True)
class Tight(Policy):
    delta: F = F(0)

    def cap(self, p0):
        return max(p0, Policy.cap(self, p0) - self.delta)


def policy(d):
    return Tight(CG.kind, CG.theta, CG.lam, CG.possibilistic, CG.kappa_rows, CG.caps, F(d))


class Count:
    n_none = n_retry = n_dec_fail = n_refuse_fail = 0

    def solve_problem(self, *a, **k):
        out = super().solve_problem(*a, **k)
        if out is None:
            self.n_retry += 1
            c0 = self.cfg
            self.cfg = replace(c0, method=RETRY[c0.method])
            self.st.n_lp -= 1
            try:
                out = super().solve_problem(*a, **k)
            finally:
                self.cfg = c0
            self.n_none += out is None
        return out

    def note(self, failed, it):
        self.n_dec_fail += bool(failed)
        self.n_refuse_fail += bool(failed) and it[0] == "X"
        return it


class Joint(Count, SharedRows, RobustEngine):
    def __init__(self, inst_ref, cands, d=F(0), method="highs-ds"):
        super().__init__(inst_ref, cands, policy(d), replace(cfg(), exact_fallback=False, method=method))
        self.memo = {}

    def menu(self, G, ti):                                      # memo: the check at RMIX's states reuses states already solved
        key = (ti, frozenset(G.items()))
        if key not in self.memo:
            n = self.n_none
            self.memo[key] = (super().menu(G, ti), self.n_none > n)
        self.last_failed = self.memo[key][1]
        return self.memo[key][0]

    def choose(self, G, ti):
        it = super().choose(G, ti)
        return self.note(self.last_failed, it)


class Mix(Count, SharedRows, RM.RobustSep):
    lazy = True
    compare = None                       # list: record (rows, value lazy, value full) for the solver check

    def __init__(self, inst_ref, cands, d=F(0), method="highs-ds"):
        RobustEngine.__init__(self, inst_ref, cands, policy(d), replace(cfg(), exact_fallback=False, method=method))
        self.tie, self.method, self.cache = "highs", None, {}
        self.cpu, self.count = defaultdict(float), defaultdict(int)

    def _state(self, G, ti):
        n = self.n_none
        s = super()._state(G, ti)
        s["failed"] = self.n_none > n
        return s

    def choose(self, G, ti):
        return self.note(self.state(G, ti)["failed"], super().choose(G, ti))

    def _mixture(self, G, ti, u, base, sideJ, pool):
        (c, g, _, uP, uK, v2), self._ctx = sideJ
        try:
            pb, idx, *_ = self.build_problem(G, ti, option_u=u, base=base, cons=c, groups=g, useP=uP, useK=uK, v2=v2)
        finally:
            self._ctx = []
        zero, n = F(0), len(pool)
        # integer pool matrix: column j of the option LP -> numerators over one common denominator
        mat = [[m[y].get(o, zero) for m in pool] for (y, o), _ in sorted(idx.items(), key=lambda kv: kv[1])]
        den = lcm(*[v.denominator for r in mat for v in r])
        mat = [[v.numerator * (den // v.denominator) for v in r] for r in mat]
        rows, seen = [], set()
        for row in pb.ub_rows:
            dr = lcm(*[a.denominator for a in row.values()])
            v = [0] * n
            for j, a in row.items():
                k = a.numerator * (dr // a.denominator)
                for i, x in enumerate(mat[j]):
                    if x:
                        v[i] += k * x
            if max(v) <= 0:
                continue
            q = gcd(*v)
            v = tuple(a // q for a in v)
            if v not in seen:
                seen.add(v)
                rows.append(v)
        obj = [sum((a * mat[j][i] for j, a in enumerate(pb.c) if a and mat[j][i]), zero) / den for i in range(n)]
        solve = lambda rs: EB.lp_max(obj, [list(r) for r in rs], [zero] * len(rs), [[F(1)] * n], [F(1)])  # noqa: E731
        res = self._lazy(solve, rows) if self.lazy else solve(rows)
        if self.compare is not None:
            full = solve(rows)
            self.compare.append((len(rows), None if res is None else res[0], None if full is None else full[0]))
        if res is None:
            return None
        mech = {y: defaultdict(F) for y in base}
        for lam, m in zip(res[1], pool):
            if lam:
                for y, d in m.items():
                    for o, p in d.items():
                        mech[y][o] += lam * p
        return {y: {o: p for o, p in d.items() if p} for y, d in mech.items()}

    def _lazy(self, solve, rows):
        act = []
        while True:
            res = solve([rows[i] for i in act])
            if res is None:
                return None
            d = lcm(*[F(x).denominator for x in res[1]])
            x = [int(F(v) * d) for v in res[1]]
            bad = []
            for i, r in enumerate(rows):
                s = sum(a * b for a, b in zip(r, x) if b)
                if s > 0:
                    bad.append((s / (d * max(map(abs, r))), i))
            if not bad:
                self.count["mix_rows_active"] = max(self.count["mix_rows_active"], len(act))
                self.count["mix_rows_all"] = max(self.count["mix_rows_all"], len(rows))
                return res
            act += [i for _, i in sorted(bad, key=lambda t: (-t[0], t[1]))[:4]]


def same_state(joint, mix, trees):
    """states of `trees` (reference weights): [(mass, joint value, mixture value, a joint LP failed)]."""
    out = []
    for t, _, G in RM.infosets(joint.inst, trees):
        j = max(it[3] for it in joint.menu(G, t))
        out.append((sum(G.values()), j, RM.best(mix.state(G, t)["RMIX"])[3], joint.last_failed))
    return out


class CandAudit:
    """independent of the engine: number of candidate priors under which some reached prefix exceeds the planning asset
    cap (margin d) or the privacy limit.  Exact integers."""

    def __init__(self, inst, cands):
        self.I = inst
        self.P = []
        for p in cands:
            d = lcm(*[x.denominator for x in p])
            self.P.append([x.numerator * (d // x.denominator) for x in p])
        self.V = [(Yv, [F(sum(p[y] for y in Yv), sum(p)) for p in self.P]) for _, _, Yv in inst.vsets()]

    def groups(self, trees, ref):
        """likelihood weights (prior removed) per observation group: [(view, t, key, {y: int})]"""
        I, out = self.I, []
        for t, tr in enumerate(trees):
            r = I.types[t - 1][0] if t else None
            for c in sorted(set(I.views_comb) | set(I.views_prob)):
                g = defaultdict(lambda: defaultdict(F))
                for (y, h), w in tr.items():
                    if w:
                        g[tuple((s, o) for s, (a, o) in enumerate(h) if a in c)][y] += w / ref[y]
                for k, d in g.items():
                    m = lcm(*[v.denominator for v in d.values()])
                    out.append((c, t, r, k, {y: v.numerator * (m // v.denominator) for y, v in d.items()}))
        return out

    def count(self, trees, ref, d):
        I = self.I
        gs = self.groups(trees, ref)
        bad = 0
        for a, p in enumerate(self.P):
            caps = [(Yv, max(q[a], min(max(F(3, 4), q[a]), 3 * q[a]) - d)) for Yv, q in self.V if 0 < q[a] < 1]
            caps = [(Yv, c.numerator, c.denominator) for Yv, c in caps if c < 1]
            V1, hit = {}, False
            for c, t, r, k, g in gs:                                  # increasing t
                w = {y: v * p[y] for y, v in g.items()}
                z = sum(w.values())
                if t and c in I.views_comb and any(sum(v for y, v in w.items() if y in Yv) * de > nu * z for Yv, nu, de in caps):
                    hit = True
                    break
                if c in I.views_prob:
                    s = defaultdict(int)
                    for y, v in w.items():
                        s[I.sec[y]] += v
                    V1[c, t, k] = v1 = F(max(s.values()), z)
                    if t and r in c and v1 > max(I.tau, V1[c, t - 1, tuple(e for e in k if e[0] < t - 1)]):
                        hit = True
                        break
            bad += hit
        return bad
