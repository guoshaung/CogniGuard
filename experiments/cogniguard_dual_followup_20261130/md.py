"""P1: multi-principal extension of the frozen dual-semantics experiment (N principals, coalition bound k).

Everything not listed here is reused unchanged from the frozen experiment (dual.make instances and witnesses, AB.val,
AB.vmax, tau grid, H, E, BETA, arms and their scoring rules).

Views. Principal i starts with view K0_i (K0_0 = the AB view; K0_1, K0_2 drawn per seed). Every coalition c with
|c| <= k is a VIEW: initial belief = prior restricted to the cell of OR_{i in c} K0_i around the true world x.
An output to requester i is observed by every view containing i; views not containing i do not change.
Since a view containing i knows at least what i knows, supp(beta_v) is a subset of supp(beta_{i}) at all times.

Mechanism for a request by i on unit u: defined on X_i = supp(beta_{i}); objective = expected utility under
beta_{i}; probabilistic constraint for EVERY view v containing i and every output o:
  max_s beta_v(s | o) <= thr_v = max(tau, V1(beta_v)).
The degrade coarsening is computed once on X_i and shared by all views (a single physical output).
Combinatorial constraint (CAIC, k): an "R" output of u to i is allowed only if, for every coalition c with |c| <= k
containing i, H_c + {u} contains no witness (H_c = union of members' holdings).
With N = 1, k = 1 the model is exactly the frozen single-attacker experiment (checked by a regression test).
"""

from __future__ import annotations

import gzip
import itertools
import json
import random
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_20261129 import dual as D

HERE = Path(__file__).parent
H, BETA, E, TAUS = D.H, D.BETA, D.E, D.TAUS
ARMS = D.ARMS
OPT_STATE_CAP = 200_000
MECH_ORDER = D.MECH_ORDER


# ------------------------------------------------------------------ instance

def cell(T, K, x):
    return frozenset(y for y in range(len(T.prior)) if T.gid[K, y] == T.gid[K, x])


def make(seed, N, k):
    got = D.make(seed)
    if got is None:
        return None
    T, x, pi0, types, q, W, held0 = got
    m = len(T.units)
    rel = [j for j in range(m) if T.relevant >> j & 1]
    K0_0 = sum(1 << j for j in held0)
    rng = random.Random(f"ma/{seed}")
    K0 = [K0_0]
    for _ in range(1, N):
        Ki = sum(1 << j for j in rng.sample(rel, rng.randrange(0, max(1, len(rel) - 2))))
        K0.append(Ki)
    req = [rng.randrange(N) for _ in types] if N > 1 else [0] * len(types)
    views = [c for r in range(1, k + 1) for c in itertools.combinations(range(N), r)]
    kmask = {c: 0 for c in views}
    for c in views:
        for i in c:
            kmask[c] |= K0[i]
    beta0 = {}
    for c in views:
        ys = cell(T, kmask[c], x)
        beta0[c] = {y: float(T.prior[y]) for y in ys}
    if N == 1:
        assert beta0[(0,)] == pi0
    held = tuple(frozenset(j for j in range(m) if K0[i] >> j & 1) for i in range(N))
    if any(any(w <= frozenset().union(*(held[i] for i in c)) for w in W) for c in views):
        return None                                          # a coalition already holds a witness: nothing to protect
    return {"T": T, "x": x, "types": types, "q": q, "W": W, "N": N, "k": k, "views": views, "beta0": beta0,
            "held0": held, "req": req, "K0": K0}


# ------------------------------------------------------------------ state helpers

def vkey(b):
    return tuple(sorted((y, round(p, 12)) for y, p in b.items()))


def skey(beta, held):
    return (tuple(vkey(beta[c]) for c in sorted(beta)), held)


def coarse(T, u, xs):
    return AB.coarse_map(T, u, xs)


def sim_ok_view(T, b, u, cm, thr, degrade):
    key = (lambda y: cm[AB.val(T, u, y)]) if degrade else (lambda y: AB.val(T, u, y))
    return all(AB.vmax(T, g) <= thr + 1e-9 for g in AB.split(T, b, key).values())


