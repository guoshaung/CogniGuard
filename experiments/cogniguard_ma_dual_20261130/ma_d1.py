"""Deviation D1 (numerical correctness only) on top of the frozen ma.py, which is imported and NOT modified.

What changes (and nothing else):
1. LP mechanisms: probabilities < 1e-9 are set to 0; each row is then made an EXACT rational distribution
   (entries = the binary64 values as Fractions; the remainder 1 - sum is added to the row's largest entry).
2. Every menu item offered at an actual decision is CERTIFIED in exact rational arithmetic against the exact
   (rational) beliefs of every constraint state it was built for: non-negativity, rows summing to exactly 1, legal
   output support, CAIC (an R output with positive probability only if the combinatorial check passes), and
   max_s P(s | o) <= thr = max(tau, V1(pre)) for every view state and every output with positive probability.
3. Certified repair: an LP item that fails certification is re-solved once with every threshold tightened to
   max(V1(view), thr - 1e-6) inside the solver only, truncated, and certified again against the TRUE thresholds; if it still fails, it is
   removed from the menu. R/D items that fail are removed. X is always certified (and checked).
4. The executed channel is tracked with exact rational weights; the audit is exact with ZERO tolerance, over all
   worlds, all positive-probability branches (no probability floor: nodes are kept whenever the exact weight > 0),
   all views of size <= k. The frozen float audit is also recorded for comparison.
Truncation is not used as a safety argument: safety is the exact certificate + the exact audit.
Lookahead (Phi, MPC2 next menus) uses the same truncated LP but no certificate (planning only, as before).
"""

from __future__ import annotations

import gzip
import json
import random
import sys
import time
from fractions import Fraction
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_followup_20261130 import md
from experiments.cogniguard_ma_dual_20261130 import ma

HERE = Path(__file__).parent
ZERO_BELOW = 1e-9
REPAIR_MARGIN = 1e-6
H, BETA, E, TAUS = ma.H, ma.BETA, ma.E, ma.TAUS
ARMS, CONTROLS = ma.ARMS, ma.CONTROLS
ma.EPS = 0.0        # float planning tree keeps every node whose exact weight is > 0 (no probability floor)

ONE = Fraction(1)


def agg_ex(nodes, ex):
    b = {}
    for (nd, _) in nodes:
        b[nd[0]] = b.get(nd[0], Fraction(0)) + ex[nd]
    return b


def vmax_ex(T, b):
    ps = {}
    for y, p in b.items():
        s = int(T.sidx[y])
        ps[s] = ps.get(s, Fraction(0)) + p
    z = sum(ps.values())
    return max(ps.values()) / z


def exact_row(row):
    """row: {o: float}. Zero entries < 1e-9, then make an exact rational distribution."""
    kept = {o: Fraction(p) for o, p in row.items() if p >= ZERO_BELOW}
    if not kept:
        return None
    rem = ONE - sum(kept.values())
    top = max(kept, key=lambda o: (kept[o], repr(o)))
    kept[top] += rem
    if kept[top] < 0:
        return None
    return kept


class Ctx(ma.Ctx):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.tau_q = Fraction(str(self.tau))
        self.exact_of = {}
        for key in ("lp_truncated", "cert_checked", "cert_fail_lp", "lp_repaired", "dropped_lp", "dropped_R",
                    "dropped_D", "x_fail", "lp_solves_repair"):
            self.stats[key] = 0

    def lp(self, cons, base, u, allow_r, margin=0.0):
        self.stats["lp_requests"] += 1
        key = (ma.vkey(base), tuple(ma.vkey(b) for _, b in cons), u, allow_r, margin)
        if key in self.lp_cache:
            return self.lp_cache[key]
        self.stats["lp_solves" if margin == 0 else "lp_solves_repair"] += 1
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
            c[j] = -(base[y] / z) * ma.U(o)
        A_eq = []
        for y in xs:
            r = np.zeros(n)
            for o in outs:
                r[idx[(y, o)]] = 1
            A_eq.append(r)
        A_ub, seen = [], set()
        for _, b in cons:
            kb = ma.vkey(b)
            if kb in seen:
                continue
            seen.add(kb)
            thr = max(AB.vmax(T, b), self.thr(b) - margin)   # never below the view's own prior V1 (else infeasible)
            for o in outs:
                for s in sorted({int(T.sidx[y]) for y in b}):
                    r = np.zeros(n)
                    for y in b:
                        r[idx[(y, o)]] = b[y] * ((1 if T.sidx[y] == s else 0) - thr)
                    A_ub.append(r)
        self.stats["lp_rows"] += len(A_ub)
        res = linprog(c, A_ub=np.array(A_ub), b_ub=np.zeros(len(A_ub)), A_eq=np.array(A_eq), b_eq=np.ones(len(xs)),
                      bounds=bounds, method="highs")
        out = None
        if res.status == 0:
            raw = {y: {o: max(0.0, float(res.x[idx[(y, o)]])) for o in outs} for y in xs}
            Mx = {}
            trunc = False
            for y in xs:
                trunc |= any(0 < p < ZERO_BELOW for p in raw[y].values())
                row = exact_row(raw[y])
                if row is None:
                    Mx = None
                    break
                Mx[y] = row
            if Mx is not None:
                self.stats["lp_truncated"] += trunc
                Mf = {y: {o: float(p) for o, p in Mx[y].items()} for y in xs}
                val = sum(base[y] / z * sum(p * ma.U(o) for o, p in Mf[y].items()) for y in xs)
                self.exact_of[id(Mf)] = Mx
                out = (Mf, val)
        self.lp_cache[key] = out
        return out


