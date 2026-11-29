"""Dual-semantics joint experiment (PREREG_DUAL.md). One attacker (k = 1), finite output events, H = 5.

Reuses CGC4 Task AB unchanged by import (instances, val, coarse_map, vmax, split, sim_ok). A second, COMBINATORIAL
asset is added on the same structure: a witness family over its units (each witness 2-3 units). Holdings H = units of
the attacker's known view K0 plus every unit actually RELEASED ("R" output); degrade/refuse deliver no unit.

SAME ACTION MENU AND SAME SAFETY FOR EVERY ARM. For the requested task, the menu is, per option u:
  LP_u : the joint-channel mechanism maximising expected immediate utility subject to BOTH constraints
         (probabilistic: every output keeps max_s P(s|.) <= thr = max(tau, V1(pi)); combinatorial: "R" outputs are
         allowed only if H + {u} contains no witness)  -- the same LP as CGC4 `lp`, plus the combinatorial bound;
  R_u  : deterministic release, if simulatable-safe for every world in the support AND combinatorially safe;
  D_u  : deterministic degrade, if simulatable-safe;
  X    : refuse.
The OPERATOR (which option, which menu item) is chosen from public quantities only (pi, H, q, t); only the realised
output value depends on the true world x (sampled from the chosen mechanism).
"""

from __future__ import annotations

import gzip
import json
import random
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

from experiments.cogniguard_cgc4 import ab_exp as AB

HERE = Path(__file__).parent
OUT = HERE / "results"
H, BETA, E = AB.H, AB.BETA, 12
TAUS = (0.34, 0.5)
ARMS = ("IMMEDIATE", "MINLEAK", "MPC2", "OPD_UNI", "OPD_COMB", "OPD_PROB", "OPT_MENU")
OPT_STATE_CAP = 200_000
MECH_ORDER = {"LP": 0, "R": 1, "D": 2, "X": 3}


# ------------------------------------------------------------------ instance with the combinatorial asset

def witnesses(T, K0, types, seed):
    """2 witnesses of size 2-3 over units that appear in task options or in K0; each has >= 1 unit outside K0,
    so the initial view contains no witness."""
    rng = random.Random(f"dual/wit/{seed}")
    opt_units = sorted({u for opts in types for u in opts})
    k0 = [j for j in range(len(T.units)) if K0 >> j & 1]
    pool = sorted(set(opt_units) | set(k0))
    out = []
    for _ in range(50):
        if len(out) == 2:
            break
        size = rng.choice([2, 3])
        if len(pool) < size:
            continue
        w = frozenset(rng.sample(pool, size))
        if w - set(k0) and w not in out and not any(w <= o or o <= w for o in out):
            out.append(w)
    return tuple(out)


def make(seed):
    got = AB.instance(seed)
    if got is None:
        return None
    T, x, pi, types, q = got
    rng = random.Random(seed)
    # reconstruct K0 exactly as AB.instance drew it is not exposed; take it from the cell: units whose value is
    # constant over the cell and that were in the drawn view. AB.instance builds pi on the K0-cell, so we recover K0
    # by re-running its RNG draws.
    m = len(T.units)
    rel = [j for j in range(m) if T.relevant >> j & 1]
    K0 = None
    for _ in range(100):
        xx = rng.choices(range(len(T.prior)), weights=T.prior)[0]
        k0 = sum(1 << j for j in rng.sample(rel, rng.randrange(0, max(1, len(rel) - 2))))
        if T.cov[k0]:
            continue
        cand = [j for j in rel if not k0 >> j & 1]
        if len(cand) < 2:
            continue
        tys = [tuple(rng.sample(cand, min(len(cand), rng.choice([1, 2])))) for _ in range(5)]
        K0 = k0
        break
    assert K0 is not None and tys == list(types), "K0 reconstruction must reproduce AB.instance exactly"
    assert set(pi) == {y for y in range(len(T.prior)) if T.gid[K0, y] == T.gid[K0, x]}
    W = witnesses(T, K0, types, seed)
    held0 = frozenset(j for j in range(m) if K0 >> j & 1)
    return T, x, pi, types, q, W, held0