class Ctx:
    def __init__(self, inst, tau):
        self.I, self.tau = inst, tau
        self.T, self.W, self.types, self.q = inst["T"], inst["W"], inst["types"], inst["q"]
        self.lp_cache, self.sim_cache = {}, {}
        self.stats = {"decisions": 0, "comb_binds": 0, "prob_binds": 0, "coal_prob_binds": 0, "coal_comb_binds": 0}

    def thr(self, b):
        return max(self.tau, AB.vmax(self.T, b))

    def vin(self, i):
        return [c for c in self.I["views"] if i in c]

    def comb_ok(self, held, i, u, kmax=None):
        kmax = kmax or self.I["k"]
        for c in self.I["views"]:
            if i in c and len(c) <= kmax:
                new = frozenset().union(*(held[j] for j in c)) | {u}
                if any(w <= new for w in self.W):
                    return False
        return True

    def sim(self, beta, i, u, deg, only_single=False):
        vs = [(i,)] if only_single else self.vin(i)
        key = (tuple(vkey(beta[c]) for c in vs), i, u, deg)
        if key not in self.sim_cache:
            cm = coarse(self.T, u, list(beta[(i,)]))
            self.sim_cache[key] = all(sim_ok_view(self.T, beta[c], u, cm, self.thr(beta[c]), deg) for c in vs)
        return self.sim_cache[key]

    def lp(self, beta, i, u, allow_r):
        vs = self.vin(i)
        key = (tuple(vkey(beta[c]) for c in vs), i, u, allow_r)
        if key in self.lp_cache:
            return self.lp_cache[key]
        T = self.T
        base = beta[(i,)]
        xs = list(base)
        cm = coarse(T, u, xs)
        vals = sorted({AB.val(T, u, y) for y in xs}, key=repr)
        outs = ([("R", v) for v in vals] if allow_r else []) + [("D", 0), ("D", 1), ("X",)]
        allowed = {y: ({("R", AB.val(T, u, y))} if allow_r else set()) | {("D", cm[AB.val(T, u, y)]), ("X",)} for y in xs}
        idx = {(y, o): n for n, (y, o) in enumerate((y, o) for y in xs for o in outs)}
        n = len(idx)
        z = sum(base.values())
        c = np.zeros(n)
        bounds = [(0, 0)] * n
        for (y, o), j in idx.items():
            if o in allowed[y]:
                bounds[j] = (0, 1)
            c[j] = -(base[y] / z) * (1.0 if o[0] == "R" else BETA if o[0] == "D" else 0.0)
        A_eq = []
        for y in xs:
            r = np.zeros(n)
            for o in outs:
                r[idx[(y, o)]] = 1
            A_eq.append(r)
        A_ub = []
        for v in vs:
            b, thr = beta[v], self.thr(beta[v])
            for o in outs:
                for s in sorted({int(T.sidx[y]) for y in b}):
                    r = np.zeros(n)
                    for y in b:
                        r[idx[(y, o)]] = b[y] * ((1 if T.sidx[y] == s else 0) - thr)
                    A_ub.append(r)
        res = linprog(c, A_ub=np.array(A_ub), b_ub=np.zeros(len(A_ub)), A_eq=np.array(A_eq), b_eq=np.ones(len(xs)),
                      bounds=bounds, method="highs")
        out = None if res.status != 0 else ({y: {o: max(0.0, res.x[idx[(y, o)]]) for o in outs} for y in xs}, -res.fun)
        self.lp_cache[key] = out
        return out


def menu(ctx, beta, held, ti, record=False):
    T = ctx.T
    i = ctx.I["req"][ti]
    items = []
    cb = pb = ccb = cpb = False
    for oi, u in enumerate(ctx.types[ti]):
        cok = ctx.comb_ok(held, i, u)
        r_prob = ctx.sim(beta, i, u, False)
        d_prob = ctx.sim(beta, i, u, True)
        cb |= r_prob and not cok
        pb |= cok and not r_prob
        if ctx.I["N"] > 1:
            ccb |= ctx.comb_ok(held, i, u, kmax=1) and not cok                   # only the coalition check forbids R
            cpb |= ctx.sim(beta, i, u, False, only_single=True) and not r_prob     # only a coalition view forbids R
        got = ctx.lp(beta, i, u, cok)
        if got is not None:
            items.append(("LP", oi, u, got[1], got[0], i))
        base = beta[(i,)]
        if r_prob and cok:
            items.append(("R", oi, u, 1.0, {y: {("R", AB.val(T, u, y)): 1.0} for y in base}, i))
        if d_prob:
            cm = coarse(T, u, list(base))
            items.append(("D", oi, u, BETA, {y: {("D", cm[AB.val(T, u, y)]): 1.0} for y in base}, i))
    items.append(("X", -1, None, 0.0, {y: {("X",): 1.0} for y in beta[(i,)]}, i))
    if record:
        s = ctx.stats
        s["decisions"] += 1
        s["comb_binds"] += cb
        s["prob_binds"] += pb
        s["coal_comb_binds"] += ccb
        s["coal_prob_binds"] += cpb
    return items


