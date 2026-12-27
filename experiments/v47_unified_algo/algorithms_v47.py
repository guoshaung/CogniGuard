"""V47 unified algorithm prototype on V41/V42/V44 primitives.

Documented compatibility in this module:
  * V41 exact certification + V43 finite multi-prior: composable by appending rows and re-certifying
    each candidate prior under its own tree weights (shared policy/tree).
  * V44 role-local cell variables + V43 robust: composable; column layout depends on role units only.
  * V42 cross-option union LP + V44 role-local: composable ONLY when all options of the request belong
    to the same sender role (single answer protocol).  In V29/V32/V38 every multi-option request mixes
    roles, so Unified local methods do not activate world-level cross-option union; centralized V42
    cross-option gains are kept as a separate contribution (not added to local/public-history numbers).
  * V45 authorized history sequential coordination: requires a protocol-declared public handoff history;
    original snapshots have none, so Sequential Local Greedy equals Independent Local on them.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from fractions import Fraction as F

from experiments.v41_core_engine.engine.engine import Policy, Config, XOUT, InvariantError
from experiments.v44_local_coordination.v44_methods import BaseLocalMenu, role_key
from experiments.v42_joint_enhancement.engine_v42 import ORDER_V42


class LocalPlanningEngine(BaseLocalMenu):
    """Local-cell menu with optional H=2 receding-horizon planning (Sequential Joint Planning)."""

    def __init__(self, inst, policy, cfg, roles_units, lookahead=False):
        super().__init__(inst, policy, cfg, roles_units, coordinated=False)
        self.lookahead = lookahead
        self._roll_eng = None
        self._lp_cache = {}
        self.planner_evals = 0

    def _rollout(self):
        if self._roll_eng is None:
            self._roll_eng = LocalPlanningEngine(self.inst, self.policy, self.cfg,
                                                 self.roles_units, lookahead=False)
            self._roll_eng._lp_cache = self._lp_cache
            self._roll_eng.st = self.st
        return self._roll_eng

    def _group_tree(self, tree, t):
        inst = self.inst
        r = inst.types[t][0]
        g = defaultdict(dict)
        for (y, hist), w in tree.items():
            if w:
                g[inst.view_key((r,), y, hist)][(y, hist)] = w
        return g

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

    def _next_value(self, tree, t_next):
        inst = self.inst
        H = len(inst.types)
        z = sum(tree.values(), F(0))
        if z == 0 or t_next >= H:
            return F(0)
        self.planner_evals += 1
        eng = self._rollout()
        total = F(0)
        groups = self._group_tree(tree, t_next)
        for key in sorted(groups, key=repr):
            Gn = groups[key]
            items = eng.menu(Gn, t_next)
            top = max(it[3] for it in items)
            total += sum(Gn.values(), F(0)) * top
        return total / z

    def choose(self, G, ti):
        items = self.menu(G, ti)
        if not items:
            raise InvariantError("empty menu")
        top = max(it[3] for it in items)
        if top == 0 and all(it[0] == "X" or it[3] == 0 for it in items):
            self.st.n_infosets_x_only += 1
        ordered = sorted(items, key=lambda it: (-it[3], ORDER_V42.get(it[0], 99), it[1]))
        if not self.lookahead or ti >= len(self.inst.types) - 1:
            return ordered[0]
        best = None
        seen = set()
        for it in ordered:
            mech = it[4]
            sig = tuple(sorted((y, tuple(sorted(((repr(o), str(p)) for o, p in d.items() if p))))
                               for y, d in mech.items() if d))
            if sig in seen:
                continue
            seen.add(sig)
            new = self._transition(G, ti, it[4])
            fut = self._next_value(new, ti + 1)
            score = it[3] + fut
            key = (-score, ORDER_V42.get(it[0], 99), it[1])
            if best is None or key < best[0]:
                best = (key, it)
        return best[1]


def perturb_priors(prior, eps=F(1, 20)):
    """Deterministic finite candidate priors near the nominal prior (same support)."""
    W = len(prior)
    def norm(vals):
        z = sum(vals, F(0))
        return tuple(v / z for v in vals)
    plus = norm([prior[y] * (1 + eps if y % 2 == 0 else 1 - eps) for y in range(W)])
    minus = norm([prior[y] * (1 - eps if y % 2 == 0 else 1 + eps) for y in range(W)])
    # out-of-set prior for audit only (not used in constraints)
    outer = norm([prior[y] * (1 + 2 * eps if y % 3 == 0 else 1 - eps) for y in range(W)])
    return [tuple(prior), plus, minus], outer


class RobustLocalEngine(LocalPlanningEngine):
    """Finite multi-prior robust version over the same local-cell menu (shared tree/policy)."""

    def __init__(self, inst, policy, cfg, roles_units, cand_priors, lookahead=False):
        super().__init__(inst, policy, cfg, roles_units, lookahead=lookahead)
        self.cand_priors = [tuple(F(x) for x in p) for p in cand_priors]
        self._ctx = []
        self._prior_engines = []
        for p in self.cand_priors:
            ip = replace(inst, prior=p)
            e = LocalPlanningEngine(ip, policy, cfg, roles_units, lookahead=False)
            e._lp_cache = self._lp_cache
            self._prior_engines.append(e)

    def menu(self, G, ti):
        inst = self.inst
        r = inst.types[ti][0]
        ref = inst.prior
        ctx = []
        for e, p in zip(self._prior_engines, self.cand_priors):
            Gk = {nd: w * p[nd[0]] / ref[nd[0]] for nd, w in G.items() if w and ref[nd[0]]}
            useP = self.cfg.mode in ("joint", "prob")
            useK = self.cfg.mode in ("joint", "comb")
            v2 = useK and self.cfg.km == "v2"
            consk = e.inst.priv_constraints(Gk, r) if useP else []
            groupsk = e.inst.km2_groups(Gk, r, self.st) if v2 else None
            if groupsk is not None and any(g[4] for g in groupsk):
                raise InvariantError("candidate prior: information set already carries a new reconstruction")
            capk = e.cap_constraints(groupsk) if (self.policy.caps and e.policy.caps and groupsk is not None) else []
            ctx.append((e, Gk, consk, groupsk, capk))
        self._ctx = ctx
        try:
            return super().menu(G, ti)
        finally:
            self._ctx = []

    def certify(self, inst_G, cons, groups, cap_cons, mech, useP, useK, v2):
        ok, why, ex, cert = super().certify(inst_G, cons, groups, cap_cons, mech, useP, useK, v2)
        if not ok:
            return ok, why, ex, cert
        for e, Gk, consk, groupsk, capk in self._ctx:
            ok2, why2, _, _ = e.certify(None, consk, groupsk, capk, mech, useP, useK, v2)
            if not ok2:
                self.st.n_cert_fail["ROB_" + str(why2)] += 1
                return False, "ROB_" + str(why2), None, None
        return True, None, ex, cert

    def _local_problem(self, G, ti, option_u, base, cons, groups, useP, useK, v2):
        problem, idx, allowed, xs, cap_cons = super()._local_problem(
            G, ti, option_u, base, cons, groups, useP, useK, v2)
        if self._ctx:
            seen = {tuple(sorted(r.items())) for r in problem.ub_rows}
            for e, Gk, consk, groupsk, capk, in [(c[0], c[1], c[2], c[3], c[4]) for c in self._ctx]:
                # each prior engine builds the same local-cell column layout; collect its rows
                pk, idxk, allowedk, xsk, capk2 = e._local_problem(
                    Gk, ti, option_u, e.inst.agg(Gk), consk, groupsk, useP, useK, v2)
                if idxk != idx or pk.n != problem.n:
                    raise InvariantError("robust prior local column layout differs")
                for row in pk.ub_rows:
                    key = tuple(sorted(row.items()))
                    if key not in seen:
                        seen.add(key)
                        problem.ub_rows.append(row)
            self.st.lp_max_rows = max(self.st.lp_max_rows, len(problem.ub_rows))
        return problem, idx, allowed, xs, cap_cons


def make_v47_engine(inst, policy, cfg, roles_units, kind):
    """kind in: independent_local, sequential_greedy, sequential_joint, cg_unified, cg_unified_robust, gp_full."""
    if kind in ("independent_local", "sequential_greedy"):
        return LocalPlanningEngine(inst, policy, cfg, roles_units, lookahead=False)
    if kind in ("sequential_joint", "cg_unified"):
        return LocalPlanningEngine(inst, policy, cfg, roles_units, lookahead=True)
    if kind in ("cg_unified_robust", "gp_full"):
        priors, _ = perturb_priors(inst.prior)
        return RobustLocalEngine(inst, policy, cfg, roles_units, priors, lookahead=True)
    raise ValueError(kind)
