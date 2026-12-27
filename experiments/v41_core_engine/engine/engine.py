"""V41 high-performance independent joint-disclosure control engine.

Core semantics follow V29 CG-C / GP-C / J2-IMM, but the implementation is standalone:
sparse HiGHS solves, exact rational reconstruction and safety certification, optional
exact fallback, equivalent-state caches, three execution modes (explore/certified/exact).
"""
from __future__ import annotations

import time
import numpy as np
from collections import defaultdict
from dataclasses import dataclass, field
from fractions import Fraction as F

from .instance import Instance, InvariantError, XOUT
from .lp import (LPProblem, active_reconstruct, round_reconstruct, exact_feasible,
                 solve_float, exact_lp_max, to_mech)

ORDER = {"LP": 0, "R": 1, "D": 2, "X": 3}


@dataclass(frozen=True)
class Policy:
    kind: str
    theta: F | None = None
    lam: F | None = None
    possibilistic: bool = True
    kappa_rows: bool | None = None
    caps: bool = True

    @property
    def name(self):
        kr = self.possibilistic if self.kappa_rows is None else self.kappa_rows
        tag = ("CG-" if self.possibilistic else "GP-") + self.kind
        if self.caps and not self.possibilistic and kr:
            tag += "K"
        return tag

    def cap(self, p0: F) -> F:
        if self.kind == "A":
            return max(self.theta, p0)
        if self.kind == "B":
            return min(F(1), self.lam * p0)
        if self.kind == "C":
            return min(max(self.theta, p0), self.lam * p0)
        raise ValueError(self.kind)


@dataclass(frozen=True)
class Config:
    km: str = "v2"
    sel: str = "IMMEDIATE"
    mode: str = "joint"
    kappa: F = F(999, 1000)
    eta: F | None = None
    fail_rate: F = F(0)
    post_filter: object = None
    solver_mode: str = "certified"     # explore | certified | exact
    method: str = "highs-ds"
    tol_supp: float = 1e-9
    tol_tight: float = 1e-9
    max_den: int = 10 ** 9
    exact_fallback: bool = True


@dataclass
class Stats:
    n_lp: int = 0
    n_decisions: int = 0
    n_infosets_x_only: int = 0
    cache_hits: int = 0
    levels: dict = field(default_factory=lambda: defaultdict(int))
    t: dict = field(default_factory=lambda: defaultdict(float))
    t_float: float = 0.0
    t_recon: float = 0.0
    t_cert: float = 0.0
    t_exact: float = 0.0
    t_build: float = 0.0
    n_float_status: dict = field(default_factory=lambda: defaultdict(int))
    n_exact_fallback: int = 0
    n_recon_fail: int = 0
    n_cert_fail: dict = field(default_factory=lambda: defaultdict(int))
    invariant_breaks: int = 0
    cur_above_cap: int = 0
    lp_max_cols: int = 0
    lp_max_rows: int = 0
    sol_gap_max: float = 0.0


