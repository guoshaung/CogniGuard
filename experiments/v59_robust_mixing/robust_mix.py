"""V59: the separated baselines of v32 (sep_baselines.menus) with the robust mechanism of R-CG-C.

RobustSep extends v43 RobustEngine, so candidate priors, posterior caps, reconstruction check, exact zero-tolerance
certification, utility and the option LP solver are the code R-CG-C runs.  Per information set, per option u:
  LP_K  option LP with the asset-side rows (kappa rows + recovery caps) of ALL candidate priors, no privacy rows
  LP_P  option LP with the privacy rows of ALL candidate priors, no asset-side rows
  CMB   per-world minimum of LP_K and LP_P (rest = refusal), as in v32
and the menus (every executed channel is certified jointly under ALL candidate priors)
  RMIX  = B4mix-same : X, R, D, LP_K, LP_P, CMB + best certified mixture of ONE option's candidates
  RSEL  = SEP-Select : X, R, D, LP_K, LP_P
  RSEP  = SEP-Cert   : own choice of the privacy-only controller if jointly certified, else of the asset-only one, else X
Selection: highest reference-prior utility, the frozen tie order (LP, R, D, X, MIX; then option order).
tie='highs' : certified HiGHS vertex, the solver of R-CG-C (registered).
tie='bland' : exact Bland vertex, the tie rule of B4mix-same (consistency check with one prior only).
Several methods share one engine; a state is solved once, but every method is charged the full CPU time of what it uses.
"""
from __future__ import annotations

import time
from collections import defaultdict
from fractions import Fraction as F

import exact_bland as EB
import r2_methods as M
from experiments.v41_core_engine.engine.engine import ORDER
from experiments.v41_core_engine.engine.instance import InvariantError, XOUT
from experiments.v41_core_engine.engine.lp import to_mech
from experiments.v43_robust_prior.robust import CG, RobustEngine, cfg

METHODS = ("RMIX", "RSEL", "RSEP")
BASE = {"RMIX": "B4mix-same", "RSEL": "SEP-Select", "RSEP": "SEP-Cert"}
ORD = {**ORDER, "MIX": 4}


def best(items):
    return min(items, key=lambda it: (-it[3], ORD[it[0]], it[1]))


