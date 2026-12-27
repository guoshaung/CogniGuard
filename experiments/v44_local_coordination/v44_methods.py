"""V44 minimal local-coordination prototype built on the V41/V42 engine (no frozen files changed).

Methods implemented here:
  * LocalCellEngine(local=True): sender-role local-measurable disclosure.  LP variables are built
    directly per sender-local equivalence class (not per world + equality rows).  In the current
    V29/V32/V38 snapshots there is no authorized public broadcast channel beyond the receiver's
    view, so Sequential Local (public-history local) reduces to this same class; the math
    verification script separately confirms sequential public-history gains on the 4-state model.
  * CoordinatedCellEngine: additionally solves a restricted prescription-library LP (hidden shared
    seed, independent of y) over locally implementable deterministic policies; it is an explicitly
    labelled finite-library heuristic, not a full joint-plan enumeration.
  * Centralized GP-C / CG-C are the existing V41/V42 greedy IMMEDIATE methods (read-only).
"""
from __future__ import annotations

import time
from collections import defaultdict
from fractions import Fraction as F

from experiments.v41_core_engine.engine.engine import Policy, Config, XOUT, InvariantError
from experiments.v41_core_engine.engine.lp import LPProblem, solve_float, active_reconstruct, round_reconstruct, exact_lp_max
from experiments.v42_joint_enhancement.engine_v42 import (
    V42Engine, build_problem_allowed, ORDER_V42,
)


def role_key(inst, roles_units, u, y):
    role = roles_units["unit_to_role"][u]
    return tuple((uu, inst.values[uu][y], inst.classes[uu][y]) for uu in sorted(roles_units["roles"][role]))