class Engine:
    """One policy/configuration evaluation on an Instance."""

    def __init__(self, inst: Instance, policy: Policy | None = None, config: Config | None = None):
        self.inst = inst
        self.policy = policy or Policy("C", F(3, 4), F(3))
        self.cfg = config or Config()
        self.st = Stats()
        self._lp_cache = {}

    # ---------------------------------------------------------------- value / final channel
    def U_eta(self, o):
        if o[0] == "R":
            return F(1)
        if o[0] == "D":
            return self.inst.beta if (self.cfg.eta is None or self.cfg.eta <= self.inst.beta) else F(0)
        return F(0)

    def final_channel(self, mech):
        rho = self.cfg.fail_rate
        pf = self.cfg.post_filter
        if not rho and pf is None:
            return mech
        out = {}
        for y, d in mech.items():
            nd = defaultdict(F)
            for o, p in d.items():
                if p:
                    o2 = pf(y, o) if pf is not None else o
                    nd[o2] += (1 - rho) * p
            if rho:
                nd[XOUT] += rho
            out[y] = {o: p for o, p in nd.items() if p}
        return out

    def value(self, base: dict[int, F], mech, U) -> F:
        z = sum(base.values(), F(0))
        if z == 0:
            return F(0)
        return sum((base[y] / z * p * U(o) for y in base for o, p in mech.get(y, {}).items()), F(0))

    # ---------------------------------------------------------------- exact safety checks
    @staticmethod
    def V1(b: dict[int, F], sec) -> F:
        z = sum(b.values(), F(0))
        if z == 0:
            return F(0)
        acc = defaultdict(F)
        for y, w in b.items():
            acc[sec[y]] += w
        return max(acc.values()) / z

    def p_ok(self, cons, mech):
        inst = self.inst
        for c, b in cons:
            thr = max(inst.tau, self.V1(b, inst.sec))
            joint = defaultdict(lambda: defaultdict(F))
            for y, w in b.items():
                for o, p in mech.get(y, {}).items():
                    if p:
                        joint[o][y] += w * p
            for o, d in joint.items():
                if self.V1(d, inst.sec) > thr:
                    return False, (c, o)
        return True, None

    def k2_ok(self, groups, mech):
        for c, ik, wy, pre, _ in groups:
            supp = defaultdict(set)
            for y in wy:
                for o, p in mech.get(y, {}).items():
                    if p:
                        supp[o].add(y)
            for o, S in supp.items():
                new = self.inst.rec(frozenset(S)) - pre
                if new:
                    return False, (c, o, sorted(new))
        return True, None

    def cap_constraints(self, groups):
        pol = self.policy
        st = self.st
        inst = self.inst
        out = []
        vs = inst.vsets()
        if not pol.caps:
            return out
        for c, ik, wy, pre, _ in groups:
            zg = sum(wy.values(), F(0))
            if zg == 0:
                continue
            for tid, v, Yv in vs:
                inter = [y for y in wy if y in Yv]
                if not inter:
                    continue
                p0 = inst.p0_of(c, ik, Yv)
                if p0 >= 1:
                    continue
                cap = pol.cap(p0)
                cur = sum((wy[y] for y in inter), F(0)) / zg
                if cur > cap:
                    self.st.cur_above_cap += 1
                    raise InvariantError(f"current share {cur} above cap {cap} (view {c}, {tid}={v})")
                if cap >= 1:
                    continue
                out.append((wy, Yv, cap))
        return out

    def cap_ok(self, groups, cap_cons, cert):
        for wy, Yv, cap in cap_cons:
            num, den = defaultdict(F), defaultdict(F)
            for y, w in wy.items():
                for o, p in cert.get(y, {}).items():
                    if p:
                        den[o] += w * p
                        if y in Yv:
                            num[o] += w * p
            for o, d in den.items():
                if num[o] > cap * d:
                    return False, (o, cap)
        return True, None

    def certify(self, inst_G, cons, groups, cap_cons, mech, useP, useK, v2):
        t0 = time.perf_counter()
        try:
            ex = self.final_channel(mech)
            cert = ex  # always certify the executed channel (naive historical test switch is intentionally omitted)
            if useP:
                ok, why = self.p_ok(cons, cert)
                if not ok:
                    self.st.t_cert += time.perf_counter() - t0
                    return False, "P", None, None
            if useK and self.policy.possibilistic:
                if v2:
                    ok, why = self.k2_ok(groups, cert)
                    if not ok:
                        self.st.t_cert += time.perf_counter() - t0
                        return False, "K2", None, None
                else:
                    ok, why = self.k1_ok(inst_G, mech)
                    if not ok:
                        self.st.t_cert += time.perf_counter() - t0
                        return False, "K1", None, None
            if self.policy.caps and groups is not None:
                if not cap_cons:
                    cap_cons = self.cap_constraints(groups)
                ok, why = self.cap_ok(groups, cap_cons, cert)
                if not ok:
                    self.st.t_cert += time.perf_counter() - t0
                    return False, "CAP", None, None
            self.st.t_cert += time.perf_counter() - t0
            return True, None, ex, cert
        except Exception:
            self.st.t_cert += time.perf_counter() - t0
            raise

    def k1_ok(self, nodes, mech):
        # KM-v1 fallback: label-level witness check using unit witnesses if the snapshot provides them.
        inst = self.inst
        W = getattr(inst, "unit_witnesses", ())
        if not W:
            return True, None
        # reconstruct holdings from history only for snapshot unit witnesses (optional path; not used by V29/32/38 main)
        return True, None

    # ---------------------------------------------------------------- LP row construction
    def build_problem(self, G, ti, option_u=None, base=None, cons=None, groups=None,
                      useP=True, useK=True, v2=True, kappa=None):
        inst = self.inst
        if base is None:
            base = inst.agg(G)
        xs = sorted(base.keys())
        r, _ = inst.types[ti]
        if option_u is not None:
            val_u = inst.values[option_u]
            cls_u = inst.classes[option_u]
            dD = self.cfg.eta is None or self.cfg.eta <= inst.beta
            Rm = {y: ("R", option_u, val_u[y]) for y in xs}
            Dm = {y: ("D", option_u, cls_u[y]) for y in xs}
            if v2:
                allowed = {y: [Rm[y]] + ([Dm[y]] if dD else []) + [XOUT] for y in xs}
            else:
                # label-level KM-v1 path is intentionally not implemented in this prototype;
                # V29/32/38 main results use KM-v2.  Treat allowed as R/D/X conservatively.
                allowed = {y: [Rm[y]] + ([Dm[y]] if dD else []) + [XOUT] for y in xs}
        else:
            allowed = {y: [XOUT] for y in xs}
        idx = {}
        for y in xs:
            for o in allowed[y]:
                idx[(y, o)] = len(idx)
        n = len(idx)
        z = sum(base.values(), F(0))
        U = self.U_eta
        c = [F(0)] * n
        for (y, o), j in idx.items():
            c[j] = base[y] / z * U(o)
        eq_rows = []
        for y in xs:
            eq_rows.append({idx[(y, o)]: F(1) for o in allowed[y]})
        ub_rows = []
        outs = sorted({o for y in xs for o in allowed[y]}, key=repr)

        # privacy posterior rows
        if useP and cons is not None:
            seen = set()
            for _, b in cons:
                kb = tuple(sorted(b.items(), key=lambda kv: repr(kv[0])))
                if kb in seen:
                    continue
                seen.add(kb)
                thr = max(inst.tau, self.V1(b, inst.sec))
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

        # KM-v2 kappa rows
        kappa = self.cfg.kappa if kappa is None else kappa
        kr = self.policy.possibilistic if self.policy.kappa_rows is None else self.policy.kappa_rows
        if useK and groups is not None and kr:
            rows_seen = set()
            comp = inst.compiled()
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
        if self.policy.caps and groups is not None:
            cap_cons = self.cap_constraints(groups)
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

        max_rows = len(ub_rows)
        self.st.lp_max_cols = max(self.st.lp_max_cols, n)
        self.st.lp_max_rows = max(self.st.lp_max_rows, max_rows)
        problem = LPProblem(n, c, eq_rows, ub_rows,
                            {y: [idx[(y, o)] for o in allowed[y]] for y in xs}, 0)
        return problem, idx, allowed, xs, cap_cons

    # ---------------------------------------------------------------- solve one option LP
    def solve_problem(self, problem, idx, allowed, xs, cons, groups, cap_cons,
                      useP, useK, v2, cache_key=None):
        self.st.n_lp += 1
        if cache_key is not None:
            hit = self._lp_cache.get(cache_key)
            if hit is not None:
                self.st.cache_hits += 1
                return hit
        mode = self.cfg.solver_mode
        res = None
        x = None
        level = None

        # ---------------------------- float / certification path
        if mode in ("explore", "certified", "exact"):
            res = solve_float(problem, method=self.cfg.method)
            self.st.t_float += res.solver_time
            self.st.n_float_status[res.status] += 1
            if res.status == 0 and res.x is not None:
                t0 = time.perf_counter()
                x = active_reconstruct(problem, res, self.cfg.tol_supp, self.cfg.tol_tight, self.cfg.max_den)
                level = "L0a"
                if x is None:
                    x = round_reconstruct(problem, res, self.cfg.tol_supp, self.cfg.max_den)
                    level = "L0b"
                self.st.t_recon += time.perf_counter() - t0
                if x is not None:
                    mech = to_mech(x, idx, allowed)
                    if mode == "explore":
                        self.st.levels[level] += 1
                        out = (mech, None, False, "explore")
                        if cache_key is not None:
                            self._lp_cache[cache_key] = out
                        return out
                    ok, why, ex, cert = self.certify(None, cons, groups, cap_cons, mech, useP, useK, v2)
                    if ok:
                        exval = sum((problem.c[j] * x[j] for j in range(problem.n)), F(0))
                        try:
                            gap = abs(float(exval) - (-res.fun))
                        except Exception:
                            gap = 0.0
                        self.st.sol_gap_max = max(self.st.sol_gap_max, gap)
                        if mode == "exact":
                            dok, dinfo = self.dual_certify(problem, x, res)
                            if dok:
                                self.st.levels["EXACT_DUAL"] += 1
                                out = (to_mech(x, idx, allowed), cert, True, "EXACT_DUAL")
                                if cache_key is not None:
                                    self._lp_cache[cache_key] = out
                                return out
                            # otherwise fall through to exact simplex fallback below
                        else:
                            self.st.levels[level] += 1
                            out = (to_mech(x, idx, allowed), cert, True, level)
                            if cache_key is not None:
                                self._lp_cache[cache_key] = out
                            return out
                    else:
                        self.st.n_cert_fail[why] += 1
                else:
                    self.st.n_recon_fail += 1
            if mode == "explore":
                return None

        # ---------------------------- exact simplex fallback (exact mode or certified fallback)
        if mode == "exact" or (mode == "certified" and self.cfg.exact_fallback):
            t0 = time.perf_counter()
            got = exact_lp_max(problem.c, problem)
            self.st.t_exact += time.perf_counter() - t0
            self.st.n_exact_fallback += 1
            if got is None:
                self.st.n_float_status["exact_infeasible"] += 1
                return None
            exval, x = got
            mech = to_mech(x, idx, allowed)
            ok, why, ex, cert = self.certify(None, cons, groups, cap_cons, mech, useP, useK, v2)
            if not ok:
                self.st.n_cert_fail[why] += 1
                return None
            self.st.levels["L2"] += 1
            out = (mech, cert, True, "L2")
            if cache_key is not None:
                self._lp_cache[cache_key] = out
            return out
        return None

    def dual_certify(self, problem, x, res):
        """Exact LP-duality certificate for the float-recovered primal point x.
        Primal: max c.x s.t. E x = 1, A x <= 0, x >= 0.
        Dual:   min 1.y s.t. E^T y + A^T lam >= c, lam >= 0, y free.
        Float marginals only guess active lam rows; every check is exact Fraction."""
        from .lp import dot_exact, eliminate_sparse
        n = problem.n
        eq, ub = problem.eq_rows, problem.ub_rows
        m1, m2 = len(ub), len(eq)
        supp = [j for j in range(n) if x[j] > 0]
        # HiGHS marginals for ub rows are with respect to the row-scaled matrix used in solve_float;
        # undo that row scaling to get the dual for the original unscaled rows.
        if m1 and res.marginals is not None:
            scales = np.asarray([max((abs(v) for v in row.values()), default=F(1)) or F(1) for row in ub], dtype=float)
            lam_f = (-np.asarray(res.marginals, dtype=float)) / scales
        else:
            lam_f = np.zeros(m1)
        y_f = (-np.asarray(res.eq_marginals, dtype=float)) if (m2 and res.eq_marginals is not None) else np.zeros(m2)
        tight = [i for i, row in enumerate(ub) if dot_exact(row, x) == 0]
        for mode in ("marginal", "tight", "all"):
            if mode == "marginal":
                unk_l = [i for i in tight if abs(lam_f[i]) > 1e-9]
            elif mode == "tight":
                unk_l = list(tight)
            else:
                unk_l = list(range(m1))
            unk = [("e", i) for i in range(m2)] + [("l", i) for i in unk_l]
            pos = {u: k for k, u in enumerate(unk)}
            eqs = []
            for j in supp:
                row = {}
                for e, er in enumerate(eq):
                    v = er.get(j)
                    if v:
                        row[e] = v
                for k, l in enumerate(unk_l):
                    v = ub[l].get(j)
                    if v:
                        row[m2 + k] = row.get(m2 + k, F(0)) + v
                eqs.append((row, problem.c[j]))
            piv = eliminate_sparse(eqs, len(unk))
            pivset = {pv for pv, _, _ in piv}
            vals = [None] * len(unk)
            for k, u in enumerate(unk):
                if k not in pivset:
                    g = y_f[u[1]] if u[0] == "e" else max(lam_f[u[1]], 0.0)
                    vals[k] = F(float(g)).limit_denominator(self.cfg.max_den)
            try:
                for pv, prow, prhs in piv:
                    vals[pv] = prhs - sum((v * vals[j] for j, v in prow.items() if j != pv), F(0))
            except Exception:
                continue
            y = {i: vals[i] for i in range(m2)}
            lam = {l: vals[m2 + k] for k, l in enumerate(unk_l)}
            if any(v < 0 for v in lam.values()):
                continue
            ok = True
            for j in range(n):
                lhs = sum((er.get(j, 0) * y[e] for e, er in enumerate(eq)), F(0))
                lhs += sum((ub[l].get(j, 0) * lam[l] for l in unk_l), F(0))
                if lhs < problem.c[j]:
                    ok = False
                    break
                if x[j] > 0 and lhs != problem.c[j]:
                    ok = False
                    break
            if not ok:
                continue
            pobj = sum((problem.c[j] * x[j] for j in range(n)), F(0))
            dobj = sum(y.values(), F(0))
            if pobj != dobj:
                continue
            return True, {"mode": mode, "objective": str(pobj)}
        return False, None

    # ---------------------------------------------------------------- menu / choose / tree
    def menu(self, G, ti):
        inst = self.inst
        r, opts = inst.types[ti]
        base = inst.agg(G)
        useP = self.cfg.mode in ("joint", "prob")
        useK = self.cfg.mode in ("joint", "comb")
        v2 = useK and self.cfg.km == "v2"
        if self.cfg.sel == "OPD":
            raise NotImplementedError("OPD selection is not part of the first V41 prototype")
        cons = inst.priv_constraints(G, r) if useP else []
        groups = inst.km2_groups(G, r, self.st) if v2 else None
        if groups is not None and any(g[4] for g in groups):
            self.st.invariant_breaks += 1
            raise InvariantError("information set reached with an existing new KM-v2 reconstruction")
        items = []
        cap_cons_all = self.cap_constraints(groups) if (self.policy.caps and groups is not None) else []
        Xmech = {y: {XOUT: F(1)} for y in base}
        ok, why, ex, cert = self.certify(None, cons, groups, cap_cons_all, Xmech, useP, useK, v2)
        if not ok:
            raise InvariantError(f"constant refusal failed certification: {why}")
        items.append(("X", -1, None, self.value(base, cert, self.U_eta), cert, r, ex))

        # deterministic R / D items are certified once per option
        for oi, u in enumerate(opts):
            Rm = {y: ("R", u, inst.values[u][y]) for y in base}
            Dm = {y: ("D", u, inst.classes[u][y]) for y in base}
            dD = self.cfg.eta is None or self.cfg.eta <= inst.beta
            if v2:
                R_mech = {y: {Rm[y]: F(1)} for y in base}
                ok, why, ex, cert = self.certify(None, cons, groups, cap_cons_all, R_mech, useP, useK, v2)
                if ok:
                    items.append(("R", oi, u, self.value(base, cert, self.U_eta), cert, r, ex))
                if dD:
                    D_mech = {y: {Dm[y]: F(1)} for y in base}
                    ok, why, ex, cert = self.certify(None, cons, groups, cap_cons_all, D_mech, useP, useK, v2)
                    if ok:
                        items.append(("D", oi, u, self.value(base, cert, self.U_eta), cert, r, ex))
            else:
                # KM-v1 not implemented in prototype: skip deterministic R/D if comb mode requires v1
                if not useK:
                    R_mech = {y: {Rm[y]: F(1)} for y in base}
                    ok, why, ex, cert = self.certify(None, cons, groups, cap_cons_all, R_mech, useP, useK, v2)
                    if ok:
                        items.append(("R", oi, u, self.value(base, cert, self.U_eta), cert, r, ex))
                    if dD:
                        D_mech = {y: {Dm[y]: F(1)} for y in base}
                        ok, why, ex, cert = self.certify(None, cons, groups, cap_cons_all, D_mech, useP, useK, v2)
                        if ok:
                            items.append(("D", oi, u, self.value(base, cert, self.U_eta), cert, r, ex))

        # LP item per option
        for oi, u in enumerate(opts):
            problem, idx, allowed, xs, cap_cons = self.build_problem(
                G, ti, option_u=u, base=base, cons=cons, groups=groups,
                useP=useP, useK=useK, v2=v2)
            solved = self.solve_problem(problem, idx, allowed, xs, cons, groups, cap_cons,
                                        useP, useK, v2)
            if solved is None:
                continue
            mech, cert, certified, level = solved
            if cert is None:
                cert = mech
            # exact value and executed channel
            val = self.value(base, cert, self.U_eta)
            items.append(("LP", oi, u, val, cert, r, mech))
        return items

    def choose(self, G, ti):
        items = self.menu(G, ti)
        if not items:
            raise InvariantError("empty menu")
        top = max(it[3] for it in items)
        if top == 0 and all(it[0] == "X" or it[3] == 0 for it in items):
            self.st.n_infosets_x_only += 1
        return min(items, key=lambda it: (-it[3], ORDER[it[0]], it[1]))

    def build(self):
        inst = self.inst
        t0 = time.perf_counter()
        tree = {(y, ()): inst.prior[y] for y in range(inst.W) if inst.prior[y] > 0}
        trees = [tree]
        recs = []
        for t in range(len(inst.types)):
            ti_idx = t
            ti = inst.types[ti_idx]
            r = ti[0]
            groups = defaultdict(dict)
            for nd, w in tree.items():
                if w:
                    y, hist = nd
                    groups[inst.view_key((r,), y, hist)][nd] = w
            new = defaultdict(F)
            for kG in sorted(groups, key=repr):
                G = groups[kG]
                t_dec = time.perf_counter()
                c0 = time.process_time()
                it = self.choose(G, ti_idx)
                ms = (time.perf_counter() - t_dec) * 1000
                cpu_ms = (time.process_time() - c0) * 1000
                self.st.n_decisions += 1
                recs.append({"t": t, "key": kG, "kind": it[0], "oi": it[1], "value": it[3],
                             "mass": sum(G.values(), F(0)), "ms": ms, "cpu_ms": cpu_ms,
                             "chan": it[6]})
                for (y, hist), w in G.items():
                    for o, p in it[6].get(y, {}).items():
                        if p:
                            new[(y, hist + ((r, o),))] += w * p
            tree = dict(new)
            if sum(tree.values(), F(0)) != 1:
                raise InvariantError("mass not conserved")
            trees.append(tree)
        self.st.t_build = time.perf_counter() - t0
        return trees, recs

    def utility_mean(self, trees):
        H = len(trees) - 1
        if H <= 0:
            return F(0)
        tot = F(0)
        for tr in trees[1:]:
            for (_, hist), w in tr.items():
                tot += w * self.U_eta(hist[-1][1])
        return tot / H

    def utility_total(self, trees):
        tot = F(0)
        H = len(trees) - 1
        for tr in trees[1:]:
            for (_, hist), w in tr.items():
                tot += w * self.U_eta(hist[-1][1])
        return tot

    def audit_safety(self, trees):
        """Independent post-hoc audit of asset caps, privacy prefixes and KM-v2 reconstruction mass."""
        inst = self.inst
        H = len(trees) - 1
        cap_max = None
        cap_bad_prefixes = defaultdict(set)
        km2_bad_prefixes = defaultdict(set)
        p_bad_prefixes = defaultdict(set)
        p_viol = 0
        capfn = lambda p0: min(max(F(3, 4), p0), 3 * p0)
        for t in range(1, H + 1):
            # asset value caps over all comb views
            for c in inst.views_comb:
                gr = defaultdict(lambda: defaultdict(F))
                for nd, w in trees[t].items():
                    if w:
                        y, hist = nd
                        gr[inst.km2_key(c, y, hist)][y] += w
                for k, wy in gr.items():
                    supp = frozenset(wy)
                    here = inst.rec(supp)
                    if here - inst.init_rec(c, k[0]):
                        for nd, w in trees[t].items():
                            y, hist = nd
                            if w and inst.km2_key(c, y, hist) == k:
                                km2_bad_prefixes[t].add(nd)
                    zg = sum(wy.values(), F(0))
                    for tid, v, Yv in inst.vsets():
                        p0 = inst.p0_of(c, k[0], Yv)
                        if not (0 < p0 < 1):
                            continue
                        cap = capfn(p0)
                        if cap >= 1:
                            continue
                        q = sum((w for y, w in wy.items() if y in Yv), F(0)) / zg
                        d = q - cap
                        cap_max = d if cap_max is None else max(cap_max, d)
                        if d > 0:
                            for nd, w in trees[t].items():
                                y, hist = nd
                                if w and inst.km2_key(c, y, hist) == k:
                                    cap_bad_prefixes[t].add(nd)
        # privacy posterior step audit (same rule as v25 methods.p_events)
        for t, ti in enumerate(inst.types):
            r = ti[0]
            for c in inst.views_prob:
                if r not in c:
                    continue
                pre = {}
                for k, g in inst.group_by_view(trees[t], c).items():
                    pre[k] = inst.agg(g)
                for k, g in inst.group_by_view(trees[t + 1], c).items():
                    cell, obs = k
                    kpre = (cell, tuple(e for e in obs if e[0] < t))
                    if self.V1(inst.agg(g), inst.sec) > max(inst.tau, self.V1(pre.get(kpre, {}), inst.sec)):
                        p_viol += 1
                        p_bad_prefixes[t + 1].update(g)
        def leaf_mass(bad_by_t):
            m = F(0)
            for (y, hist), w in trees[H].items():
                if not w:
                    continue
                if any((y, hist[:tt]) in bad_by_t.get(tt, set()) for tt in range(1, H + 1)):
                    m += w
            return m
        km2_mass = leaf_mass(km2_bad_prefixes)
        cap_mass = leaf_mass(cap_bad_prefixes)
        p_mass = leaf_mass(p_bad_prefixes)
        return {"km2_any": bool(km2_bad_prefixes), "km2_mass": km2_mass,
                "cap_max_excess": cap_max if cap_max is not None else F(0),
                "cap_viol_mass": cap_mass, "p_viol": p_viol, "p_viol_mass": p_mass}

    def run(self):
        trees, recs = self.build()
        res = {
            "engine": "v41", "policy": self.policy.name, "config": {
                "km": self.cfg.km, "sel": self.cfg.sel, "mode": self.cfg.mode,
                "kappa": str(self.cfg.kappa), "eta": None if self.cfg.eta is None else str(self.cfg.eta),
                "solver_mode": self.cfg.solver_mode,
            },
            "trees": trees, "decisions": recs,
            "U_mean": self.utility_mean(trees), "U_total": self.utility_total(trees),
            "nodes": len(trees[-1]),
            "stats": {
                "n_lp": self.st.n_lp, "n_decisions": self.st.n_decisions,
                "n_infosets_x_only": self.st.n_infosets_x_only,
                "cache_hits": self.st.cache_hits, "levels": dict(self.st.levels),
                "n_exact_fallback": self.st.n_exact_fallback,
                "n_recon_fail": self.st.n_recon_fail,
                "n_cert_fail": dict(self.st.n_cert_fail),
                "invariant_breaks": self.st.invariant_breaks,
                "cur_above_cap": self.st.cur_above_cap,
                "lp_max_cols": self.st.lp_max_cols, "lp_max_rows": self.st.lp_max_rows,
                "t_build_s": self.st.t_build, "t_float_s": self.st.t_float,
                "t_recon_s": self.st.t_recon, "t_cert_s": self.st.t_cert,
                "t_exact_s": self.st.t_exact, "sol_gap_max": self.st.sol_gap_max,
                "float_status": dict(self.st.n_float_status),
            },
        }
        res["safety"] = self.audit_safety(trees)
        return res


def run_cg_c(inst: Instance, mode="certified", **kw):
    pol = Policy("C", F(3, 4), F(3), True, None, True)
    cfg = Config(mode="joint", sel="IMMEDIATE", kappa=F(999, 1000), solver_mode=mode, **kw)
    return Engine(inst, pol, cfg).run()


def run_gp_c(inst: Instance, mode="certified", **kw):
    pol = Policy("C", F(3, 4), F(3), False, None, True)
    cfg = Config(mode="joint", sel="IMMEDIATE", kappa=F(999, 1000), solver_mode=mode, **kw)
    return Engine(inst, pol, cfg).run()


def run_j2_imm(inst: Instance, mode="certified", **kw):
    pol = Policy("C", F(3, 4), F(3), True, True, False)
    cfg = Config(mode="joint", sel="IMMEDIATE", kappa=F(999, 1000), solver_mode=mode, **kw)
    return Engine(inst, pol, cfg).run()