def det_exact(M):
    return {y: {o: Fraction(p) for o, p in d.items()} for y, d in M.items()}


def certify(ctx, item, cons_ex, cok, base_worlds, u):
    """Exact certificate of one menu item. Returns None if certified, else the failed condition."""
    T = ctx.T
    name, _, _, _, Mf, _ = item[:6]
    Mx = ctx.exact_of.get(id(Mf)) if name == "LP" else det_exact(Mf)
    if Mx is None:
        return "no exact channel"
    cm = AB.coarse_map(T, u, list(base_worlds)) if u is not None else None
    for y in base_worlds:
        row = Mx.get(y)
        if row is None:
            return "missing row"
        if any(p < 0 for p in row.values()):
            return "negative"
        if sum(row.values()) != ONE:
            return "row sum"
        for o, p in row.items():
            if p == 0:
                continue
            if o[0] == "R":
                if not cok or u is None or o != ("R", AB.val(T, u, y)):
                    return "illegal R / CAIC"
            elif o[0] == "D":
                if u is None or o != ("D", cm[AB.val(T, u, y)]):
                    return "illegal D"
            elif o != ("X",):
                return "illegal output"
    outs = {o for d in Mx.values() for o, p in d.items() if p > 0}
    for _, b in cons_ex:
        thr = max(ctx.tau_q, vmax_ex(T, b))
        for o in outs:
            ps, tot = {}, Fraction(0)
            for y, w in b.items():
                p = w * Mx[y].get(o, 0)
                if p:
                    s = int(T.sidx[y])
                    ps[s] = ps.get(s, Fraction(0)) + p
                    tot += p
            if tot and max(ps.values()) > thr * tot:
                return "posterior"
    return None


def groups_for(ctx, nodes, r, override_groups=None):
    if override_groups is not None:
        return override_groups
    return [(c, g) for c in ([(r,)] if "i_only" in ctx.flags else ctx.vin(r)) for g in ctx.group(nodes, c).values()]


def menu_cert(ctx, nodes, ti, ex, record=None, override_groups=None, comb_nodes=None):
    """The frozen menu (same items, same order), with D1 truncation, exact certification and certified repair."""
    T = ctx.T
    r = ctx.I["req"][ti]
    grp = groups_for(ctx, nodes, r, override_groups)
    cons = [(c, ma.agg(g)) for c, g in grp]
    cons_ex = [(c, agg_ex(g, ex)) for c, g in grp]
    items = ma.menu(ctx, nodes, ti, record=record, override=cons, comb_nodes=comb_nodes)
    base = ma.agg(nodes)
    cn = comb_nodes if comb_nodes is not None else nodes
    out = []
    for it in items:
        name, oi, u = it[0], it[1], it[2]
        cok = ctx.comb_ok(cn, r, u) if u is not None else False
        ctx.stats["cert_checked"] += 1
        why = certify(ctx, it, cons_ex, cok, list(base), u)
        if why is None:
            out.append(it)
            continue
        if name == "LP":
            ctx.stats["cert_fail_lp"] += 1
            got = ctx.lp(cons, base, u, cok, margin=REPAIR_MARGIN)
            if got is not None:
                it2 = ("LP", oi, u, got[1], got[0], r)
                if certify(ctx, it2, cons_ex, cok, list(base), u) is None:
                    ctx.stats["lp_repaired"] += 1
                    out.append(it2)
                    continue
            ctx.stats["dropped_lp"] += 1
        elif name == "X":
            ctx.stats["x_fail"] += 1           # must never happen; X is kept so that the menu is never empty
            out.append(it)
        else:
            ctx.stats["dropped_" + name] += 1
    return out


