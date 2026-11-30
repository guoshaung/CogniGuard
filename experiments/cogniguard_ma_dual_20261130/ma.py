"""Multi-principal dual-semantics experiment with an EXACT global history tree (N principals, coalition bound k).

Model
-----
- Worlds Y = all worlds of the structure with positive prior (not only the true world's cells).
- A global node is (y, hist), hist = ((u_1, o_1), ..., (u_t, o_t)); its weight is prior(y) * prod_s M_s(o_s | y).
  The task sequence (and hence who is served at each step) is public.
- Observation of a view c (|c| <= k): key_c(node) = (cell of OR_{m in c} K0_m containing y,
  the entries hist[s] with req_s in c). Every view observes only its own members' outputs.
- Requester i at step t decides from its OWN information: all nodes with the same key_(i,) form one information set
  G and receive the same menu item (same mechanism). Inside G the menu is built with constraints for
      every view c containing i and EVERY hidden state of c compatible with G (= groups of G by key_c),
  thresholds thr = max(tau, V1(that hidden state's belief)); comb check over every node of G (holdings are part of
  the hidden state). Because the decision is a function of key_(i,) only, it is also a function of the observation of
  every coalition containing i (they observe at least what i observes).
- Planning lookahead (OPD Phi, MPC2 next menus, MINLEAK risk) is evaluated on the requester's own posterior
  knowledge state K_o = {nodes of G extended by output o}; it is therefore also a function of i's information
  (it is a planning approximation for future requesters r != i; safety does not depend on it).
- The actual joint channel is the union of all decisions at all information sets; `audit` checks every view at every
  positive-probability observation branch of this channel, for every world.

Arms (same menu function, same information, same constraints): IMMEDIATE, MINLEAK, OPD_UNI, OPD_COMB, OPD_PROB, MPC2.
Negative/positive controls (audit only): MD_IMM (md.py logic: per-true-hidden-state LP, stitched), I_ONLY_IMM (no
coalition probabilistic constraints), NO_COMB_IMM (no combinatorial constraint).
With N = 1, k = 1 every arm reduces to the frozen dual-semantics experiment (regression test).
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
from experiments.cogniguard_dual_followup_20261130 import md

HERE = Path(__file__).parent
H, BETA, E, TAUS = md.H, md.BETA, md.E, md.TAUS
MECH_ORDER = md.MECH_ORDER
ARMS = ("IMMEDIATE", "MINLEAK", "OPD_UNI", "OPD_COMB", "OPD_PROB", "MPC2")
CONTROLS = ("MD_IMM", "I_ONLY_IMM", "NO_COMB_IMM")
EPS = 1e-15


def U(o):
    return 1.0 if o[0] == "R" else BETA if o[0] == "D" else 0.0


def vkey(b):
    return tuple(sorted((y, round(p, 12)) for y, p in b.items()))


def agg(nodes):
    b = {}
    for (y, _), w in nodes:
        b[y] = b.get(y, 0.0) + w
    return b


class Ctx:
    def __init__(self, inst, tau, seq, flags=()):
        self.I, self.tau, self.seq = inst, tau, seq
        self.T, self.W, self.types, self.q = inst["T"], inst["W"], inst["types"], inst["q"]
        self.k, self.N = inst["k"], inst["N"]
        self.views = inst["views"]
        self.reqs = [inst["req"][ti] for ti in seq]
        T = self.T
        self.Y = [y for y in range(len(T.prior)) if T.prior[y] > 0]
        self.cell = {}
        for c in self.views:
            km = 0
            for m in c:
                km |= inst["K0"][m]
            self.cell[c] = {y: int(T.gid[km, y]) for y in self.Y}
        self.flags = set(flags)
        self.lp_cache, self.sim_cache = {}, {}
        self.stats = {"decisions": 0, "lp_solves": 0, "lp_requests": 0, "lp_rows": 0, "sim_evals": 0,
                      "comb_binds": 0, "prob_binds": 0, "coal_comb_binds": 0, "coal_prob_binds": 0,
                      "hidden": [], "decisions_true": 0, "comb_binds_true": 0, "prob_binds_true": 0,
                      "coal_comb_binds_true": 0, "coal_prob_binds_true": 0}

    def reset_seq(self, seq):
        self.seq = seq
        self.reqs = [self.I["req"][ti] for ti in seq]

    # ---------------------------------------------------------------- observation keys
    def key(self, c, node):
        y, hist = node
        return (self.cell[c][y], tuple((s, e) for s, e in enumerate(hist) if self.reqs[s] in c))

    def group(self, nodes, c):
        g = {}
        for nd, w in nodes:
            g.setdefault(self.key(c, nd), []).append((nd, w))
        return g

    def vin(self, r):
        return [c for c in self.views if r in c]

    def thr(self, b):
        return max(self.tau, AB.vmax(self.T, b))

    def holdings(self, node, c):
        _, hist = node
        h = set()
        for m in c:
            h |= self.I["held0"][m]
        for s, (u, o) in enumerate(hist):
            if o[0] == "R" and self.reqs[s] in c:
                h.add(u)
        return h

    def comb_ok(self, nodes, r, u, kmax=None):
        if "no_comb" in self.flags:
            return True
        kmax = kmax or self.k
        for nd, _ in nodes:
            for c in self.vin(r):
                if len(c) <= kmax:
                    hc = self.holdings(nd, c) | {u}
                    if any(w <= hc for w in self.W):
                        return False
        return True

    # ---------------------------------------------------------------- constraint sets
    def constraint_beliefs(self, nodes, r, only_single=False, override=None):
        """[(view, belief)] for every view c ∋ r and every hidden state of c inside `nodes`."""
        if override is not None:
            return override
        out = []
        for c in ([(r,)] if only_single or "i_only" in self.flags else self.vin(r)):
            for grp in self.group(nodes, c).values():
                out.append((c, agg(grp)))
        return out

    def sim(self, cons, base, u, deg):
        key = (tuple(vkey(b) for _, b in cons), u, deg)
        if key not in self.sim_cache:
            self.stats["sim_evals"] += 1
            cm = AB.coarse_map(self.T, u, list(base))
            self.sim_cache[key] = all(md.sim_ok_view(self.T, b, u, cm, self.thr(b), deg) for _, b in cons)
        return self.sim_cache[key]

    def lp(self, cons, base, u, allow_r):
        self.stats["lp_requests"] += 1
        key = (vkey(base), tuple(vkey(b) for _, b in cons), u, allow_r)
        if key in self.lp_cache:
            return self.lp_cache[key]
        self.stats["lp_solves"] += 1
        T = self.T
        xs = list(base)
        cm = AB.coarse_map(T, u, xs)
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
            c[j] = -(base[y] / z) * U(o)
        A_eq = []
        for y in xs:
            r = np.zeros(n)
            for o in outs:
                r[idx[(y, o)]] = 1
            A_eq.append(r)
        A_ub = []
        seen = set()
        for _, b in cons:
            kb = vkey(b)
            if kb in seen:                       # identical belief => identical rows
                continue
            seen.add(kb)
            thr = self.thr(b)
            for o in outs:
                for s in sorted({int(T.sidx[y]) for y in b}):
                    r = np.zeros(n)
                    for y in b:
                        r[idx[(y, o)]] = b[y] * ((1 if T.sidx[y] == s else 0) - thr)
                    A_ub.append(r)
        self.stats["lp_rows"] += len(A_ub)
        res = linprog(c, A_ub=np.array(A_ub), b_ub=np.zeros(len(A_ub)), A_eq=np.array(A_eq), b_eq=np.ones(len(xs)),
                      bounds=bounds, method="highs")
        out = None if res.status != 0 else ({y: {o: max(0.0, res.x[idx[(y, o)]]) for o in outs} for y in xs}, -res.fun)
        self.lp_cache[key] = out
        return out


# -------------------------------------------------------------------- menu (identical for every arm)

def menu(ctx, nodes, ti, record=None, override=None, comb_nodes=None):
    """Menu for task type ti served to r = req[ti], built only from `nodes` (an information set or a lookahead
    knowledge state). override: explicit constraint list (MD control). Items: (name, oi, u, value, M, r)."""
    T = ctx.T
    r = ctx.I["req"][ti]
    base = agg(nodes)
    cons = ctx.constraint_beliefs(nodes, r, override=override)
    cn = comb_nodes if comb_nodes is not None else nodes
    items = []
    cb = pb = ccb = cpb = False
    for oi, u in enumerate(ctx.types[ti]):
        cok = ctx.comb_ok(cn, r, u)
        r_prob = ctx.sim(cons, base, u, False)
        d_prob = ctx.sim(cons, base, u, True)
        if record is not None:
            cb |= r_prob and not cok
            pb |= cok and not r_prob
            if ctx.N > 1:
                ccb |= ctx.comb_ok(cn, r, u, kmax=1) and not cok
                own = [(c, b) for c, b in cons if c == (r,)]
                cpb |= ctx.sim(own, base, u, False) and not r_prob
        got = ctx.lp(cons, base, u, cok)
        if got is not None:
            items.append(("LP", oi, u, got[1], got[0], r))
        if r_prob and cok:
            items.append(("R", oi, u, 1.0, {y: {("R", AB.val(T, u, y)): 1.0} for y in base}, r))
        if d_prob:
            cm = AB.coarse_map(T, u, list(base))
            items.append(("D", oi, u, BETA, {y: {("D", cm[AB.val(T, u, y)]): 1.0} for y in base}, r))
    items.append(("X", -1, None, 0.0, {y: {("X",): 1.0} for y in base}, r))
    if record is not None:
        s = ctx.stats
        for suf in (("", "_true") if record else ("",)):     # "" = all information sets; "_true" = reachable under x
            s["decisions" + suf] += 1
            s["comb_binds" + suf] += cb
            s["prob_binds" + suf] += pb
            s["coal_comb_binds" + suf] += ccb
            s["coal_prob_binds" + suf] += cpb
    return items


def extend(nodes, item):
    """[(p, nodes')] over outputs (sorted by repr), nodes' = nodes extended by (u, o)."""
    _, _, u, _, M, _ = item
    outs = {o for d in M.values() for o in d}
    z = sum(w for _, w in nodes)
    res = []
    for o in sorted(outs, key=repr):
        nn = []
        for (y, hist), w in nodes:
            p = w * M[y].get(o, 0.0)
            if p > EPS:
                nn.append(((y, hist + ((u, o),)), p))
        if nn:
            res.append((sum(w for _, w in nn) / z, nn))
    return res


def phi(ctx, nodes, mode):
    tot = 0.0
    base = agg(nodes)
    for ti, (p, opts) in enumerate(zip(ctx.q, ctx.types)):
        r = ctx.I["req"][ti]
        cons = ctx.constraint_beliefs(nodes, r)
        best = 0.0
        for u in opts:
            r_prob, d_prob = ctx.sim(cons, base, u, False), ctx.sim(cons, base, u, True)
            cok = ctx.comb_ok(nodes, r, u)
            rr = {"UNI": r_prob and cok, "PROB": r_prob, "COMB": cok}[mode]
            d = {"UNI": d_prob, "PROB": d_prob, "COMB": True}[mode]
            best = max(best, 1.0 if rr else BETA if d else 0.0)
        tot += p * best
    return tot


def order_key(it):
    return (MECH_ORDER[it[0]], it[1])


def covered(ctx, nodes, r):
    z = sum(w for _, w in nodes)
    bests = [max((len(wt & ctx.holdings(nd, c)) / len(wt) for c in ctx.vin(r) for wt in ctx.W), default=0.0)
             for nd, _ in nodes]
    if len(set(bests)) == 1:                 # deterministic holdings: exact value (no floating re-weighting)
        return bests[0]
    return sum(w / z * b for (_, w), b in zip(nodes, bests))


def risk(ctx, nodes, it):
    r = it[5]
    T = ctx.T
    z = sum(w for _, w in nodes)
    vs = ctx.vin(r)
    v0, ev = {}, {c: 0.0 for c in vs}
    for c in vs:
        v0[c] = sum(sum(w for _, w in g) / z * AB.vmax(T, agg(g)) for g in ctx.group(nodes, c).values())
    c0 = covered(ctx, nodes, r)
    ec = 0.0
    for p, nn in extend(nodes, it):
        for c in vs:
            zz = sum(w for _, w in nn)
            ev[c] += p * sum(sum(w for _, w in g) / zz * AB.vmax(T, agg(g)) for g in ctx.group(nn, c).values())
        ec += p * covered(ctx, nn, r)
    rp = max(((ev[c] - v0[c]) / (1 - v0[c]) if v0[c] < 1 - 1e-12 else 0.0) for c in vs)
    rc = ec - c0
    return max(rp, rc), rp + rc


def mpc2_value(ctx, nodes, it):
    v = it[3]
    for p, nn in extend(nodes, it):
        v += p * sum(pj * max(x[3] for x in menu(ctx, nn, j)) for j, pj in enumerate(ctx.q))
    return v


def choose(arm, ctx, nodes, ti, record):
    items = menu(ctx, nodes, ti, record=record if arm in ("IMMEDIATE",) else None)
    if arm in ("IMMEDIATE", "I_ONLY_IMM", "NO_COMB_IMM"):
        return min(items, key=lambda it: (-it[3], order_key(it)))
    if arm == "MINLEAK":
        serving = [it for it in items if it[3] > 0] or items
        return min(serving, key=lambda it: (*risk(ctx, nodes, it), -it[3], order_key(it)))
    if arm.startswith("OPD"):
        mode = arm.split("_")[1]
        return min(items, key=lambda it: (-(it[3] + sum(p * phi(ctx, nn, mode) for p, nn in extend(nodes, it))),
                                          order_key(it)))
    if arm == "MPC2":
        return min(items, key=lambda it: (-mpc2_value(ctx, nodes, it), order_key(it)))
    raise ValueError(arm)


# -------------------------------------------------------------------- one sequence: build the whole channel

def build(ctx, arm, x):
    """Returns trees[t] (list of (node, w)) for t = 0..H, and decisions[t] = {key_i: item}."""
    T = ctx.T
    tree = [((y, ()), float(T.prior[y])) for y in ctx.Y]
    trees, decisions, hidden = [tree], [], []
    for t, ti in enumerate(ctx.seq):
        i = ctx.reqs[t]
        dec, new = {}, []
        for ki, G in ctx.group(tree, (i,)).items():
            true_set = any(nd[0] == x for nd, _ in G)
            hs = {"/".join(map(str, c)): len(ctx.group(G, c)) for c in ctx.vin(i) if len(c) > 1}
            hidden.append({"t": t, "true": true_set, "h": hs})
            t0 = time.perf_counter()
            if arm == "MD_IMM":
                # md.py logic: one LP per joint TRUE hidden state of the coalitions containing i, stitched
                pairs = [c for c in ctx.vin(i) if len(c) > 1]
                cg = {c: ctx.group(G, c) for c in pairs}
                sub = {}
                for nd, w in G:
                    sub.setdefault(tuple(ctx.key(c, nd) for c in pairs), []).append((nd, w))
                its = {}
                for sk, S in sub.items():
                    ov = [((i,), agg(G))] + [(c, agg(cg[c][sk[n]])) for n, c in enumerate(pairs)]
                    items = menu(ctx, G, ti, override=ov, comb_nodes=S)
                    its[sk] = min(items, key=lambda it: (-it[3], order_key(it)))
                    for p, nn in extend(S, its[sk]):
                        new.extend(nn)
                dec[ki] = its
            else:
                it = choose(arm, ctx, G, ti, record=true_set)
                dec[ki] = it
                for p, nn in extend(G, it):
                    new.extend(nn)
            ctx.stats["decisions"] += 0
            ctx.stats.setdefault("decide_ms", 0.0)
            ctx.stats["decide_ms"] += (time.perf_counter() - t0) * 1e3
            ctx.stats.setdefault("n_decisions_all", 0)
            ctx.stats["n_decisions_all"] += 1
        tree = new
        trees.append(tree)
        decisions.append(dec)
    return trees, decisions, hidden


def audit(ctx, trees, x):
    """Every view c (|c| <= k), every step it observes, every positive-probability observation branch, every world.
    Returns per-view stats. Thresholds: thr = max(tau, V1(pre-step belief of that branch))."""
    T, tau = ctx.T, ctx.tau
    res = {}
    init = {}
    for c in ctx.views:
        g0 = ctx.group(trees[0], c)
        v1 = {kk[0]: AB.vmax(T, agg(g)) for kk, g in g0.items()}
        init[c] = v1
        true_key = ctx.key(c, (x, ()))
        res["/".join(map(str, c))] = {"branches": 0, "viol": 0, "max_excess": 0.0, "p_viol_true": 0.0,
                                      "init_cells": len(v1), "init_above_tau": sum(v > tau + 1e-9 for v in v1.values()),
                                      "true_init_above_tau": bool(v1[true_key[0]] > tau + 1e-9),
                                      "fixed_tau_breaches": 0, "max_over_initial": -1.0}
    for t in range(len(ctx.seq)):
        i = ctx.reqs[t]
        pre, post = trees[t], trees[t + 1]
        for c in ctx.vin(i):
            r = res["/".join(map(str, c))]
            gp = {kk: agg(g) for kk, g in ctx.group(pre, c).items()}
            ztrue = sum(w for (y, _), w in post if y == x)
            for kk, g in ctx.group(post, c).items():
                b = agg(g)
                prek = (kk[0], kk[1][:-1])
                thr = ctx.thr(gp[prek])
                v = AB.vmax(T, b)
                r["branches"] += 1
                ex = v - thr
                r["max_excess"] = max(r["max_excess"], ex)
                if ex > 1e-7:
                    r["viol"] += 1
                    r["p_viol_true"] += sum(w for (y, _), w in g if y == x) / max(ztrue, 1e-300)
                v0 = init[c][kk[0]]
                if v0 <= tau + 1e-9 and v > tau + 1e-7:
                    r["fixed_tau_breaches"] += 1
                r["max_over_initial"] = max(r["max_over_initial"], v - max(tau, v0))
    comb = {"nodes": 0, "viol": 0, "p_viol_true": 0.0}
    final = trees[-1]
    ztrue = sum(w for (y, _), w in final if y == x)
    for nd, w in final:
        comb["nodes"] += 1
        bad = any(any(wt <= ctx.holdings(nd, c) for wt in ctx.W) for c in ctx.views)
        if bad:
            comb["viol"] += 1
            if nd[0] == x:
                comb["p_viol_true"] += w / ztrue
    return res, comb


def true_utility(ctx, trees, x):
    tot = 0.0
    for t in range(len(ctx.seq)):
        z = sum(w for (y, _), w in trees[t + 1] if y == x)
        tot += sum(w * U(nd[1][-1][1]) for nd, w in trees[t + 1] if nd[0] == x) / z
    return tot / len(ctx.seq)


def sampled_utility(ctx, decisions, x, rng, arm):
    """Frozen-style realised trajectory under the true world (for the N = 1 regression)."""
    node = (x, ())
    util = 0.0
    for t in range(len(ctx.seq)):
        i = ctx.reqs[t]
        it = decisions[t][ctx.key((i,), node)]
        M = it[4]
        outs = list(M[x])
        o = outs[rng.choices(range(len(outs)), weights=[M[x][kk] for kk in outs])[0]]
        util += U(o)
        node = (x, node[1] + ((it[2], o),))
    return util / len(ctx.seq)


def run(seed, N=3, k=2, arms=ARMS + CONTROLS):
    inst = md.make(seed, N, k)
    if inst is None:
        return None
    T, x = inst["T"], inst["x"]
    out = {"seed": seed, "name": T.st.name, "N": N, "k": k, "req": inst["req"], "n_worlds": int((T.prior > 0).sum()),
           "res": {}}
    for tau in TAUS:
        if any(AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values()):
            continue
        r = {}
        for arm in arms:
            flags = {"I_ONLY_IMM": ("i_only",), "NO_COMB_IMM": ("no_comb",)}.get(arm, ())
            ctx = Ctx(inst, tau, [0] * H, flags)
            per = []
            t0 = time.perf_counter()
            for e in range(E):
                srng = random.Random(f"dual/seq/{seed}/{e}")
                seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(H)]
                ctx.reset_seq(seq)
                trees, decisions, hidden = build(ctx, arm, x)
                aud, comb = audit(ctx, trees, x)
                per.append({"u_exact": true_utility(ctx, trees, x),
                            "u_sampled": sampled_utility(ctx, decisions, x, random.Random(f"dual/out/{seed}/{e}"), arm)
                            if arm != "MD_IMM" else None,
                            "audit": aud, "comb": comb,
                            "hidden": [h for h in hidden],
                            "tree_nodes": [len(tr) for tr in trees]})
            st = dict(ctx.stats)
            st.pop("hidden", None)
            st["wall_ms"] = (time.perf_counter() - t0) * 1e3
            r[arm] = {"utility": float(np.mean([p["u_exact"] for p in per])),
                      "utility_sampled": float(np.mean([p["u_sampled"] for p in per])) if arm != "MD_IMM" else None,
                      "per_episode": per, "stats": st}
        out["res"][str(tau)] = r
    return out if out["res"] else None


def _run(seed):
    try:
        return run(seed)
    except Exception as e:  # recorded, never silently dropped
        return {"seed": seed, "error": repr(e)}


def main(stage):
    seeds = {"dry": range(300000, 300020), "main": range(200000, 200400)}[stage]
    with Pool(8) as pool:
        rows = [r for r in pool.imap_unordered(_run, list(seeds), chunksize=1) if r]
    path = HERE / "results" / f"ma_{stage}_raw.json.gz"
    with gzip.open(path, "wt") as h:
        json.dump(rows, h, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print(stage, len(rows), "errors", sum("error" in r for r in rows))


if __name__ == "__main__":
    main(sys.argv[1])