# ------------------------------------------------------------------ constraint pieces

def comb_ok(W, held, u):
    new = held | {u}
    return not any(w <= new for w in W)


def pkey(pi):
    return tuple(sorted((y, round(p, 12)) for y, p in pi.items()))


class Ctx:
    def __init__(self, T, W, types, q, tau):
        self.T, self.W, self.types, self.q, self.tau = T, W, types, q, tau
        self.lp_cache, self.sim_cache = {}, {}
        self.stats = {"decisions": 0, "comb_binds": 0, "prob_binds": 0}

    def thr(self, pi):
        return max(self.tau, AB.vmax(self.T, pi))

    def sim(self, pi, k, u, deg):
        key = (k, u, deg)
        if key not in self.sim_cache:
            self.sim_cache[key] = AB.sim_ok(self.T, pi, u, self.thr(pi), degrade=deg)
        return self.sim_cache[key]

    def lp(self, pi, k, u, allow_r):
        key = (k, u, allow_r)
        if key in self.lp_cache:
            return self.lp_cache[key]
        T, thr = self.T, self.thr(pi)
        xs = list(pi)
        cm = AB.coarse_map(T, u, xs)
        vals = sorted({AB.val(T, u, x) for x in xs}, key=repr)
        outs = ([("R", v) for v in vals] if allow_r else []) + [("D", 0), ("D", 1), ("X",)]
        allowed = {x: ({("R", AB.val(T, u, x))} if allow_r else set()) | {("D", cm[AB.val(T, u, x)]), ("X",)} for x in xs}
        idx = {(x, o): i for i, (x, o) in enumerate((x, o) for x in xs for o in outs)}
        n = len(idx)
        z = sum(pi.values())
        c = np.zeros(n)
        bounds = [(0, 0)] * n
        for (x, o), i in idx.items():
            if o in allowed[x]:
                bounds[i] = (0, 1)
            c[i] = -(pi[x] / z) * (1.0 if o[0] == "R" else BETA if o[0] == "D" else 0.0)
        A_eq = []
        for x in xs:
            r = np.zeros(n)
            for o in outs:
                r[idx[(x, o)]] = 1
            A_eq.append(r)
        A_ub = []
        for o in outs:
            for s in sorted({int(T.sidx[x]) for x in xs}):
                r = np.zeros(n)
                for x in xs:
                    r[idx[(x, o)]] = pi[x] * ((1 if T.sidx[x] == s else 0) - thr)
                A_ub.append(r)
        res = linprog(c, A_ub=np.array(A_ub), b_ub=np.zeros(len(A_ub)), A_eq=np.array(A_eq), b_eq=np.ones(len(xs)),
                      bounds=bounds, method="highs")
        out = None if res.status != 0 else ({x: {o: max(0.0, res.x[idx[(x, o)]]) for o in outs} for x in xs}, -res.fun)
        self.lp_cache[key] = out
        return out


def menu(ctx, pi, held, ti, record=False):
    """[(name, u, eu, mech)] where mech maps world -> {output: prob}. Same for every arm."""
    T, k = ctx.T, pkey(pi)
    items = []
    comb_binding = prob_binding = False
    for oi, u in enumerate(ctx.types[ti]):
        cok = comb_ok(ctx.W, held, u)
        r_prob = ctx.sim(pi, k, u, False)
        d_prob = ctx.sim(pi, k, u, True)
        comb_binding |= r_prob and not cok
        prob_binding |= cok and not r_prob
        got = ctx.lp(pi, k, u, cok)
        if got is not None:
            items.append(("LP", oi, u, got[1], got[0]))
        if r_prob and cok:
            items.append(("R", oi, u, 1.0, {x: {("R", AB.val(T, u, x)): 1.0} for x in pi}))
        if d_prob:
            cm = AB.coarse_map(T, u, pi)
            items.append(("D", oi, u, BETA, {x: {("D", cm[AB.val(T, u, x)]): 1.0} for x in pi}))
    items.append(("X", -1, None, 0.0, {x: {("X",): 1.0} for x in pi}))
    if record:
        ctx.stats["decisions"] += 1
        ctx.stats["comb_binds"] += comb_binding
        ctx.stats["prob_binds"] += prob_binding
    return items