def branches(ctx, beta, held, item):
    _, _, u, _, M, i = item
    base = beta[(i,)]
    outs = {o for d in M.values() for o in d}
    z = sum(base.values())
    res = []
    for o in sorted(outs, key=repr):
        p = sum(base[y] * M[y].get(o, 0.0) for y in base) / z
        if p <= 1e-15:
            continue
        nb = dict(beta)
        for c in ctx.vin(i):
            g = {y: q * M[y].get(o, 0.0) for y, q in beta[c].items() if q * M[y].get(o, 0.0) > 1e-15}
            nb[c] = g
        nh = held
        if o[0] == "R":
            nh = tuple(h | {u} if j == i else h for j, h in enumerate(held))
        res.append((p, nb, nh))
    return res


def phi(ctx, beta, held, mode):
    tot = 0.0
    for ti, (p, opts) in enumerate(zip(ctx.q, ctx.types)):
        i = ctx.I["req"][ti]
        best = 0.0
        for u in opts:
            r_prob, d_prob = ctx.sim(beta, i, u, False), ctx.sim(beta, i, u, True)
            cok = ctx.comb_ok(held, i, u)
            r = {"UNI": r_prob and cok, "PROB": r_prob, "COMB": cok}[mode]
            d = {"UNI": d_prob, "PROB": d_prob, "COMB": True}[mode]
            best = max(best, 1.0 if r else BETA if d else 0.0)
        tot += p * best
    return tot


def order_key(it):
    return (MECH_ORDER[it[0]], it[1])


def covered(ctx, held, i):
    return max((len(w & frozenset().union(*(held[j] for j in c))) / len(w) for c in ctx.vin(i) for w in ctx.W), default=0.0)


def risk(ctx, beta, held, it):
    i = it[5]
    T = ctx.T
    vs = ctx.vin(i)
    v0 = {c: AB.vmax(T, beta[c]) for c in vs}
    c0 = covered(ctx, held, i)
    ev = {c: 0.0 for c in vs}
    ec = 0.0
    for p, nb, nh in branches(ctx, beta, held, it):
        for c in vs:
            ev[c] += p * AB.vmax(T, nb[c])
        ec += p * covered(ctx, nh, i)
    rp = max(((ev[c] - v0[c]) / (1 - v0[c]) if v0[c] < 1 - 1e-12 else 0.0) for c in vs)
    rc = ec - c0
    return max(rp, rc), rp + rc


def mpc2_value(ctx, beta, held, it):
    v = it[3]
    for p, nb, nh in branches(ctx, beta, held, it):
        v += p * sum(pj * max(x[3] for x in menu(ctx, nb, nh, j)) for j, pj in enumerate(ctx.q))
    return v


def opt_value(ctx, beta, held, steps, memo):
    if steps == 0:
        return 0.0
    key = (skey(beta, held), steps)
    if key in memo:
        return memo[key]
    if len(memo) > OPT_STATE_CAP:
        raise OverflowError
    tot = 0.0
    for j, pj in enumerate(ctx.q):
        tot += pj * max(it[3] + sum(p * opt_value(ctx, nb, nh, steps - 1, memo) for p, nb, nh in branches(ctx, beta, held, it))
                        for it in menu(ctx, beta, held, j))
    memo[key] = tot
    return tot


