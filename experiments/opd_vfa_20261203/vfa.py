"""OPD as a value-function / opportunity-cost decision rule on the dual-semantic feasible set (THEORY.md).

Reuses the frozen dual-semantics experiment (experiments/cogniguard_dual_20261129/dual.py) unchanged by import:
same instances, same menu (every arm picks from D.menu), same episode sampling, same safety rule.

Value function (THEORY.md section 2). For an option u and a combinatorial flag b (= R on u is witness-free), the
joint-channel LP on the FULL world set of the instance cell, with unnormalised belief g as right-hand side:
    F~_{u,b}(g) = max sum_{y,o} u(o) m(y,o)
                  s.t. sum_o m(y,o) = g(y)                          (world mass)
                       sum_y m(y,o) (1[s(y)=s] - tau) <= 0          (posterior of every output keeps V1 <= tau)
                       m(y,o) >= 0 only on allowed (y,o)            (R only if b; true value / fixed coarse value / X)
F_{u,b}(g) = F~/|g|;  V(g, H) = sum_j q_j max_{u in options(j)} F_{u, b(H,u)}(g).
Decision (lambda_t multiplies the opportunity cost C(x,a) = V(x) - E_o V(x'_o)):
    a* = argmax_a eu(a) - lambda_t C(x,a)  ==  argmax_a eu(a) + lambda_t E_o V(x'_o).

Arms (new):
  VF_EXACT      lambda = 1, every successor value by an exact LP (cached).
  VF_SW0        certified sandwich, epsilon = 0: lower bounds from a primal pool, upper bounds from dual cuts;
                exact LPs only where needed to separate the contenders. Decisions must equal VF_EXACT.
  VF_SW01       same with epsilon = 0.01 (chosen action's score within 0.01 of the exact best).
  VF_LOWER      lower bound only (deterministic primal pool, no LP): the existing OPD rule on this value scale.
  VF_SW0V       sandwich, epsilon = 1e-9 (value-certified: regret <= 1e-9, ties may be broken differently).
  VF_H          lambda_t = 1[remaining steps > 1] (no opportunity cost at the last step), sandwich epsilon = 0.
  VF_HR         lambda_t = remaining steps - 1 (post-decision capacity held for every remaining step), eps 1e-9.
Frozen arms re-run for reference through D.choose: IMMEDIATE, OPD_UNI, MPC2, OPT_MENU.
"""

from __future__ import annotations

import gzip
import json
import random
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_20261129 import dual as D

HERE = Path(__file__).parent
OUT = HERE / "results"
BETA = D.BETA
NEW_ARMS = ("VF_EXACT", "VF_SW0", "VF_SW0V", "VF_SW01", "VF_LOWER", "VF_H", "VF_HR")
FROZEN_ARMS = ("IMMEDIATE", "OPD_UNI", "MPC2", "OPT_MENU")
EPS = {"VF_SW0": 0.0, "VF_SW0V": 1e-9, "VF_SW01": 0.01, "VF_H": 0.0, "VF_HR": 1e-9}
SEP = 1e-9


def util(o):
    return 1.0 if o[0] == "R" else BETA if o[0] == "D" else 0.0


# ------------------------------------------------------------------ the LP family F_{u,b}

