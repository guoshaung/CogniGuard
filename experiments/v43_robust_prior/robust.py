"""V43: finite multi-prior robust joint disclosure control on top of the V41 engine (read-only import).

One disclosure channel per information set must satisfy, for EVERY candidate prior pi_k in a finite set,
the same privacy step bound, KM-v2 kappa rows/possibilistic check and CG asset caps that the V41 engine
enforces under a single prior.  The tree (policy) is shared; candidate k's beliefs are the reference-prior
node weights times pi_k(y)/pi_ref(y), i.e. each candidate keeps its own multi-round belief update.
Utility is still maximised under the reference prior.  Guarantees cover only the listed priors.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from fractions import Fraction as F

from experiments.v41_core_engine.engine.engine import Engine, Policy, Config
from experiments.v41_core_engine.engine.instance import Instance, InvariantError

CG = Policy("C", F(3, 4), F(3), True, None, True)
GP = Policy("C", F(3, 4), F(3), False, None, True)


def cfg(rho=F(0)):
    """rho > 0: state-independent random refusal folded into the executed channel (V41 Config.fail_rate);
    planning, certification and the tree all use the executed channel."""
    return Config(mode="joint", sel="IMMEDIATE", kappa=F(999, 1000), solver_mode="certified", fail_rate=F(rho))


class ExecEngine(Engine):
    """V41 Engine whose LP menu items carry the EXECUTED channel (V41 keeps the planned LP channel in it[6], which
    only differs from the executed one when fail_rate > 0).  With rho = 0 this is identical to Engine."""

    def menu(self, G, ti):
        items = super().menu(G, ti)
        return [it[:6] + (it[4],) if it[0] == "LP" else it for it in items]


class RobustEngine(ExecEngine):
    def __init__(self, inst_ref: Instance, cand_priors, policy, config):
        super().__init__(inst_ref, policy, config)
        ref = inst_ref.prior
        self.cands, self.ratios = [], []
        for p in cand_priors:
            p = tuple(F(x) for x in p)
            if any((a > 0) != (b > 0) for a, b in zip(p, ref)):
                raise ValueError("candidate prior support differs from reference")
            if p == ref:
                continue                       # reference constraints are already enforced by the base engine
            self.cands.append(Engine(replace(inst_ref, prior=p), policy, config))   # used only for rows/certify
            self.ratios.append(tuple((a / b if b else F(0)) for a, b in zip(p, ref)))
        self._ctx = []
        self.rob_rows = 0

    def menu(self, G, ti):
        r = self.inst.types[ti][0]
        ctx = []
        for e, rat in zip(self.cands, self.ratios):
            Gk = {nd: w * rat[nd[0]] for nd, w in G.items() if w}
            consk = e.inst.priv_constraints(Gk, r)
            groupsk = e.inst.km2_groups(Gk, r)
            if any(g[4] for g in groupsk):
                raise InvariantError("candidate prior: information set already carries a new reconstruction")
            capk = e.cap_constraints(groupsk) if self.policy.caps else []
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

    def build_problem(self, G, ti, option_u=None, base=None, cons=None, groups=None,
                      useP=True, useK=True, v2=True, kappa=None):
        out = super().build_problem(G, ti, option_u=option_u, base=base, cons=cons, groups=groups,
                                    useP=useP, useK=useK, v2=v2, kappa=kappa)
        problem, idx = out[0], out[1]
        seen = {tuple(sorted(r.items())) for r in problem.ub_rows}
        for e, Gk, consk, groupsk, capk in self._ctx:
            pk, idxk, *_ = e.build_problem(Gk, ti, option_u=option_u, base=e.inst.agg(Gk), cons=consk,
                                           groups=groupsk, useP=useP, useK=useK, v2=v2, kappa=kappa)
            if idxk != idx:
                raise InvariantError("candidate LP column layout differs")
            for row in pk.ub_rows:
                key = tuple(sorted(row.items()))
                if key not in seen:
                    seen.add(key)
                    problem.ub_rows.append(row)
                    self.rob_rows += 1
        self.st.lp_max_rows = max(self.st.lp_max_rows, len(problem.ub_rows))
        return out


def plan(inst: Instance, ref_prior, cand_priors, policy, rho=F(0)):
    """Return (trees under the reference prior, decisions, stats)."""
    base = replace(inst, prior=tuple(F(x) for x in ref_prior))
    eng = RobustEngine(base, cand_priors, policy, cfg(rho)) if cand_priors else ExecEngine(base, policy, cfg(rho))
    trees, recs = eng.build()
    st = {"n_lp": eng.st.n_lp, "n_decisions": eng.st.n_decisions, "lp_max_rows": eng.st.lp_max_rows,
          "lp_max_cols": eng.st.lp_max_cols, "n_exact_fallback": eng.st.n_exact_fallback,
          "levels": dict(eng.st.levels), "n_cert_fail": dict(eng.st.n_cert_fail),
          "rob_rows": getattr(eng, "rob_rows", 0), "n_cands_extra": len(getattr(eng, "cands", []))}
    return trees, recs, st


def reweight(trees, ref, tgt):
    return [{(y, h): w * tgt[y] / ref[y] for (y, h), w in t.items() if ref[y]} for t in trees]


DELTAS = (F(0), F(1, 100), F(5, 100))


def audit(inst: Instance, trees, policy=CG):
    """Excess profile under inst.prior (trees must already carry that prior's weights).
    Asset cap C(3/4,3) over comb views (V41 audit rule) and privacy step bound (V41/V25 p_events rule).
    Returns max excess and leaf mass whose worst prefix excess > delta."""
    eng = Engine(inst, policy, cfg())
    H = len(trees) - 1
    capfn = lambda p0: min(max(F(3, 4), p0), 3 * p0)
    am, pm = defaultdict(dict), defaultdict(dict)
    amx = pmx = None
    for t in range(1, H + 1):
        for c in inst.views_comb:
            gr = defaultdict(lambda: defaultdict(F))
            nodes = defaultdict(list)
            for nd, w in trees[t].items():
                if w:
                    k = inst.km2_key(c, nd[0], nd[1])
                    gr[k][nd[0]] += w
                    nodes[k].append(nd)
            for k, wy in gr.items():
                zg = sum(wy.values(), F(0))
                best = None
                for tid, v, Yv in inst.vsets():
                    p0 = inst.p0_of(c, k[0], Yv)
                    if not (0 < p0 < 1):
                        continue
                    cap = capfn(p0)
                    if cap >= 1:
                        continue
                    d = sum((w for y, w in wy.items() if y in Yv), F(0)) / zg - cap
                    best = d if best is None else max(best, d)
                if best is not None:
                    amx = best if amx is None else max(amx, best)
                    for nd in nodes[k]:
                        am[t][nd] = max(best, am[t].get(nd, best))
    for t, ti in enumerate(inst.types):
        r = ti[0]
        for c in inst.views_prob:
            if r not in c:
                continue
            pre = {k: inst.agg(g) for k, g in inst.group_by_view(trees[t], c).items()}
            for k, g in inst.group_by_view(trees[t + 1], c).items():
                cell, obs = k
                kpre = (cell, tuple(e for e in obs if e[0] < t))
                d = eng.V1(inst.agg(g), inst.sec) - max(inst.tau, eng.V1(pre.get(kpre, {}), inst.sec))
                pmx = d if pmx is None else max(pmx, d)
                for nd in g:
                    pm[t + 1][nd] = max(d, pm[t + 1].get(nd, d))

    def leaf(marked):
        out = {d: F(0) for d in DELTAS}
        for (y, hist), w in trees[H].items():
            if not w:
                continue
            mx = None
            for tt in range(1, H + 1):
                e = marked.get(tt, {}).get((y, hist[:tt]))
                if e is not None:
                    mx = e if mx is None else max(mx, e)
            if mx is not None:
                for d in DELTAS:
                    if mx > d:
                        out[d] += w
        return out

    a, p = leaf(am), leaf(pm)
    # joint: a trajectory with at least one asset OR privacy excess > delta
    jm = defaultdict(dict)
    for src in (am, pm):
        for tt, d in src.items():
            for nd, e in d.items():
                jm[tt][nd] = max(e, jm[tt].get(nd, e))
    j = leaf(jm)
    res = {"cap_max_excess": float(amx) if amx is not None else 0.0,
           "priv_max_excess": float(pmx) if pmx is not None else 0.0}
    for d in DELTAS:
        res[f"cap_mass_gt_{float(d)}"] = float(a[d])
        res[f"priv_mass_gt_{float(d)}"] = float(p[d])
        res[f"joint_mass_gt_{float(d)}"] = float(j[d])
    # utility under this prior
    tot = F(0)
    for tr in trees[1:]:
        for (_, hist), w in tr.items():
            tot += w * eng.U_eta(hist[-1][1])
    res["U_mean"] = float(tot / H) if H else 0.0
    return res