def choose(arm, ctx, beta, held, ti, steps_left, memo):
    items = menu(ctx, beta, held, ti, record=(arm == "IMMEDIATE"))
    if arm == "IMMEDIATE":
        return min(items, key=lambda it: (-it[3], order_key(it)))
    if arm == "MINLEAK":
        serving = [it for it in items if it[3] > 0] or items
        return min(serving, key=lambda it: (*risk(ctx, beta, held, it), -it[3], order_key(it)))
    if arm.startswith("OPD"):
        mode = arm.split("_")[1]
        return min(items, key=lambda it: (-(it[3] + sum(p * phi(ctx, nb, nh, mode) for p, nb, nh in branches(ctx, beta, held, it))),
                                          order_key(it)))
    if arm == "MPC2":
        return min(items, key=lambda it: (-mpc2_value(ctx, beta, held, it), order_key(it)))
    if arm == "OPT_MENU":
        return min(items, key=lambda it: (-(it[3] + sum(p * opt_value(ctx, nb, nh, steps_left - 1, memo)
                                                         for p, nb, nh in branches(ctx, beta, held, it))), order_key(it)))
    raise ValueError(arm)


def episode(ctx, seq, arm, rng, memo):
    I, T = ctx.I, ctx.T
    x = I["x"]
    beta = {c: dict(b) for c, b in I["beta0"].items()}
    held = I["held0"]
    util = 0.0
    pviol = cviol = 0
    for t, ti in enumerate(seq):
        thr = {c: ctx.thr(beta[c]) for c in beta}
        it = choose(arm, ctx, beta, held, ti, len(seq) - t, memo)
        M, i = it[4], it[5]
        outs = list(M[x])
        o = outs[rng.choices(range(len(outs)), weights=[M[x][kk] for kk in outs])[0]]
        util += 1.0 if o[0] == "R" else BETA if o[0] == "D" else 0.0
        for c in ctx.vin(i):
            beta[c] = {y: q * M[y].get(o, 0.0) for y, q in beta[c].items() if q * M[y].get(o, 0.0) > 1e-15}
        if o[0] == "R":
            held = tuple(h | {it[2]} if j == i else h for j, h in enumerate(held))
        pviol += any(AB.vmax(T, beta[c]) - thr[c] > 1e-7 for c in beta)
        cviol += any(any(w <= frozenset().union(*(held[j] for j in c)) for w in ctx.W) for c in I["views"])
    # descriptive: the grand coalition (size N > k) is not protected; report its final V1 and witness completion
    allk = frozenset().union(*held)
    return util / len(seq), pviol, cviol, any(w <= allk for w in ctx.W)


def run(seed, N=3, k=2, arms=ARMS):
    inst = make(seed, N, k)
    if inst is None:
        return None
    T = inst["T"]
    out = {"seed": seed, "name": T.st.name, "N": N, "k": k, "req": inst["req"], "res": {},
           "view_sizes": {"/".join(map(str, c)): len(b) for c, b in inst["beta0"].items()}}
    for tau in TAUS:
        if any(AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values()):
            continue
        r, stats = {}, None
        for arm in arms:
            ctx = Ctx(inst, tau)
            memo = {}
            us, pv, cv, gc = [], 0, 0, 0
            try:
                for e in range(E):
                    srng = random.Random(f"dual/seq/{seed}/{e}")
                    seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(H)]
                    u, a, b, g = episode(ctx, seq, arm, random.Random(f"dual/out/{seed}/{e}"), memo)
                    us.append(u)
                    pv += a
                    cv += b
                    gc += g
            except OverflowError:
                r[arm] = {"skipped": "state cap"}
                continue
            r[arm] = {"utility": float(np.mean(us)), "per_episode": us, "prob_violations": pv, "comb_violations": cv,
                      "grand_coalition_witness_episodes": gc}
            if arm == "IMMEDIATE":
                stats = dict(ctx.stats)
        out["res"][str(tau)] = {"arms": r, "binding": stats}
    return out if out["res"] else None


def _run(seed):
    return run(seed)


def main(stage):
    seeds = range(300000, 300040) if stage == "dry" else range(200000, 200400)
    with Pool(8) as pool:
        rows = [r for r in pool.imap_unordered(_run, list(seeds), chunksize=1) if r]
    path = HERE / "results" / ("md_dry_raw.json.gz" if stage == "dry" else "md_raw.json.gz")
    with gzip.open(path, "wt") as h:
        json.dump(rows, h, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print(stage, len(rows))


if __name__ == "__main__":
    main(sys.argv[1])