class OptionLP:
    """Fixed constraint matrix for (u, b); only the right-hand side g changes (THEORY Lemma 1)."""

    def __init__(self, T, worlds, u, b, tau):
        self.worlds, self.u, self.b, self.tau = worlds, u, b, tau
        self.widx = {y: i for i, y in enumerate(worlds)}
        cm = AB.coarse_map(T, u, worlds)                       # fixed over the whole cell
        vals = sorted({AB.val(T, u, y) for y in worlds}, key=repr)
        self.outs = ([("R", v) for v in vals] if b else []) + [("D", 0), ("D", 1), ("X",)]
        self.secrets = sorted({int(T.sidx[y]) for y in worlds})
        self.sid = np.array([int(T.sidx[y]) for y in worlds])
        cols = []
        for y in worlds:
            v = AB.val(T, u, y)
            ok = ({("R", v)} if b else set()) | {("D", cm[v]), ("X",)}
            cols += [(y, o) for o in self.outs if o in ok]
        self.cols = cols
        self.oidx = {o: k for k, o in enumerate(self.outs)}
        n, ny = len(cols), len(worlds)
        self.c = np.array([-util(o) for _, o in cols])
        self.A_eq = np.zeros((ny, n))
        self.A_ub = np.zeros((len(self.outs) * len(self.secrets), n))
        for k, (y, o) in enumerate(cols):
            self.A_eq[self.widx[y], k] = 1.0
            for si, s in enumerate(self.secrets):
                self.A_ub[self.oidx[o] * len(self.secrets) + si, k] = (1.0 if T.sidx[y] == s else 0.0) - tau
        # coefficient of mu_{o,s} in the dual constraint of column (y,o)
        self.coef = (self.sid[:, None] == np.array(self.secrets)[None, :]).astype(float) - tau     # [y, s]

    def vec(self, g):
        v = np.zeros(len(self.worlds))
        for y, p in g.items():
            v[self.widx[y]] = p
        return v

    def solve(self, gvec):
        """Exact value of F~ at gvec, a repaired dual cut lambda (valid for every g, and for b=0 if solved with b=1),
        and the conditional mechanism on the support of gvec."""
        res = linprog(self.c, A_ub=self.A_ub, b_ub=np.zeros(self.A_ub.shape[0]), A_eq=self.A_eq, b_eq=gvec,
                      bounds=[(0, None)] * len(self.cols), method="highs")
        assert res.status == 0, res.message
        lam = -np.asarray(res.eqlin.marginals, dtype=float)
        mu = np.maximum(0.0, -np.asarray(res.ineqlin.marginals, dtype=float)).reshape(len(self.outs), len(self.secrets))
        # repair: lambda_y >= u(o) - sum_s mu_{o,s} coef[y,s] for every allowed column -> dual feasible exactly
        for (y, o) in self.cols:
            i = self.widx[y]
            need = util(o) - float(mu[self.oidx[o]] @ self.coef[i])
            if lam[i] < need:
                lam[i] = need
        mech = np.zeros((len(self.worlds), len(self.outs)))
        for k, (y, o) in enumerate(self.cols):
            mech[self.widx[y], self.oidx[o]] = max(0.0, res.x[k])
        rows = mech.sum(1)
        for i in range(len(self.worlds)):
            if rows[i] > 1e-12:
                mech[i] /= rows[i]
            else:
                mech[i, self.oidx[("X",)]] = 1.0               # worlds outside the solve support: refuse
        return -res.fun, lam, mech

    def det_mechs(self, T):
        """Deterministic release (if b), degrade, refuse: primal points available without any LP."""
        out = []
        cm = AB.coarse_map(T, self.u, self.worlds)
        for kind in (("R", "D", "X") if self.b else ("D", "X")):
            m = np.zeros((len(self.worlds), len(self.outs)))
            for i, y in enumerate(self.worlds):
                v = AB.val(T, self.u, y)
                o = ("R", v) if kind == "R" else ("D", cm[v]) if kind == "D" else ("X",)
                m[i, self.oidx[o]] = 1.0
            out.append(m)
        return out

    def mech_value(self, mech, gvec):
        """Value of a conditional mechanism at g if it is feasible there (else None)."""
        joint = gvec[:, None] * mech                            # [y, o]
        load = joint.T @ self.coef                              # [o, s]
        if (load > 1e-9).any():
            return None
        return float(joint.sum(0) @ np.array([util(o) for o in self.outs]))

    def lift(self, mech, other):
        """Express a mechanism of LP `other` (same u) in this LP's output order (used for b=0 -> b=1)."""
        m = np.zeros((len(self.worlds), len(self.outs)))
        for k, o in enumerate(other.outs):
            m[:, self.oidx[o]] += mech[:, k]
        return m