class RobustSep(RobustEngine):
    def __init__(self, inst_ref, cand_priors, tie="highs"):
        super().__init__(inst_ref, cand_priors, CG, cfg())
        self.tie, self.method, self.cache = tie, None, {}
        self.cpu = defaultdict(float)
        self.count = defaultdict(int)

    # ------------------------------------------------------------------------------------------- option LP
    def solve_problem(self, problem, idx, allowed, xs, cons, groups, cap_cons, useP, useK, v2, cache_key=None):
        if self.tie == "highs":
            return super().solve_problem(problem, idx, allowed, xs, cons, groups, cap_cons, useP, useK, v2, cache_key)
        self.st.n_lp += 1
        zero = F(0)
        dense = lambda rows: [[r.get(j, zero) for j in range(problem.n)] for r in rows]  # noqa: E731
        ys = sorted(xs, key=repr)                                       # v26/v27 column and row order (worlds by repr)
        perm = [idx[(y, o)] for y in ys for o in allowed[y]]
        cols = lambda rows: [[r[j] for j in perm] for r in dense(rows)]  # noqa: E731
        eq = [{idx[(y, o)]: F(1) for o in allowed[y]} for y in ys]
        got = EB.lp_max([problem.c[j] for j in perm], cols(problem.ub_rows), [zero] * len(problem.ub_rows), cols(eq),
                        [F(1)] * len(eq))
        if got is None:
            return None
        x = [zero] * problem.n
        for j, v in zip(perm, got[1]):
            x[j] = v
        mech = to_mech(x, idx, allowed)
        ok, _, _, cert = self.certify(None, cons, groups, cap_cons, mech, useP, useK, v2)
        return (mech, cert, True, "BLAND") if ok else None

    # ------------------------------------------------------------------------------------------- one state
    def state(self, G, ti):
        key = (ti, frozenset(G.items()) if self.tie == "highs" else tuple(G.items()))
        if key not in self.cache:
            self.cache[key] = self._state(G, ti)
        return self.cache[key]

    def _state(self, G, ti):
        inst, U = self.inst, self.U_eta
        c0 = time.process_time()
        r, opts = inst.types[ti]
        base = inst.agg(G)
        cons, groups = inst.priv_constraints(G, r), inst.km2_groups(G, r, self.st)
        if self.tie == "bland":                                         # v26/v27 row order: views, then first appearance in G
            cons = [(c, inst.agg(g)) for c in inst.views_prob if r in c for g in inst.group_by_view(G, c).values()]
        if any(g[4] for g in groups):
            raise InvariantError("information set reached with an existing new KM-v2 reconstruction")
        caps = self.cap_constraints(groups)
        full = []
        for e, rat in zip(self.cands, self.ratios):
            Gk = {nd: w * rat[nd[0]] for nd, w in G.items() if w}
            gk = e.inst.km2_groups(Gk, r)
            if any(g[4] for g in gk):
                raise InvariantError("candidate prior: information set already carries a new reconstruction")
            full.append((e, Gk, e.inst.priv_constraints(Gk, r), gk, e.cap_constraints(gk)))
        # side -> (cons, groups, caps, useP, useK, v2) of the reference prior, and the same for the other candidates
        side = {"J": ((cons, groups, caps, True, True, True), full),
                "K": (([], groups, caps, False, True, True), [(e, Gk, [], g, cp) for e, Gk, _, g, cp in full]),
                "P": ((cons, None, [], True, False, False), [(e, Gk, c, None, []) for e, Gk, c, _, _ in full])}

        def cert(s, mech):
            (c, g, cp, uP, uK, v2), self._ctx = side[s]
            try:
                return self.certify(None, c, g, cp, mech, uP, uK, v2)[0]
            finally:
                self._ctx = []

        def item(kind, oi, u, mech):
            return (kind, oi, u, self.value(base, mech, U), mech, r, mech)

        Xm = {y: {XOUT: F(1)} for y in base}
        X = item("X", -1, None, Xm)
        if not cert("J", Xm):
            raise InvariantError("constant refusal failed robust certification")
        det, own, lp, pools = [X], {"K": [X], "P": [X]}, {"K": [], "P": []}, []
        t = {"RSEP": 0.0, "RSEL": 0.0, "RMIX": 0.0}
        t0 = time.process_time() - c0                                   # rows / groups: needed by every method
        c0 = time.process_time()
        sides = []
        for oi, u in enumerate(opts):
            dm = [("R", {y: {("R", u, inst.values[u][y]): F(1)} for y in base})]
            if self.cfg.eta is None or self.cfg.eta <= inst.beta:
                dm.append(("D", {y: {("D", u, inst.classes[u][y]): F(1)} for y in base}))
            sol = {}
            for s in "KP":
                (c, g, _, uP, uK, v2), self._ctx = side[s]
                try:
                    pb, idx, al, xs, cp = self.build_problem(G, ti, option_u=u, base=base, cons=c, groups=g, useP=uP,
                                                             useK=uK, v2=v2)
                    got = self.solve_problem(pb, idx, al, xs, c, g, cp, uP, uK, v2)
                finally:
                    self._ctx = []
                sol[s] = got[0] if got is not None else None
            sides.append((oi, u, dm, sol))
        t0 += time.process_time() - c0
        c0 = time.process_time()                                        # the two single-side controllers' own menus
        for oi, u, dm, sol in sides:
            for s in "KP":
                own[s] += [item(k, oi, u, m) for k, m in dm if cert(s, m)]
                if sol[s] is not None:
                    own[s].append(item("LP", oi, u, sol[s]))
        sep = X
        for s in "PK":
            it = best(own[s])
            if it[0] == "X" or cert("J", it[4]):
                sep = it
                break
        t["RSEP"] = t0 + time.process_time() - c0
        c0 = time.process_time()
        for oi, u, dm, sol in sides:
            det += [item(k, oi, u, m) for k, m in dm if cert("J", m)]
            for s in "KP":
                if sol[s] is not None:
                    ok = cert("J", sol[s])
                    self.count[f"LP{s}_joint_ok_{ok}"] += 1
                    if ok:
                        lp[s].append(item("LP", oi, u, sol[s]))
        sel = det + lp["K"] + lp["P"]
        t["RSEL"] = t0 + time.process_time() - c0
        c0 = time.process_time()
        cmb, mix = [], []
        for oi, u, dm, sol in sides:
            pool = [Xm] + [m for _, m in dm] + [m for m in (sol["K"], sol["P"]) if m is not None]
            if sol["K"] is not None and sol["P"] is not None:
                mc = M.combine_min(sol["K"], sol["P"])
                pool.append(mc)
                if cert("J", mc):
                    cmb.append(item("LP", oi, u, mc))
            m = self._mixture(G, ti, u, base, side["J"], pool)
            ok = m is not None and cert("J", m)
            self.count[f"mixture_certified_{ok}"] += 1
            if ok:
                mix.append(("MIX", -2, None, self.value(base, m, U), m, r, m))
        t["RMIX"] = t["RSEL"] + time.process_time() - c0
        return {"RSEP": [sep], "RSEL": sel, "RMIX": sel + cmb + mix, "cpu": t}

    def _mixture(self, G, ti, u, base, sideJ, pool):
        """exact LP over the mixture weights; rows = the joint LP rows of R-CG-C (all candidates) applied to the pool."""
        (c, g, _, uP, uK, v2), self._ctx = sideJ
        try:
            pb, idx, *_ = self.build_problem(G, ti, option_u=u, base=base, cons=c, groups=g, useP=uP, useK=uK, v2=v2)
        finally:
            self._ctx = []
        zero = F(0)
        cols = [[zero] * len(idx) for _ in pool]
        for x, m in zip(cols, pool):
            for (y, o), j in idx.items():
                x[j] = m[y].get(o, zero)
        rows, seen = [], set()
        for row in pb.ub_rows:                                          # drop void rows and proportional duplicates
            v = [sum((a * x[j] for j, a in row.items() if x[j]), zero) for x in cols]
            mx = max(map(abs, v))
            k = tuple(a / mx for a in v) if mx else None
            if k is not None and k not in seen and max(v) > 0:
                seen.add(k)
                rows.append(v)
        obj = [sum((a * x[j] for j, a in enumerate(pb.c) if a and x[j]), zero) for x in cols]
        res = EB.lp_max(obj, rows, [zero] * len(rows), [[F(1)] * len(pool)], [F(1)])
        if res is None:
            return None
        mech = {y: defaultdict(F) for y in base}
        for lam, m in zip(res[1], pool):
            if lam:
                for y, d in m.items():
                    for o, p in d.items():
                        mech[y][o] += lam * p
        return {y: {o: p for o, p in d.items() if p} for y, d in mech.items()}

    # ------------------------------------------------------------------------------------------- trees
    def choose(self, G, ti):
        s = self.state(G, ti)
        self.cpu[self.method] += s["cpu"][self.method]
        self.count["decisions_" + self.method] += 1
        return best(s[self.method])

    def tree(self, method):
        self.method = method
        return self.build()[0]


def infosets(inst, trees):
    """[(t, requester view key, nodes)] of a tree, as Engine.build visits them."""
    for t, (r, _) in enumerate(inst.types):
        g = defaultdict(dict)
        for (y, h), w in trees[t].items():
            if w:
                g[inst.view_key((r,), y, h)][(y, h)] = w
        for k in sorted(g, key=repr):
            yield t, k, g[k]


def step_values(eng: RobustSep, joint_engine, trees):
    """at every state of `trees`: visit probability, best certified utility of the joint controller (exact), of the
    joint controller with the exact simplex if a separated method is higher, and of the three separated methods."""
    out = []
    for t, k, G in infosets(eng.inst, trees):
        j = max(it[3] for it in joint_engine.menu(G, t))
        s = eng.state(G, t)
        row = {"t": t, "mass": sum(G.values()), "R-CG-C": j, **{m: best(s[m])[3] for m in METHODS}}
        out.append(row)
    return out
