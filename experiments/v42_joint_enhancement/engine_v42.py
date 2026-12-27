"""V42 prototypes built on the V41 high-performance engine.

Methods:
  * CG-X / GP-C-X: one joint channel over the union alphabet of all options at the
    information set (shared refusal X; observable option identity in every R/D output).
  * CG-L1 / CG-L2 (and GP-C-L*): finite-horizon lookahead over the certified menu.
      L1: among current single-step optimal items, pick the one with largest future
          expected utility under the base one-step policy (full rollout).
      L2: pick the current item maximizing current expected utility + optimal
          next-step expected utility (H=2 receding horizon).
    Both are finite-candidate / finite-horizon heuristics, not global optima.
  * CG-XL*: cross-option union menu + lookahead.
  * Sep-Mix: B4mix-same baseline (K-only LP, P-only LP, min-combination, and best
    certified mixture within one option's candidate pool).

No changes are made to the frozen V41 engine or to old experiments.
"""
from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction as F

from experiments.v41_core_engine.engine.engine import (
    Engine, Policy, Config, Stats, ORDER, XOUT,
)
from experiments.v41_core_engine.engine.instance import InvariantError
from experiments.v41_core_engine.engine.lp import (
    LPProblem, solve_float, active_reconstruct, round_reconstruct, exact_lp_max,
    to_mech,
)

# Keep original relative order; new candidates never beat an original item on exact ties.
ORDER_V42 = {"LP": 0, "R": 1, "D": 2, "X": 3, "LPX": 4, "MIX": 5}


def build_problem_allowed(eng: Engine, ti, allowed, base, cons, groups,
                          useP=True, useK=True, v2=True, kappa=None):
    """Generalisation of Engine.build_problem for an arbitrary per-world allowed output map.

    The observable message is the full output tuple `(kind, option, payload)` for R/D and
    the single shared `("X",)` for refusal.  Thus option identity and message source are
    part of inference; outputs that are identical as full observable messages (e.g. repeated
    options or the shared refusal) collapse to one variable per world and are pooled by all
    certification routines.
    """
    inst = eng.inst
    xs = sorted(base.keys())
    idx = {}
    for y in xs:
        # collapse duplicate observable outputs while preserving deterministic order
        seen_y = set()
        for o in allowed[y]:
            if o in seen_y:
                continue
            seen_y.add(o)
            idx[(y, o)] = len(idx)
    n = len(idx)
    z = sum(base.values(), F(0))
    U = eng.U_eta
    c = [F(0)] * n
    for (y, o), j in idx.items():
        c[j] = base[y] / z * U(o)
    eq_rows = [{idx[(y, o)]: F(1) for o in allowed[y] if (y, o) in idx} for y in xs]
    ub_rows = []
    outs = sorted({o for y in xs for o in allowed[y] if (y, o) in idx}, key=repr)

    # privacy posterior rows (same as V41)
    if useP and cons is not None:
        seen = set()
        for _, b in cons:
            kb = tuple(sorted(b.items(), key=lambda kv: repr(kv[0])))
            if kb in seen:
                continue
            seen.add(kb)
            thr = max(inst.tau, eng.V1(b, inst.sec))
            for o in outs:
                ys_o = [y for y in b if (y, o) in idx]
                if not ys_o:
                    continue
                for s in inst.S:
                    row = {}
                    for y in ys_o:
                        w = b[y]
                        v = w * ((1 if inst.sec[y] == s else 0) - thr)
                        if v:
                            row[idx[(y, o)]] = v
                    if row:
                        ub_rows.append(row)

    # KM-v2 kappa rows (same as V41; controlled by policy kappa_rows)
    kappa = eng.cfg.kappa if kappa is None else kappa
    kr = eng.policy.possibilistic if eng.policy.kappa_rows is None else eng.policy.kappa_rows
    if useK and groups is not None and kr:
        rows_seen = set()
        comp = inst.compiled()
        for cview, ik, wy, pre, broken in groups:
            if broken:
                eng.st.invariant_breaks += 1
                raise InvariantError("group already carries a new reconstruction")
            supp = frozenset(wy)
            zg = sum(wy.values(), F(0))
            for wi, sets in enumerate(comp):
                if wi in pre:
                    continue
                for _, YA in sets:
                    inter = supp & YA
                    if not inter:
                        continue
                    if supp <= YA:
                        eng.st.invariant_breaks += 1
                        raise InvariantError("compiled witness covers the support")
                    k_eff = max(kappa, sum((wy[y] for y in inter), F(0)) / zg)
                    for o in outs:
                        em = [y for y in wy if (y, o) in idx]
                        if not any(y in YA for y in em):
                            continue
                        row = {}
                        for y in em:
                            v = wy[y] * ((1 if y in YA else 0) - k_eff)
                            if v:
                                row[idx[(y, o)]] = v
                        if not row:
                            continue
                        key = tuple(sorted(row.items()))
                        if key in rows_seen:
                            continue
                        rows_seen.add(key)
                        ub_rows.append(row)

    # CG asset-cap rows
    cap_cons = []
    if eng.policy.caps and groups is not None:
        cap_cons = eng.cap_constraints(groups)
        seen = set()
        for wy, Yv, cap in cap_cons:
            for o in outs:
                em = [y for y in wy if (y, o) in idx]
                if not any(y in Yv for y in em):
                    continue
                row = {}
                for y in em:
                    v = wy[y] * ((1 if y in Yv else 0) - cap)
                    if v:
                        row[idx[(y, o)]] = v
                if not row:
                    continue
                key = tuple(sorted(row.items()))
                if key in seen:
                    continue
                seen.add(key)
                ub_rows.append(row)

    eng.st.lp_max_cols = max(eng.st.lp_max_cols, n)
    eng.st.lp_max_rows = max(eng.st.lp_max_rows, len(ub_rows))
    problem = LPProblem(n, c, eq_rows, ub_rows,
                        {y: [idx[(y, o)] for o in allowed[y] if (y, o) in idx] for y in xs}, 0)
    return problem, idx, allowed, xs, cap_cons