class Values:
    """Per-instance value oracle with exact cache, dual-cut bundle and primal pool (shared across episodes)."""

    def __init__(self, T, worlds, types, q, W, tau):
        self.T, self.worlds, self.types, self.q, self.W = T, worlds, types, q, W
        opts = sorted({u for o in types for u in o})
        self.lp = {(u, b): OptionLP(T, worlds, u, b, tau) for u in opts for b in (0, 1)}
        self.cuts = {k: [] for k in self.lp}
        self.pool = {k: lp.det_mechs(T) for k, lp in self.lp.items()}
        self.exact = {}
        self.n_lp = 0
        self.Q = {u: sum(p for p, o in zip(q, types) if u in o) for u in opts}
        self.cut_checks = [0, 0]                                  # [checked, violated] (Lemma 3)

    @staticmethod
    def key(g):
        z = sum(g.values())
        return tuple(sorted((y, round(p / z, 12)) for y, p in g.items()))

    def solve(self, u, b, g):
        k = (u, b, self.key(g))
        if k not in self.exact:
            lp = self.lp[(u, b)]
            gv = lp.vec(g)
            z = gv.sum()
            val, lam, mech = lp.solve(gv / z)
            self.n_lp += 1
            # Lemma 3 audit: every stored cut (incl. those from b=1 when b=0) upper-bounds the new exact value
            for lam_old in self.cuts[(u, b)] + (self.cuts[(u, 1)] if b == 0 else []):
                self.cut_checks[0] += 1
                self.cut_checks[1] += float(lam_old @ (gv / z)) < val - 1e-7
            self.exact[k] = val
            self.cuts[(u, b)].append(lam)
            self.pool[(u, b)].append(mech)
            if b == 0:
                self.pool[(u, 1)].append(self.lp[(u, 1)].lift(mech, lp))
        return self.exact[k]

    def bounds(self, u, b, g):
        k = (u, b, self.key(g))
        if k in self.exact:
            v = self.exact[k]
            return v, v
        lp = self.lp[(u, b)]
        gv = lp.vec(g)
        gv = gv / gv.sum()
        lo = max(v for v in (lp.mech_value(m, gv) for m in self.pool[(u, b)]) if v is not None)
        hi = 1.0 if b else BETA
        for lam in self.cuts[(u, b)] + (self.cuts[(u, 1)] if b == 0 else []):
            hi = min(hi, float(lam @ gv))
        return lo, max(lo, hi)

    def bflag(self, held, u):
        return int(D.comb_ok(self.W, held, u))


# ------------------------------------------------------------------ decision rules

def successors(pi, held, item):
    z = sum(pi.values())
    return [(p, g, h) for p, g, h in D.branches(pi, held, item)]


def score_exact(vals, pi, held, item, lam):
    s = item[3]
    if lam == 0:
        return s
    for p, g, h in successors(pi, held, item):
        s += lam * p * sum(qj * max(vals.solve(u, vals.bflag(h, u), g) for u in opts)
                           for qj, opts in zip(vals.q, vals.types))
    return s


def score_bounds(vals, pi, held, item, lam, detail=None):
    lo = hi = item[3]
    if lam == 0:
        return lo, hi
    for si, (p, g, h) in enumerate(successors(pi, held, item)):
        b = {u: vals.bounds(u, vals.bflag(h, u), g) for u in vals.Q}
        for qj, opts in zip(vals.q, vals.types):
            lo += lam * p * qj * max(b[u][0] for u in opts)
            hi += lam * p * qj * max(b[u][1] for u in opts)
        if detail is not None:
            for u, (l, h_) in b.items():
                if h_ - l > 1e-12:
                    detail.append((p * vals.Q[u] * (h_ - l), u, vals.bflag(h, u), g))
    return lo, hi