def branches(pi, held, item):
    """[(prob, pi', held')] over the outputs of a menu item (public, does not use the true world)."""
    name, _, u, _, M = item
    outs = {o for d in M.values() for o in d}
    z = sum(pi.values())
    res = []
    for o in sorted(outs, key=repr):
        g = {y: p * M[y].get(o, 0.0) for y, p in pi.items() if p * M[y].get(o, 0.0) > 1e-15}
        if g:
            res.append((sum(g.values()) / z, g, held | {u} if o[0] == "R" else held))
    return res


def phi(ctx, pi, held, mode):
    """Opportunity value: sum_j q_j * best deterministic simulatable utility of task j (1 release, BETA degrade, 0)."""
    k = pkey(pi)
    tot = 0.0
    for p, opts in zip(ctx.q, ctx.types):
        best = 0.0
        for u in opts:
            r_prob = ctx.sim(pi, k, u, False)
            d_prob = ctx.sim(pi, k, u, True)
            cok = comb_ok(ctx.W, held, u)
            r = {"UNI": r_prob and cok, "PROB": r_prob, "COMB": cok}[mode]
            d = {"UNI": d_prob, "PROB": d_prob, "COMB": True}[mode]
            best = max(best, 1.0 if r else BETA if d else 0.0)
        tot += p * best
    return tot


def order_key(item):
    return (MECH_ORDER[item[0]], item[1])


def risk(ctx, pi, held, item):
    """MINLEAK: both risks normalised to [0, 1] before combining.
    r_p = (E[V1(pi')] - V1(pi)) / (1 - V1(pi))   fraction of the remaining uncertainty consumed (prob. scale)
    r_c = E[max_W |W n H'|/|W|] - max_W |W n H|/|W|   increase of the closest witness's covered fraction
    ordering: lexicographic on (max(r_p, r_c), r_p + r_c, -eu, menu order)."""
    T = ctx.T
    v0 = AB.vmax(T, pi)
    c0 = max(len(w & held) / len(w) for w in ctx.W) if ctx.W else 0.0
    ev = ec = 0.0
    for p, g, h in branches(pi, held, item):
        ev += p * AB.vmax(T, g)
        ec += p * (max(len(w & h) / len(w) for w in ctx.W) if ctx.W else 0.0)
    rp = (ev - v0) / (1 - v0) if v0 < 1 - 1e-12 else 0.0
    rc = ec - c0
    return max(rp, rc), rp + rc


def mpc2_value(ctx, pi, held, item):
    v = item[3]
    for p, g, h in branches(pi, held, item):
        nxt = 0.0
        for j, pj in enumerate(ctx.q):
            nxt += pj * max(it[3] for it in menu(ctx, g, h, j))
        v += p * nxt
    return v


def opt_value(ctx, pi, held, steps, memo):
    if steps == 0:
        return 0.0
    key = (pkey(pi), held, steps)
    if key in memo:
        return memo[key]
    if len(memo) > OPT_STATE_CAP:
        raise OverflowError
    tot = 0.0
    for j, pj in enumerate(ctx.q):
        tot += pj * max(it[3] + sum(p * opt_value(ctx, g, h, steps - 1, memo) for p, g, h in branches(pi, held, it))
                        for it in menu(ctx, pi, held, j))
    memo[key] = tot
    return tot