def _mech_sig(G, cert):
    return tuple(sorted((y, tuple(sorted(((repr(o), str(p)) for o, p in d.items() if p))))
                        for y, d in cert.items() if d and y in {nd[0] for nd in G}))


class V42Engine(Engine):
    def __init__(self, inst, policy=None, config=None, cross=False, look=None):
        super().__init__(inst, policy, config)
        self.cross = bool(cross)
        self.look = look  # None | "L1" | "L2"
        self._roll = None
        self._memo_next = {}
        self._memo_roll = {}
        self._look_candidates = 0
        self._look_evals = 0
        self._look_cache_hits = 0

    # ---------------------------------------------------------------- menu with optional cross-option LP
    def menu(self, G, ti):
        items = super().menu(G, ti)
        if not self.cross:
            return items
        inst = self.inst
        r, opts = inst.types[ti]
        base = inst.agg(G)
        useP = self.cfg.mode in ("joint", "prob")
        useK = self.cfg.mode in ("joint", "comb")
        v2 = useK and self.cfg.km == "v2"
        cons = inst.priv_constraints(G, r) if useP else []
        groups = inst.km2_groups(G, r, self.st) if v2 else None
        if groups is not None and any(g[4] for g in groups):
            self.st.invariant_breaks += 1
            raise InvariantError("information set reached with an existing new KM-v2 reconstruction")
        dD = self.cfg.eta is None or self.cfg.eta <= inst.beta
        allowed = {}
        for y in base:
            outs = []
            for u in opts:
                outs.append(("R", u, inst.values[u][y]))
                if dD:
                    outs.append(("D", u, inst.classes[u][y]))
            outs.append(XOUT)
            allowed[y] = list(dict.fromkeys(outs))
        cap_all = self.cap_constraints(groups) if (self.policy.caps and groups is not None) else []
        problem, idx, allowed, xs, cap_cons = build_problem_allowed(
            self, ti, allowed, base, cons, groups, useP=useP, useK=useK, v2=v2)
        solved = self.solve_problem(problem, idx, allowed, xs, cons, groups, cap_cons,
                                    useP, useK, v2)
        if solved is None:
            return items
        mech, cert, certified, level = solved
        if cert is None:
            cert = mech
        val = self.value(base, cert, self.U_eta)
        items.append(("LPX", -2, None, val, cert, r, mech))
        return items

    # ---------------------------------------------------------------- tie / lookahead selection
    def _order_key(self, it):
        return (ORDER_V42.get(it[0], 99), it[1])

    def pick_one(self, G, ti):
        items = self.menu(G, ti)
        if not items:
            raise InvariantError("empty menu")
        top = max(it[3] for it in items)
        return min((it for it in items if it[3] == top), key=self._order_key)

    def _transition(self, G, ti, cert):
        r = self.inst.types[ti][0]
        new = defaultdict(F)
        for (y, hist), w in G.items():
            if not w:
                continue
            for o, p in cert.get(y, {}).items():
                if p:
                    new[(y, hist + ((r, o),))] += w * p
        return dict(new)

    def _rollout_engine(self):
        if self._roll is None:
            self._roll = V42Engine(self.inst, self.policy, self.cfg,
                                   cross=self.cross, look=None)
            self._roll.st = self.st              # count LP/cert time in the main stats
            self._roll._lp_cache = self._lp_cache
        return self._roll

    def _group_tree(self, tree, t):
        inst = self.inst
        r, _ = inst.types[t]
        groups = defaultdict(dict)
        for (y, hist), w in tree.items():
            if w:
                groups[inst.view_key((r,), y, hist)][(y, hist)] = w
        return groups

    def _tree_sig(self, tree):
        return tuple(sorted((y, hist, str(w)) for (y, hist), w in tree.items() if w))

    def _next_step_value(self, tree, t_next):
        H = len(self.inst.types)
        z = sum(tree.values(), F(0))
        if z == 0 or t_next >= H:
            return F(0)
        sig = (t_next, self._tree_sig(tree))
        hit = self._memo_next.get(sig)
        if hit is not None:
            self._look_cache_hits += 1
            return hit
        self._look_evals += 1
        rol = self._rollout_engine()
        groups = self._group_tree(tree, t_next)
        total = F(0)
        for k in sorted(groups, key=repr):
            Gn = groups[k]
            it = rol.pick_one(Gn, t_next)
            total += sum(Gn.values(), F(0)) * it[3]
        val = total / z
        self._memo_next[sig] = val
        return val

    def _rollout_total(self, tree, start_t):
        """Conditional expected sum of utilities from start_t to H-1 under base immediate policy."""
        H = len(self.inst.types)
        z = sum(tree.values(), F(0))
        if z == 0 or start_t >= H:
            return F(0)
        sig = (start_t, self._tree_sig(tree))
        hit = self._memo_roll.get(sig)
        if hit is not None:
            self._look_cache_hits += 1
            return hit
        self._look_evals += 1
        rol = self._rollout_engine()
        cur = dict(tree)
        total = F(0)
        for t in range(start_t, H):
            groups = self._group_tree(cur, t)
            new = defaultdict(F)
            step = F(0)
            for k in sorted(groups, key=repr):
                Gn = groups[k]
                it = rol.pick_one(Gn, t)
                step += sum(Gn.values(), F(0)) * it[3]
                for nd, w in self._transition(Gn, t, it[4]).items():
                    new[nd] += w
            total += step / z
            cur = dict(new)
        self._memo_roll[sig] = total
        return total

    def choose(self, G, ti):
        t = len(next(iter(G))[1]) if G else 0
        H = len(self.inst.types)
        items = self.menu(G, ti)
        if not items:
            raise InvariantError("empty menu")
        top = max(it[3] for it in items)
        if top == 0 and all(it[0] == "X" or it[3] == 0 for it in items):
            self.st.n_infosets_x_only += 1
        best_now = min((it for it in items if it[3] == top), key=self._order_key)
        if self.look is None or t >= H - 1:
            return best_now
        if self.look == "L1":
            top_items = sorted((it for it in items if it[3] == top), key=self._order_key)
            self._look_candidates += len(top_items)
            if len(top_items) <= 1:
                return top_items[0] if top_items else best_now
            best = None
            for it in top_items:
                self._look_evals += 1
                new = self._transition(G, ti, it[4])
                fut = self._rollout_total(new, t + 1)
                key = (-fut, self._order_key(it))
                if best is None or key < best[0]:
                    best = (key, it)
            return best[1]
        if self.look == "L2":
            ordered = sorted(items, key=self._order_key)
            self._look_candidates += len(ordered)
            seen = set()
            best = None
            for it in ordered:
                csig = _mech_sig(G, it[4])
                if csig in seen:
                    continue
                seen.add(csig)
                self._look_evals += 1
                new = self._transition(G, ti, it[4])
                fut = self._next_step_value(new, t + 1)
                score = it[3] + fut
                key = (-score, self._order_key(it))
                if best is None or key < best[0]:
                    best = (key, it)
            return best[1]
        raise ValueError(self.look)

    def run(self):
        # clear per-run lookahead memo tables so repeated runs are clean
        self._memo_next.clear()
        self._memo_roll.clear()
        res = super().run()
        res["stats"]["look_candidates"] = self._look_candidates
        res["stats"]["look_evals"] = self._look_evals
        res["stats"]["look_cache_hits"] = self._look_cache_hits
        res["config"]["cross"] = self.cross
        res["config"]["look"] = self.look
        return res