def choose(arm, ctx, nodes, ti, record, ex):
    items = menu_cert(ctx, nodes, ti, ex, record=record if arm == "IMMEDIATE" else None)
    if arm in ("IMMEDIATE", "I_ONLY_IMM", "NO_COMB_IMM"):
        return min(items, key=lambda it: (-it[3], ma.order_key(it)))
    if arm == "MINLEAK":
        serving = [it for it in items if it[3] > 0] or items
        return min(serving, key=lambda it: (*ma.risk(ctx, nodes, it), -it[3], ma.order_key(it)))
    if arm.startswith("OPD"):
        mode = arm.split("_")[1]
        return min(items, key=lambda it: (-(it[3] + sum(p * ma.phi(ctx, nn, mode) for p, nn in ma.extend(nodes, it))),
                                          ma.order_key(it)))
    if arm == "MPC2":
        return min(items, key=lambda it: (-ma.mpc2_value(ctx, nodes, it), ma.order_key(it)))
    raise ValueError(arm)


def exact_of_item(ctx, it):
    return ctx.exact_of[id(it[4])] if it[0] == "LP" else det_exact(it[4])


def apply(ctx, nodes, ex, it, new, nex):
    Mx = exact_of_item(ctx, it)
    for (y, hist), w in nodes:
        for o, p in Mx[y].items():
            if p > 0:
                nd = (y, hist + ((it[2], o),))
                new.append((nd, w * float(p)))
                nex[nd] = ex[(y, hist)] * p


def build(ctx, arm, x):
    T = ctx.T
    tree = [((y, ()), float(T.prior[y])) for y in ctx.Y]
    ex = {(y, ()): Fraction(float(T.prior[y])) for y in ctx.Y}
    trees, exs, decisions, hidden = [tree], [ex], [], []
    for t, ti in enumerate(ctx.seq):
        i = ctx.reqs[t]
        dec, new, nex = {}, [], {}
        for ki, G in ctx.group(tree, (i,)).items():
            true_set = any(nd[0] == x for nd, _ in G)
            hidden.append({"t": t, "true": true_set,
                           "h": {"/".join(map(str, c)): len(ctx.group(G, c)) for c in ctx.vin(i) if len(c) > 1}})
            t0 = time.perf_counter()
            if arm == "MD_IMM":
                pairs = [c for c in ctx.vin(i) if len(c) > 1]
                cg = {c: ctx.group(G, c) for c in pairs}
                sub = {}
                for nd, w in G:
                    sub.setdefault(tuple(ctx.key(c, nd) for c in pairs), []).append((nd, w))
                its = {}
                for sk, S in sub.items():
                    ov = [((i,), G)] + [(c, cg[c][sk[n]]) for n, c in enumerate(pairs)]
                    items = menu_cert(ctx, G, ti, ex, override_groups=ov, comb_nodes=S)
                    its[sk] = min(items, key=lambda it: (-it[3], ma.order_key(it)))
                    apply(ctx, S, ex, its[sk], new, nex)
                dec[ki] = its
            else:
                it = choose(arm, ctx, G, ti, true_set, ex)
                dec[ki] = it
                apply(ctx, G, ex, it, new, nex)
            ctx.stats.setdefault("decide_ms", 0.0)
            ctx.stats["decide_ms"] += (time.perf_counter() - t0) * 1e3
            ctx.stats.setdefault("n_decisions_all", 0)
            ctx.stats["n_decisions_all"] += 1
        tree, ex = new, nex
        trees.append(tree)
        exs.append(ex)
        decisions.append(dec)
    return trees, exs, decisions, hidden