def choose_new(arm, vals, ctx, pi, held, ti, steps_left, stats):
    items = D.menu(ctx, pi, held, ti)
    lam = float(steps_left > 1) if arm == "VF_H" else float(steps_left - 1) if arm == "VF_HR" else 1.0
    if arm == "VF_EXACT":
        ex = [score_exact(vals, pi, held, it, lam) for it in items]
        pick = min(range(len(items)), key=lambda i: (-ex[i], D.order_key(items[i])))
        # counterfactual on the same state: the lower-bound rule (= existing OPD on this scale), and its certificate
        lo_only = [score_bounds(vals, pi, held, it, lam)[0] for it in items]
        low = min(range(len(items)), key=lambda i: (-lo_only[i], D.order_key(items[i])))
        stats["lower_agrees"] += low == pick
        stats["lower_regret"].append(ex[pick] - ex[low])
        return items[pick]
    if arm == "VF_LOWER":
        return min(items, key=lambda it: (-score_bounds(vals, pi, held, it, lam)[0], D.order_key(it)))
    eps = EPS[arm]
    first = True
    while True:
        bnd = [score_bounds(vals, pi, held, it, lam) for it in items]
        order = sorted(range(len(items)), key=lambda i: (-bnd[i][0], D.order_key(items[i])))
        best = order[0]
        if eps == 0:      # exact-equivalent: rivals not strictly below, unless all contenders are exact (same tie rule)
            rivals = [i for i in order[1:] if bnd[i][1] >= bnd[best][0] - SEP]
            if rivals and all(bnd[i][1] - bnd[i][0] <= 1e-12 for i in [best] + rivals):
                # all contenders exact: decide with the same arithmetic and tie rule as VF_EXACT
                cont = [best] + rivals
                ex = {i: score_exact(vals, pi, held, items[i], lam) for i in cont}
                stats["certified_without_lp"] += first
                return items[min(cont, key=lambda i: (-ex[i], D.order_key(items[i])))]
            done = not rivals
        else:             # eps-certified: exact score of the choice >= exact best - eps (THEORY Prop 6)
            rivals = [i for i in order[1:] if bnd[i][1] > bnd[best][0] + eps]
            done = not rivals
        if done:
            stats["certified_without_lp"] += first
            return items[best]
        detail = []
        for i in [best] + rivals:
            score_bounds(vals, pi, held, items[i], lam, detail)
        if not detail:                                          # contenders exact but within eps: done
            stats["certified_without_lp"] += first
            return items[best]
        _, u, b, g = max(detail, key=lambda d: d[0])
        vals.solve(u, b, g)
        first = False


# ------------------------------------------------------------------ episodes (identical sampling to dual.episode)

def episode(ctx, vals, x, pi0, held0, seq, arm, rng, memo, stats):
    T = ctx.T
    pi, held = dict(pi0), held0
    u_tot, pviol, cviol, thr_drift = 0.0, 0, 0, 0
    for t, ti in enumerate(seq):
        thr = ctx.thr(pi)
        thr_drift += abs(thr - ctx.tau) > 1e-9                  # Lemma 1: thr stays tau on every reachable belief
        steps_left = len(seq) - t
        stats["decisions"] += 1
        if arm in FROZEN_ARMS:
            it = D.choose(arm, ctx, pi, held, ti, steps_left, memo)
        else:
            it = choose_new(arm, vals, ctx, pi, held, ti, steps_left, stats)
        stats["trace"].append(f"{it[0]}{it[1]}")
        M = it[4]
        outs = list(M[x])
        o = outs[rng.choices(range(len(outs)), weights=[M[x][k] for k in outs])[0]]
        u_tot += util(o)
        pi = {y: p * M[y].get(o, 0.0) for y, p in pi.items() if p * M[y].get(o, 0.0) > 1e-15}
        if o[0] == "R":
            held = held | {it[2]}
        pviol += AB.vmax(T, pi) - thr > 1e-7
        cviol += any(w <= held for w in ctx.W)
    return u_tot / len(seq), pviol, cviol, thr_drift