class SepMixEngine(Engine):
    """B4mix-same baseline (Sep-Mix) implemented on V41 LP/certification primitives."""

    def __init__(self, inst, policy=None, config=None):
        super().__init__(inst, policy, config)

    def _order_key(self, it):
        return (ORDER_V42.get(it[0], 99), it[1])

    def _lp_problem_candidate(self, ti, allowed, base, cons, groups, useP, useK, v2):
        cap0 = self.cap_constraints(groups) if (self.policy.caps and groups is not None) else []
        problem, idx, allowed, xs, cap_cons = build_problem_allowed(
            self, ti, allowed, base, cons, groups, useP=useP, useK=useK, v2=v2)
        solved = self.solve_problem(problem, idx, allowed, xs, cons, groups, cap_cons,
                                    useP, useK, v2)
        if solved is None:
            return None
        mech, cert, certified, level = solved
        return mech

    @staticmethod
    def _combine_min(mK, mP, base):
        out = {}
        for y in base:
            d = {}
            for o in set(mK.get(y, {})) | set(mP.get(y, {})):
                if o == XOUT:
                    continue
                p = min(mK.get(y, {}).get(o, F(0)), mP.get(y, {}).get(o, F(0)))
                if p:
                    d[o] = p
            rest = F(1) - sum(d.values(), F(0))
            if rest:
                d[XOUT] = rest
            out[y] = d
        return out

    def _best_mixture(self, ti, base, pool, cons, groups, cap_cons_all):
        """Max utility over convex hull of pool channels under the joint CG-C rows."""
        if not pool:
            return None
        allowed = {y: sorted({o for m in pool for o, p in m.get(y, {}).items() if p}, key=repr)
                   for y in base}
        if any(not allowed[y] for y in base):
            return None
        problem, idx, allowed, xs, _ = build_problem_allowed(
            self, ti, allowed, base, cons, groups, useP=True, useK=True, v2=True)
        # channel columns as vectors over problem columns
        cols = []
        for m in pool:
            vec = [F(0)] * problem.n
            for (y, o), j in idx.items():
                p = m.get(y, {}).get(o, F(0))
                if p:
                    vec[j] = p
            cols.append(vec)
        k = len(cols)
        cvec = [sum((problem.c[j] * cols[i][j] for j in range(problem.n)), F(0)) for i in range(k)]
        ub = []
        for row in problem.ub_rows:
            d = {}
            for i in range(k):
                v = sum((coef * cols[i][j] for j, coef in row.items()), F(0))
                if v:
                    d[i] = v
            if d:
                ub.append(d)
        mixprob = LPProblem(k, cvec, [{i: F(1) for i in range(k)}], ub, {0: list(range(k))}, 0)
        self.st.n_lp += 1
        self.st.lp_max_cols = max(self.st.lp_max_cols, k)
        self.st.lp_max_rows = max(self.st.lp_max_rows, len(ub))
        x = None
        res = solve_float(mixprob, method=self.cfg.method)
        self.st.t_float += res.solver_time
        if res.status == 0 and res.x is not None:
            t0 = time.perf_counter()
            x = active_reconstruct(mixprob, res, self.cfg.tol_supp, self.cfg.tol_tight, self.cfg.max_den)
            if x is None:
                x = round_reconstruct(mixprob, res, self.cfg.tol_supp, self.cfg.max_den)
            self.st.t_recon += time.perf_counter() - t0
        if x is None:
            t0 = time.perf_counter()
            got = exact_lp_max(mixprob.c, mixprob)
            self.st.t_exact += time.perf_counter() - t0
            self.st.n_exact_fallback += 1
            if got is None:
                return None
            x = got[1]
        mech = defaultdict(lambda: defaultdict(F))
        for i, m in enumerate(pool):
            if x[i]:
                for y, d in m.items():
                    for o, p in d.items():
                        if p:
                            mech[y][o] += x[i] * p
        mech = {y: {o: p for o, p in d.items() if p} for y, d in mech.items()}
        ok, why, ex, cert = self.certify(None, cons, groups, cap_cons_all, mech, True, True, True)
        if not ok:
            self.st.n_cert_fail[why] += 1
            return None
        return mech, cert

    def menu(self, G, ti):
        inst = self.inst
        r, opts = inst.types[ti]
        base = inst.agg(G)
        cons = inst.priv_constraints(G, r)
        groups = inst.km2_groups(G, r, self.st)
        if groups is not None and any(g[4] for g in groups):
            self.st.invariant_breaks += 1
            raise InvariantError("information set reached with an existing new KM-v2 reconstruction")
        cap_all = self.cap_constraints(groups) if self.policy.caps else []
        dD = self.cfg.eta is None or self.cfg.eta <= inst.beta
        Xmech = {y: {XOUT: F(1)} for y in base}
        ok, why, ex, cert = self.certify(None, cons, groups, cap_all, Xmech, True, True, True)
        if not ok:
            raise InvariantError(f"constant refusal failed certification: {why}")
        items = [("X", -1, None, self.value(base, cert, self.U_eta), cert, r, ex)]
        for oi, u in enumerate(opts):
            Rm = {y: {("R", u, inst.values[u][y]): F(1)} for y in base}
            Dm = {y: {("D", u, inst.classes[u][y]): F(1)} for y in base}
            for kind, mech in (("R", Rm), ("D", Dm)) if dD else (("R", Rm),):
                ok, why, ex, cert = self.certify(None, cons, groups, cap_all, mech, True, True, True)
                if ok:
                    items.append((kind, oi, u, self.value(base, cert, self.U_eta), cert, r, ex))
        for oi, u in enumerate(opts):
            allowed = {y: [("R", u, inst.values[u][y])] +
                       ([("D", u, inst.classes[u][y])] if dD else []) + [XOUT] for y in base}
            mK = self._lp_problem_candidate(ti, allowed, base, [], groups, False, True, True)
            mP = self._lp_problem_candidate(ti, allowed, base, cons, None, True, False, False)
            pool = [Xmech]
            for kind, mm in (("R", {y: {("R", u, inst.values[u][y]): F(1)} for y in base}),
                             ("D", {y: {("D", u, inst.classes[u][y]): F(1)} for y in base})):
                if kind == "D" and not dD:
                    continue
                pool.append(mm)
            if mK is not None:
                pool.append(mK)
            if mP is not None:
                pool.append(mP)
            for tag, mm in (("LPK", mK), ("LPP", mP)):
                if mm is None:
                    continue
                ok, why, ex, cert = self.certify(None, cons, groups, cap_all, mm, True, True, True)
                if ok:
                    val = self.value(base, cert, self.U_eta)
                    items.append(("LP", oi, u, val, cert, r, ex))
            if mK is not None and mP is not None:
                mC = self._combine_min(mK, mP, base)
                pool.append(mC)
                ok, why, ex, cert = self.certify(None, cons, groups, cap_all, mC, True, True, True)
                if ok:
                    val = self.value(base, cert, self.U_eta)
                    items.append(("LP", oi, u, val, cert, r, ex))
            mx = self._best_mixture(ti, base, pool, cons, groups, cap_all)
            if mx is not None:
                mech, cert = mx
                val = self.value(base, cert, self.U_eta)
                items.append(("MIX", oi, u, val, cert, r, mech))
        return items

    def choose(self, G, ti):
        items = self.menu(G, ti)
        if not items:
            raise InvariantError("empty menu")
        top = max(it[3] for it in items)
        if top == 0 and all(it[0] == "X" or it[3] == 0 for it in items):
            self.st.n_infosets_x_only += 1
        return min((it for it in items if it[3] == top), key=self._order_key)