def audit_exact(ctx, trees, exs, x):
    """Exact, zero-tolerance audit of the executed channel: every view, every step it observes, every positive-
    probability branch, every world. thr = max(tau, V1(pre-step belief)) computed exactly."""
    T, tau = ctx.T, ctx.tau_q
    res = {}
    init = {}
    for c in ctx.views:
        g0 = ctx.group(trees[0], c)
        init[c] = {kk[0]: vmax_ex(T, agg_ex(g, exs[0])) for kk, g in g0.items()}
        v1 = init[c]
        res["/".join(map(str, c))] = {"branches": 0, "viol": 0, "max_excess": -1.0, "p_viol_true": 0.0,
                                      "init_cells": len(v1), "init_above_tau": sum(v > tau for v in v1.values()),
                                      "true_init_above_tau": bool(v1[ctx.cell[c][x]] > tau),
                                      "fixed_tau_breaches": 0, "max_over_initial": -1.0, "min_branch_mass": 1.0}
    total = sum(exs[0].values())
    for t in range(len(ctx.seq)):
        i = ctx.reqs[t]
        pre, post = trees[t], trees[t + 1]
        ztrue = sum(p for (y, _), p in exs[t + 1].items() if y == x)
        for c in ctx.vin(i):
            r = res["/".join(map(str, c))]
            gp = {kk: agg_ex(g, exs[t]) for kk, g in ctx.group(pre, c).items()}
            for kk, g in ctx.group(post, c).items():
                b = agg_ex(g, exs[t + 1])
                prek = (kk[0], kk[1][:-1])
                thr = max(tau, vmax_ex(T, gp[prek]))
                v = vmax_ex(T, b)
                r["branches"] += 1
                r["min_branch_mass"] = min(r["min_branch_mass"], float(sum(b.values()) / total))
                ex_ = v - thr
                r["max_excess"] = max(r["max_excess"], float(ex_))
                if ex_ > 0:
                    r["viol"] += 1
                    r["p_viol_true"] += float(sum(exs[t + 1][nd] for nd, _ in g if nd[0] == x) / ztrue)
                v0 = init[c][kk[0]]
                if v0 <= tau and v > tau:
                    r["fixed_tau_breaches"] += 1
                r["max_over_initial"] = max(r["max_over_initial"], float(v - max(tau, v0)))
    comb = {"nodes": 0, "viol": 0, "p_viol_true": 0.0}
    final, fex = trees[-1], exs[-1]
    ztrue = sum(p for (y, _), p in fex.items() if y == x)
    for nd, _ in final:
        comb["nodes"] += 1
        if any(any(wt <= ctx.holdings(nd, c) for wt in ctx.W) for c in ctx.views):
            comb["viol"] += 1
            if nd[0] == x:
                comb["p_viol_true"] += float(fex[nd] / ztrue)
    return res, comb


def true_utility_exact(ctx, exs, x):
    tot = Fraction(0)
    for t in range(len(ctx.seq)):
        z = sum(p for (y, _), p in exs[t + 1].items() if y == x)
        tot += sum(p * Fraction(ma.U(nd[1][-1][1])) for nd, p in exs[t + 1].items() if nd[0] == x) / z
    return float(tot / len(ctx.seq))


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
                trees, exs, decisions, hidden = build(ctx, arm, x)
                aud, comb = audit_exact(ctx, trees, exs, x)
                faud, _ = ma.audit(ctx, trees, x)
                per.append({"u_exact": true_utility_exact(ctx, exs, x), "audit": aud, "comb": comb,
                            "float_audit_viol": sum(v["viol"] for v in faud.values()),
                            "hidden": hidden, "tree_nodes": [len(tr) for tr in trees]})
            st = dict(ctx.stats)
            st.pop("hidden", None)
            st["wall_ms"] = (time.perf_counter() - t0) * 1e3
            r[arm] = {"utility": float(np.mean([p["u_exact"] for p in per])), "per_episode": per, "stats": st}
        out["res"][str(tau)] = r
    return out if out["res"] else None


def _run(seed):
    try:
        return run(seed)
    except Exception as e:
        import traceback
        return {"seed": seed, "error": repr(e), "tb": traceback.format_exc()}


def main(stage):
    seeds = {"dry": range(300000, 300020), "main": range(200000, 200400)}[stage]
    with Pool(8) as pool:
        rows = [r for r in pool.imap_unordered(_run, list(seeds), chunksize=1) if r]
    path = HERE / "results" / f"ma_d1_{stage}_raw.json.gz"
    with gzip.open(path, "wt") as h:
        json.dump(rows, h, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print(stage, len(rows), "errors", sum("error" in r for r in rows))


if __name__ == "__main__":
    main(sys.argv[1])