def diagnostics(ctx, vals, pi0, held0):
    """Theory checks at the initial state (THEORY Props 2, 4, 5): sign of C, decomposition, set-function shape."""
    out = {"C": [], "C_comb": [], "neg_C": 0, "items": 0}
    def V(g, h):
        return sum(qj * max(vals.solve(u, vals.bflag(h, u), g) for u in opts) for qj, opts in zip(vals.q, vals.types))
    v0 = V(pi0, held0)
    for ti in range(len(ctx.types)):
        for it in D.menu(ctx, pi0, held0, ti):
            succ = D.branches(pi0, held0, it)
            ev = sum(p * V(g, h) for p, g, h in succ)
            ev_noh = sum(p * V(g, held0) for p, g, h in succ)      # same beliefs, holdings not advanced
            c, c_comb = v0 - ev, ev_noh - ev
            out["items"] += 1
            out["C"].append(c)
            out["C_comb"].append(c_comb)
            out["neg_C"] += c < -1e-9
    # set function of deterministic releases at the initial belief: loss(S) = V(pi0,H0) - E V(after releasing S)
    def after(S):
        groups = [(1.0, dict(pi0))]
        for u in S:
            nxt = []
            for w, g in groups:
                z = sum(g.values())
                for gg in AB.split(ctx.T, g, lambda y: AB.val(ctx.T, u, y)).values():
                    nxt.append((w * sum(gg.values()) / z, gg))
            groups = nxt
        if any(AB.vmax(ctx.T, g) > ctx.tau + 1e-9 for _, g in groups):
            return None                                  # outside the safe belief cone: V undefined, pair skipped
        h = held0 | set(S)
        return sum(w * V(g, h) for w, g in groups)
    opts = sorted(vals.Q)
    sub = sup = pairs = 0
    for i, a in enumerate(opts):
        for b in opts[i + 1:]:
            fa, fb, fab = after([a]), after([b]), after([a, b])
            if None in (fa, fb, fab):
                continue
            la, lb, lab = v0 - fa, v0 - fb, v0 - fab
            pairs += 1
            sub += lab < la + lb - 1e-9        # complementary-free: loss subadditive
            sup += lab > la + lb + 1e-9        # loss superadditive (XOR-like: joint release costs more)
    out.update(pairs=pairs, loss_subadditive=sub, loss_superadditive=sup)
    return out


def run(seed, arms=NEW_ARMS + FROZEN_ARMS, n_ep=D.E):
    got = D.make(seed)
    if got is None:
        return None
    T, x, pi, types, q, W, held0 = got
    out = {"seed": seed, "name": T.st.name, "n_worlds": len(pi), "res": {}}
    for tau in D.TAUS:
        if AB.vmax(T, pi) > tau - 1e-9:
            continue
        r = {}
        worlds = sorted(pi)
        for arm in arms:
            ctx = D.Ctx(T, W, types, q, tau)
            vals = Values(T, worlds, types, q, W, tau)
            memo, stats = {}, {"decisions": 0, "certified_without_lp": 0, "trace": [], "lower_agrees": 0,
                                "lower_regret": []}
            us, pv, cv, drift = [], 0, 0, 0
            t0 = time.process_time()
            try:
                for e in range(n_ep):
                    srng = random.Random(f"dual/seq/{seed}/{e}")
                    seq = [srng.choices(range(len(q)), weights=q)[0] for _ in range(D.H)]
                    u, a, b, d = episode(ctx, vals, x, pi, held0, seq, arm, random.Random(f"dual/out/{seed}/{e}"),
                                         memo, stats)
                    us.append(u)
                    pv, cv, drift = pv + a, cv + b, drift + d
            except OverflowError:
                r[arm] = {"skipped": "state cap"}
                continue
            r[arm] = {"utility": float(np.mean(us)), "per_episode": us, "prob_violations": pv, "comb_violations": cv,
                      "thr_drift": drift, "lp_solves": vals.n_lp + len(ctx.lp_cache), "vf_lp": vals.n_lp,
                      "menu_lp": len(ctx.lp_cache), "cpu_s": time.process_time() - t0,
                      "cut_checks": vals.cut_checks, **stats, "trace": "".join(c + "," for c in stats["trace"])}
        dctx = D.Ctx(T, W, types, q, tau)
        dvals = Values(T, worlds, types, q, W, tau)
        out["res"][str(tau)] = {"arms": r, "diag": diagnostics(dctx, dvals, pi, held0)}
    return out if out["res"] else None


def main(stage):
    OUT.mkdir(parents=True, exist_ok=True)
    seeds = range(300000, 300020) if stage == "dry" else range(200000, 200400)
    with Pool(8) as pool:
        rows = [r for r in pool.imap_unordered(run, list(seeds), chunksize=1) if r]
    path = OUT / ("dry_raw.json.gz" if stage == "dry" else "vfa_raw.json.gz")
    with gzip.open(path, "wt") as h:
        json.dump(rows, h, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print(stage, len(rows))


if __name__ == "__main__":
    main(sys.argv[1])