class BaseLocalMenu(V42Engine):
    def __init__(self, inst, policy, cfg, roles_units, coordinated=False):
        super().__init__(inst, policy, cfg, cross=False, look=None)
        self.roles_units = roles_units
        self.coordinated = coordinated

    def _local_problem(self, G, ti, option_u, base, cons, groups, useP, useK, v2):
        """LP with one variable per (sender-local cell, allowed output); rows aggregated over cells."""
        inst = self.inst
        r, opts = inst.types[ti]
        xs = sorted(base.keys())
        cells = defaultdict(list)
        for y in xs:
            cells[role_key(inst, self.roles_units, option_u, y)].append(y)
        # deterministic cell ordering
        cell_list = sorted(cells.items(), key=lambda kv: repr(kv[0]))
        cell_worlds = [ys for _, ys in cell_list]
        cell_of_y = {y: ci for ci, ys in enumerate(cell_worlds) for y in ys}
        dD = self.cfg.eta is None or self.cfg.eta <= inst.beta
        def legal_outs(y):
            return [("R", option_u, inst.values[option_u][y])] + \
                   ([("D", option_u, inst.classes[option_u][y])] if dD else []) + [XOUT]
        # index variables
        col_of = {}       # (cell, o) -> col
        outs_by_cell = []
        for ci, ys in enumerate(cell_worlds):
            # all worlds in cell share option value/class because role key contains option u
            outs = legal_outs(ys[0])
            outs_by_cell.append(outs)
            for o in outs:
                col_of[(ci, o)] = len(col_of)
        n = len(col_of)
        z = sum(base.values(), F(0))
        c = [F(0)] * n
        for ci, ys in enumerate(cell_worlds):
            cw = sum((base[y] for y in ys), F(0))
            for o in outs_by_cell[ci]:
                c[col_of[(ci, o)]] = cw / z * self.U_eta(o)
        eq_rows = [{col_of[(ci, o)]: F(1) for o in outs_by_cell[ci]} for ci in range(len(cell_worlds))]
        ub_rows = []
        all_outs = sorted({o for outs in outs_by_cell for o in outs}, key=repr)

        # privacy rows: coefficients aggregated over worlds in each cell that belong to b
        if useP and cons is not None:
            seen = set()
            for _, b in cons:
                kb = tuple(sorted(b.items(), key=lambda kv: repr(kv[0])))
                if kb in seen:
                    continue
                seen.add(kb)
                thr = max(inst.tau, self.V1(b, inst.sec))
                for o in all_outs:
                    for s in inst.S:
                        row = {}
                        for ci, ys in enumerate(cell_worlds):
                            if o not in outs_by_cell[ci]:
                                continue
                            coef = F(0)
                            for y in ys:
                                if y in b:
                                    w = b[y]
                                    coef += w * ((1 if inst.sec[y] == s else 0) - thr)
                            if coef:
                                row[col_of[(ci, o)]] = coef
                        if row:
                            ub_rows.append(row)

        # KM-v2 kappa rows
        kappa = self.cfg.kappa
        kr = self.policy.possibilistic if self.policy.kappa_rows is None else self.policy.kappa_rows
        if useK and groups is not None and kr:
            comp = inst.compiled()
            rows_seen = set()
            for cview, ik, wy, pre, broken in groups:
                if broken:
                    self.st.invariant_breaks += 1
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
                            self.st.invariant_breaks += 1
                            raise InvariantError("compiled witness covers the support")
                        k_eff = max(kappa, sum((wy[y] for y in inter), F(0)) / zg)
                        for o in all_outs:
                            row = {}
                            for ci, ys in enumerate(cell_worlds):
                                if o not in outs_by_cell[ci]:
                                    continue
                                coef = F(0)
                                for y in ys:
                                    if y in wy:
                                        coef += wy[y] * ((1 if y in YA else 0) - k_eff)
                                if coef:
                                    row[col_of[(ci, o)]] = coef
                            if not row:
                                continue
                            key = tuple(sorted(row.items()))
                            if key in rows_seen:
                                continue
                            rows_seen.add(key)
                            ub_rows.append(row)

        # CG asset-cap rows
        cap_cons = []
        if self.policy.caps and groups is not None:
            cap_cons = self.cap_constraints(groups)
            seen = set()
            for wy, Yv, cap in cap_cons:
                for o in all_outs:
                    row = {}
                    for ci, ys in enumerate(cell_worlds):
                        if o not in outs_by_cell[ci]:
                            continue
                        coef = F(0)
                        for y in ys:
                            if y in wy:
                                coef += wy[y] * ((1 if y in Yv else 0) - cap)
                        if coef:
                            row[col_of[(ci, o)]] = coef
                    if not row:
                        continue
                    key = tuple(sorted(row.items()))
                    if key in seen:
                        continue
                    seen.add(key)
                    ub_rows.append(row)

        self.st.lp_max_cols = max(self.st.lp_max_cols, n)
        self.st.lp_max_rows = max(self.st.lp_max_rows, len(ub_rows))
        world_cols = {y: [col_of[(cell_of_y[y], o)] for o in outs_by_cell[cell_of_y[y]]] for y in xs}
        problem = LPProblem(n, c, eq_rows, ub_rows, world_cols, 0)
        # alias idx (y,o)->cell column so V41's to_mech expands cell channel to world channel
        idx = {}
        allowed = {}
        for ci, ys in enumerate(cell_worlds):
            for y in ys:
                allowed[y] = list(outs_by_cell[ci])
                for o in outs_by_cell[ci]:
                    idx[(y, o)] = col_of[(ci, o)]
        return problem, idx, allowed, xs, cap_cons

    def _deterministic_and_X(self, G, ti, cons, groups, cap_all, useP, useK, v2):
        inst = self.inst
        r, opts = inst.types[ti]
        base = inst.agg(G)
        Xmech = {y: {XOUT: F(1)} for y in base}
        ok, why, ex, cert = self.certify(None, cons, groups, cap_all, Xmech, useP, useK, v2)
        if not ok:
            raise InvariantError(f"constant refusal failed certification: {why}")
        items = [("X", -1, None, self.value(base, cert, self.U_eta), cert, r, ex)]
        dD = self.cfg.eta is None or self.cfg.eta <= inst.beta
        for oi, u in enumerate(opts):
            for kind, mech in (("R", {y: {("R", u, inst.values[u][y]): F(1)} for y in base}),
                               ("D", {y: {("D", u, inst.classes[u][y]): F(1)} for y in base})):
                if kind == "D" and not dD:
                    continue
                ok, why, ex, cert = self.certify(None, cons, groups, cap_all, mech, useP, useK, v2)
                if ok:
                    items.append((kind, oi, u, self.value(base, cert, self.U_eta), cert, r, ex))
        return items

    def _menu_local(self, G, ti):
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
        cap_all = self.cap_constraints(groups) if (self.policy.caps and groups is not None) else []
        items = self._deterministic_and_X(G, ti, cons, groups, cap_all, useP, useK, v2)
        for oi, u in enumerate(opts):
            problem, idx, allowed, xs, cap_cons = self._local_problem(
                G, ti, u, base, cons, groups, useP, useK, v2)
            solved = self.solve_problem(problem, idx, allowed, xs, cons, groups, cap_cons,
                                        useP, useK, v2)
            if solved is None:
                continue
            mech, cert, certified, level = solved
            if cert is None:
                cert = mech
            items.append(("LP", oi, u, self.value(base, cert, self.U_eta), cert, r, mech))
        return items, cons, groups, cap_all, useP, useK, v2

    def menu(self, G, ti):
        items, cons, groups, cap_all, useP, useK, v2 = self._menu_local(G, ti)
        if not self.coordinated:
            return items
        c_item = self._coordinated_item(G, ti, cons, groups, cap_all, useP, useK, v2)
        if c_item is not None:
            items.append(c_item)
        return items

    # ---------------------------------------------------------------- finite prescription library coordination
    def _policy_library(self, ti, base):
        inst = self.inst
        r, opts = inst.types[ti]
        dD = self.cfg.eta is None or self.cfg.eta <= inst.beta
        policies = []
        X_result = {y: {XOUT: F(1)} for y in base}
        policies.append((None, -1, X_result))
        for oi, u in enumerate(opts):
            # option value/class cells; policies depending on them are sender-local implementable
            ocells = sorted({(inst.values[u][y], inst.classes[u][y]) for y in base}, key=repr)
            def mk(choice, c0=None):
                mech = {}
                for y in base:
                    v, c = inst.values[u][y], inst.classes[u][y]
                    if choice == "all_X":
                        action = "X"
                    elif choice == "all_R":
                        action = "R"
                    elif choice == "all_D":
                        action = "D"
                    elif choice == "R_one":
                        action = "R" if (v, c) == c0 else "X"
                    elif choice == "D_one":
                        action = "D" if (v, c) == c0 else "X"
                    elif choice == "R_except":
                        action = "X" if (v, c) == c0 else "R"
                    else:
                        action = "X" if (v, c) == c0 else "D"
                    if action == "R":
                        mech[y] = {("R", u, inst.values[u][y]): F(1)}
                    elif action == "D" and dD:
                        mech[y] = {("D", u, inst.classes[u][y]): F(1)}
                    else:
                        mech[y] = {XOUT: F(1)}
                return mech
            specs = [("all_X", None), ("all_R", None)] + ([("all_D", None)] if dD else [])
            for c0 in ocells:
                specs.extend([("R_one", c0), ("D_one", c0), ("R_except", c0), ("D_except", c0)])
            for choice, c0 in specs:
                policies.append((oi, u, mk(choice, c0)))
        # Deduplicate identical executed channels (e.g. empty-cell / duplicate-class policies).
        seen = set()
        uniq = []
        for oi, u, mech in policies:
            sig = tuple(sorted((y, tuple(sorted(((repr(o), str(p)) for o, p in d.items() if p))))
                               for y, d in mech.items() if d))
            if sig in seen:
                continue
            seen.add(sig)
            uniq.append((oi, u, mech))
        return uniq

    def _solve_mixture(self, cols, cvec, ub_rows):
        k = len(cols)
        mixprob = LPProblem(k, cvec, [{i: F(1) for i in range(k)}], ub_rows,
                            {0: list(range(k))}, 0)
        self.st.n_lp += 1
        self.st.lp_max_cols = max(self.st.lp_max_cols, k)
        self.st.lp_max_rows = max(self.st.lp_max_rows, len(ub_rows))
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
        return x

    def _coordinated_item(self, G, ti, cons, groups, cap_all, useP, useK, v2):
        inst = self.inst
        r, opts = inst.types[ti]
        base = inst.agg(G)
        policies = self._policy_library(ti, base)
        if len(policies) <= 1:
            return None
        # union alphabet across all library policies
        outs_y = {y: set() for y in base}
        for _, _, mech in policies:
            for y, d in mech.items():
                outs_y[y] |= {o for o, p in d.items() if p}
        allowed = {y: sorted(outs_y[y], key=repr) for y in base}
        if any(not allowed[y] for y in base):
            return None
        problem, idx, allowed, xs, cap_cons = build_problem_allowed(
            self, ti, allowed, base, cons, groups, useP=useP, useK=useK, v2=v2)
        cols = []
        for _, _, mech in policies:
            vec = [F(0)] * problem.n
            for (y, o), j in idx.items():
                p = mech.get(y, {}).get(o, F(0))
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
        x = self._solve_mixture(cols, cvec, ub)
        if x is None:
            return None
        mech = defaultdict(lambda: defaultdict(F))
        for i, (_, _, pm) in enumerate(policies):
            if x[i]:
                for y, d in pm.items():
                    for o, p in d.items():
                        if p:
                            mech[y][o] += x[i] * p
        mech = {y: {o: p for o, p in d.items() if p} for y, d in mech.items()}
        ok, why, ex, cert = self.certify(None, cons, groups, cap_all, mech, useP, useK, v2)
        if not ok:
            self.st.n_cert_fail[why] += 1
            return None
        if cert is None:
            cert = mech
        return ("COORD", -2, None, self.value(base, cert, self.U_eta), cert, r, ex)


def make_local_engine(inst, policy, cfg, roles_units, coordinated=False):
    return BaseLocalMenu(inst, policy, cfg, roles_units, coordinated=coordinated)