def choose(arm, ctx, pi, held, ti, steps_left, memo):
    items = menu(ctx, pi, held, ti, record=(arm == "IMMEDIATE"))
    if arm == "IMMEDIATE":
        return min(items, key=lambda it: (-it[3], order_key(it)))
    if arm == "MINLEAK":
        serving = [it for it in items if it[3] > 0] or items
        return min(serving, key=lambda it: (*risk(ctx, pi, held, it), -it[3], order_key(it)))
    if arm.startswith("OPD"):
        mode = arm.split("_")[1]
        def score(it):
            return it[3] + sum(p * phi(ctx, g, h, mode) for p, g, h in branches(pi, held, it))
        return min(items, key=lambda it: (-score(it), order_key(it)))
    if arm == "MPC2":
        return min(items, key=lambda it: (-mpc2_value(ctx, pi, held, it), order_key(it)))
    if arm == "OPT_MENU":
        def val(it):
            return it[3] + sum(p * opt_value(ctx, g, h, steps_left - 1, memo) for p, g, h in branches(pi, held, it))
        return min(items, key=lambda it: (-val(it), order_key(it)))
    raise ValueError(arm)


def episode(ctx, x, pi0, held0, seq, arm, rng, memo):
    T = ctx.T
    pi, held = dict(pi0), held0
    util = 0.0
    pviol = cviol = 0
    for t, ti in enumerate(seq):
        thr = ctx.thr(pi)
        it = choose(arm, ctx, pi, held, ti, len(seq) - t, memo)
        M = it[4]
        outs = list(M[x])
        o = outs[rng.choices(range(len(outs)), weights=[M[x][k] for k in outs])[0]]
        util += 1.0 if o[0] == "R" else BETA if o[0] == "D" else 0.0
        pi = {y: p * M[y].get(o, 0.0) for y, p in pi.items() if p * M[y].get(o, 0.0) > 1e-15}
        if o[0] == "R":
            held = held | {it[2]}
        pviol += AB.vmax(T, pi) - thr > 1e-7
        cviol += any(w <= held for w in ctx.W)
    return util / len(seq), pviol, cviol


def run(seed, arms=ARMS):
    got = make(seed)
    if got is None:
        return None
    T, x, pi, types, q, W, held0 = got
    out = {"seed": seed, "name": T.st.name, "n_worlds": len(pi), "witnesses": [sorted(w) for w in W], "res": {}}
    for tau in TAUS:
        if AB.vmax(T, pi) > tau - 1e-9:
            continue
        r = {}
        stats = None
        for arm in arms:
            ctx = Ctx(T, W, types, q, tau)
            memo = {}
            us, pv, cv = [], 0, 0
            try:
                for e in range(E):
                    srng = random.Random(f"dual/seq/{seed}/{e}")
                    seq = [srng.choices(range(len(q)), weights=q)[0] for _ in range(H)]
                    u, a, b = episode(ctx, x, pi, held0, seq, arm, random.Random(f"dual/out/{seed}/{e}"), memo)
                    us.append(u)
                    pv += a
                    cv += b
            except OverflowError:
                r[arm] = {"skipped": "state cap"}
                continue
            r[arm] = {"utility": float(np.mean(us)), "per_episode": us, "prob_violations": pv, "comb_violations": cv}
            if arm == "IMMEDIATE":
                stats = dict(ctx.stats)
        out["res"][str(tau)] = {"arms": r, "binding": stats}
    return out if out["res"] else None


def main(stage):
    OUT.mkdir(parents=True, exist_ok=True)
    seeds = range(300000, 300020) if stage == "dry" else range(200000, 200400)
    with Pool(8) as pool:
        rows = [r for r in pool.imap_unordered(run, list(seeds), chunksize=1) if r]
    path = OUT / ("dry_raw.json.gz" if stage == "dry" else "dual_raw.json.gz")
    with gzip.open(path, "wt") as h:
        json.dump(rows, h, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print(stage, len(rows))


if __name__ == "__main__":
    main(sys.argv[1])