def make_engine(inst, method, solver_mode="certified", **cfgkw):
    """Construct one V42/V41 method by name on a V41 snapshot."""
    cg_pol = Policy("C", F(3, 4), F(3), True, None, True)
    gp_pol = Policy("C", F(3, 4), F(3), False, None, True)
    cfg = Config(mode="joint", sel="IMMEDIATE", kappa=F(999, 1000), solver_mode=solver_mode, **cfgkw)

    if method == "Sep-Mix":
        return SepMixEngine(inst, cg_pol, cfg)
    if method == "CG-C":
        return V42Engine(inst, cg_pol, cfg, cross=False, look=None)
    if method == "GP-C":
        return V42Engine(inst, gp_pol, cfg, cross=False, look=None)
    if method == "CG-X":
        return V42Engine(inst, cg_pol, cfg, cross=True, look=None)
    if method == "GP-C-X":
        return V42Engine(inst, gp_pol, cfg, cross=True, look=None)
    if method in ("CG-L1", "GP-C-L1"):
        pol = cg_pol if method.startswith("CG") else gp_pol
        return V42Engine(inst, pol, cfg, cross=False, look="L1")
    if method in ("CG-L2", "GP-C-L2"):
        pol = cg_pol if method.startswith("CG") else gp_pol
        return V42Engine(inst, pol, cfg, cross=False, look="L2")
    if method == "CG-XL1":
        return V42Engine(inst, cg_pol, cfg, cross=True, look="L1")
    if method == "CG-XL2":
        return V42Engine(inst, cg_pol, cfg, cross=True, look="L2")
    if method == "GP-C-XL1":
        return V42Engine(inst, gp_pol, cfg, cross=True, look="L1")
    if method == "GP-C-XL2":
        return V42Engine(inst, gp_pol, cfg, cross=True, look="L2")
    raise ValueError(method)


def run_method(inst, method, solver_mode="certified", **cfgkw):
    eng = make_engine(inst, method, solver_mode=solver_mode, **cfgkw)
    res = eng.run()
    res["method"] = method
    return res
