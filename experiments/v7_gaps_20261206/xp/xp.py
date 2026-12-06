"""X-P: privacy-side external comparison on the frozen multi-principal finite-world model (PREREG_XP.md).

Instances, sequences, the audit and the utility are the frozen ones (md.make, the E-K1 seeds, ma_d1.audit_exact on the
full view family |c| <= N, i.e. every view is audited).  The only new code is one decision rule per comparison method;
every rule decides from the requester's own information set (plus, for a shared ledger, the governor's ledger state),
and the executed channel is tracked with exact rational weights exactly as in ma_d1.build.

Groups
  CG_IMM / CG_OPD  frozen dual-semantics controller (ma_d1.build, IMMEDIATE / OPD_UNI) protecting every view (k = N).
  SA               simulatable auditing (Kenthapadi, Mishra & Nissim 2005), single-user: answer exactly (R) iff the
                   answer would be safe for EVERY world consistent with the requester's own knowledge (own posterior
                   max_s P(s) <= max(tau, V1) and no witness completed by the requester's own holdings), else deny (X).
  STATELESS        per-turn guard: the same test, but on the requester's INITIAL knowledge only (no history, holdings =
                   initial holdings + this unit); R or X.
  OCELOT_ME_P/S    additive min-entropy leakage budget B (bits) per principal (P) or one shared budget (S); for each
                   option the best output among R, D, X whose leakage (Smith 2009, on the requester's current belief)
                   fits the remaining budget; no witness check (not part of the method).
  DP_RR            per-principal total epsilon, split evenly over that principal's requests (public sequence);
                   k-ary randomized response over the unit's full value domain; output ("N", v), utility 1 iff v is
                   the true value.
"""
from __future__ import annotations

import gzip
import json
import math
import random
import sys
import time
from fractions import Fraction
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from experiments.cogniguard_cgc4 import ab_exp as AB  # noqa: E402
from experiments.cogniguard_dual_followup_20261130 import md  # noqa: E402
from experiments.cogniguard_ma_dual_20261130 import ma, ma_d1  # noqa: E402

HERE = Path(__file__).parent
SEEDS = {"dev": range(400000, 400020), "main": range(410000, 410400)}     # = E-K1 seeds (joint-protection run)
B_GRID = (0.0, 0.05, 0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0)   # bits
EPS_GRID = (0.1, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0)
DP_DEN = 10 ** 6            # e^eps_q is replaced by a rational within 1e-6 (the executed mechanism; its true eps is logged)
ONE = Fraction(1)
TOL = 1e-12                 # float audit tolerance (DP_RR only)
BETA = Fraction(str(md.BETA))


def groups():
    g = [("CG_IMM", None), ("CG_OPD", None), ("SA", None), ("STATELESS", None)]
    g += [(f"OCELOT_ME_P", b) for b in B_GRID] + [(f"OCELOT_ME_S", b) for b in B_GRID]
    g += [("DP_RR", e) for e in EPS_GRID]
    return g


def gname(g, p):
    return g if p is None else f"{g}@{p}"


# ------------------------------------------------------------------ helpers on the requester's belief
def s_of(T, y):
    return int(T.sidx[y])


def vuln(T, b):
    """Min-entropy vulnerability max_s P(s) of a belief {y: w} (floats, normalised inside)."""
    ps = {}
    for y, w in b.items():
        ps[s_of(T, y)] = ps.get(s_of(T, y), 0.0) + w
    return max(ps.values()) / sum(ps.values())


def leak_bits(T, b, key):
    """Min-entropy leakage (Smith 2009) of the deterministic channel y -> key(y) under prior b, in bits."""
    z = sum(b.values())
    joint = {}
    for y, w in b.items():
        d = joint.setdefault(key(y), {})
        d[s_of(T, y)] = d.get(s_of(T, y), 0.0) + w
    post = sum(max(d.values()) for d in joint.values()) / z
    return max(0.0, math.log2(post / vuln(T, b)))


def witness_free(W, held):
    return not any(w <= held for w in W)


# ------------------------------------------------------------------ decision rules (return an exact channel)
def det_channel(G, f):
    """Deterministic channel: {y: {f(y): 1}} over the worlds in G."""
    return {nd[0]: {f(nd[0]): ONE} for nd, _ in G}


class Runner:
    def __init__(self, inst, tau, seq):
        self.inst, self.tau = inst, tau
        self.ctx = ma_d1.Ctx(inst, tau, list(seq))            # all views |c| <= N: used for sims and the audit
        self.T, self.W = inst["T"], inst["W"]
        self.reqs = [inst["req"][ti] for ti in seq]
        self.n_req = {i: self.reqs.count(i) for i in range(inst["N"])}
        self.Yall = self.ctx.Y
        self.stats = {"decisions": 0, "R": 0, "D": 0, "X": 0, "N": 0, "eps_true_max": 0.0}

    # own-view simulatable test of releasing u (R) / degrading u (D) under belief b, threshold max(tau, V1(b))
    def sim1(self, b, u, deg):
        cm = AB.coarse_map(self.T, u, list(b))
        return md.sim_ok_view(self.T, b, u, cm, max(self.tau, AB.vmax(self.T, b)), deg)

    def own_holdings(self, nd, i):
        return self.ctx.holdings(nd, (i,))

    def decide(self, g, p, G, ti, i, aux):
        """Returns (u, exact channel {y: {o: Fraction}}, charge in bits or None)."""
        T = self.T
        opts = self.inst["types"][ti]
        b = ma.agg(G)
        if g == "SA":
            for u in opts:
                if self.sim1(b, u, False) and all(witness_free(self.W, self.own_holdings(nd, i) | {u}) for nd, _ in G):
                    return u, det_channel(G, lambda y, u=u: ("R", AB.val(T, u, y))), None
            return None, det_channel(G, lambda y: ("X",)), None
        if g == "STATELESS":
            y0 = G[0][0][0]
            cell = self.ctx.cell[(i,)][y0]
            b0 = {y: float(T.prior[y]) for y in self.Yall if self.ctx.cell[(i,)][y] == cell}
            for u in opts:
                if self.sim1(b0, u, False) and witness_free(self.W, self.inst["held0"][i] | {u}):
                    return u, det_channel(G, lambda y, u=u: ("R", AB.val(T, u, y))), None
            return None, det_channel(G, lambda y: ("X",)), None
        if g.startswith("OCELOT_ME"):
            spent = aux[i] if g.endswith("_P") else sum(aux)
            best = None
            for u in opts:
                cm = AB.coarse_map(T, u, list(b))
                for name, util, key in (("R", 1.0, lambda y, u=u: AB.val(T, u, y)),
                                        ("D", md.BETA, lambda y, u=u, cm=cm: cm[AB.val(T, u, y)])):
                    L = leak_bits(T, b, key)
                    if spent + L <= p + 1e-12 and (best is None or util > best[0]):
                        best = (util, u, name, L, cm)
            if best is None:
                return None, det_channel(G, lambda y: ("X",)), 0.0
            _, u, name, L, cm = best
            if name == "R":
                return u, det_channel(G, lambda y: ("R", AB.val(T, u, y))), L
            return u, det_channel(G, lambda y: ("D", cm[AB.val(T, u, y)])), L
        if g == "DP_RR":
            # data-independent choice: the option with the smallest full value domain (ties: listed order)
            doms = [(len({AB.val(T, u, y) for y in self.Yall}), k, u) for k, u in enumerate(opts)]
            _, _, u = min(doms)
            dom = sorted({AB.val(T, u, y) for y in self.Yall}, key=repr)
            eq = p / self.n_req[i]
            if len(dom) == 1:
                return u, det_channel(G, lambda y: ("N", dom[0])), None
            ee = Fraction(math.exp(eq)).limit_denominator(DP_DEN)
            self.stats["eps_true_max"] = max(self.stats["eps_true_max"], math.log(ee) * self.n_req[i])
            z = ee + len(dom) - 1
            ch = {}
            for nd, _ in G:
                v = AB.val(T, u, nd[0])
                ch[nd[0]] = {("N", w): (ee if w == v else ONE) / z for w in dom}
            return u, ch, None
        raise ValueError(g)

    def build(self, g, p, x):
        """Executed channel with exact weights (same tree/exs format as ma_d1.build)."""
        T, ctx = self.T, self.ctx
        tree = [((y, ()), float(T.prior[y])) for y in self.Yall]
        ex = {(y, ()): Fraction(float(T.prior[y])) for y in self.Yall}
        aux = {nd: tuple(0.0 for _ in range(self.inst["N"])) for nd, _ in tree}
        trees, exs = [tree], [ex]
        for t, ti in enumerate(ctx.seq):
            i = self.reqs[t]
            new, nex, naux = [], {}, {}
            for _, G in ctx.group(tree, (i,)).items():
                parts = {}
                for nd, w in G:                     # shared ledger: the decision may also depend on the ledger state
                    k = aux[nd] if g == "OCELOT_ME_S" else None
                    parts.setdefault(k, []).append((nd, w))
                for k, P in parts.items():
                    a = aux[P[0][0]]
                    u, ch, charge = self.decide(g, p, G if g != "OCELOT_ME_S" else G, ti, i, a)
                    self.stats["decisions"] += 1
                    for nd, w in P:
                        y, hist = nd
                        for o, pr in ch[y].items():
                            if pr > 0:
                                nn = (y, hist + ((u, o),))
                                new.append((nn, w * float(pr)))
                                nex[nn] = ex[nd] * pr
                                if charge:
                                    aa = list(aux[nd])
                                    aa[i] += charge
                                    naux[nn] = tuple(aa)
                                else:
                                    naux[nn] = aux[nd]
            tree, ex, aux = new, nex, naux
            trees.append(tree)
            exs.append(ex)
        return trees, exs


def dp_plan(inst, seq, eps):
    """DP_RR is non-adaptive: per step the unit, its value domain and the RR probabilities do not depend on history."""
    T = inst["T"]
    Y = [y for y in range(len(T.prior)) if T.prior[y] > 0]
    reqs = [inst["req"][ti] for ti in seq]
    n_req = {i: reqs.count(i) for i in range(inst["N"])}
    plan = []
    for t, ti in enumerate(seq):
        opts = inst["types"][ti]
        _, _, u = min((len({AB.val(T, u, y) for y in Y}), k, u) for k, u in enumerate(opts))
        dom = sorted({AB.val(T, u, y) for y in Y}, key=repr)
        eq = eps / n_req[reqs[t]]
        ee = float(Fraction(math.exp(eq)).limit_denominator(DP_DEN)) if len(dom) > 1 else 1.0
        plan.append({"r": reqs[t], "u": u, "dom": dom, "ee": ee})
    return Y, plan


def dp_eval(inst, tau, seq, eps, x):
    """Vectorised float64 audit of DP_RR with the predicate of ma_d1.audit_exact (every view, every step it observes,
    every observation branch, every world): violation iff max_s P(s | branch) > max(tau, V1(pre-step branch)) + TOL.
    Exact enumeration is infeasible (up to 8.4M nodes per episode); test_xp.py checks equality with audit_exact on
    small instances."""
    T = inst["T"]
    Y, plan = dp_plan(inst, seq, eps)
    prior = np.array([float(T.prior[y]) for y in Y])
    sidx = np.array([int(T.sidx[y]) for y in Y])
    nS = int(sidx.max()) + 1
    views = [c for r in range(1, inst["N"] + 1) for c in __import__("itertools").combinations(range(inst["N"]), r)]
    cellmask = {}
    for c in views:
        km = 0
        for m in c:
            km |= inst["K0"][m]
        cellmask[c] = np.array([int(T.gid[km, y]) for y in Y])
    lik = []
    for st in plan:
        vals = [AB.val(T, st["u"], y) for y in Y]
        z = st["ee"] + len(st["dom"]) - 1
        L = np.array([[(st["ee"] if v == w else 1.0) / z for w in st["dom"]] for v in vals])   # |Y| x |dom|
        lik.append(L)
    res = {}
    for c in views:
        r = {"branches": 0, "viol": 0, "viol_1e6": 0, "max_excess": -1.0}
        for cell in np.unique(cellmask[c]):
            ys = np.where(cellmask[c] == cell)[0]
            S = np.zeros((nS, len(ys)))
            S[sidx[ys], np.arange(len(ys))] = 1.0
            B = prior[ys][:, None]                             # worlds x branches
            for t, st in enumerate(plan):
                if st["r"] not in c:
                    continue
                pre = S @ B
                vpre = pre.max(0) / pre.sum(0)
                thr = np.maximum(tau, vpre)
                Bn = (B[:, :, None] * lik[t][ys][:, None, :]).reshape(len(ys), -1)
                post = S @ Bn
                v = post.max(0) / post.sum(0)
                ex = v - np.repeat(thr, len(st["dom"]))
                r["branches"] += ex.size
                r["viol"] += int((ex > TOL).sum())
                r["viol_1e6"] += int((ex > 1e-6).sum())
                r["max_excess"] = max(r["max_excess"], float(ex.max()))
                B = Bn
        res["/".join(map(str, c))] = r
    u = float(np.mean([st["ee"] / (st["ee"] + len(st["dom"]) - 1) for st in plan]))
    return res, u


def utility_exact(T, exs, x):
    """Mean per-step exact expected utility under the true world: R 1, D beta, X 0, N 1 iff correct."""
    tot = Fraction(0)
    H = len(exs) - 1
    for t in range(1, H + 1):
        z = sum(p for (y, _), p in exs[t].items() if y == x)
        s = Fraction(0)
        for (y, hist), p in exs[t].items():
            if y != x:
                continue
            u, o = hist[-1]
            if o[0] == "R":
                s += p
            elif o[0] == "D":
                s += p * BETA
            elif o[0] == "N" and o[1] == AB.val(T, u, y):
                s += p
        tot += s / z
    return float(tot / H)


def prob_by_size(aud):
    out = {}
    for view, r in aud.items():
        j = view.count("/") + 1
        o = out.setdefault(j, {"branches": 0, "viol": 0, "max_excess": -1.0})
        o["branches"] += r["branches"]
        o["viol"] += r["viol"]
        o["max_excess"] = max(o["max_excess"], r["max_excess"])
    return out


def comb_by_size(ctx, trees, x):
    final = trees[-1]
    out = {}
    for j in range(1, ctx.N + 1):
        views = [c for c in ctx.views if len(c) == j]
        out[j] = sum(1 for nd, _ in final if any(any(w <= ctx.holdings(nd, c) for w in ctx.W) for c in views))
    return out


def run(seed, N=3, only=None):
    inst = md.make(seed, N, N)
    if inst is None:
        return None
    T, x = inst["T"], inst["x"]
    out = {"seed": seed, "N": N, "name": T.st.name, "n_worlds": int((T.prior > 0).sum()), "req": inst["req"], "res": {}}
    for tau in md.TAUS:
        if any(AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values()):
            continue                                       # same eligibility rule as ma_d1.run / E-K1
        rt = {}
        for g, p in groups():
            if only and g not in only:
                continue
            per, t0, st = [], time.perf_counter(), {}
            for e in range(md.E):
                srng = random.Random(f"dual/seq/{seed}/{e}")
                seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(md.H)]
                if g == "DP_RR":
                    aud, u = dp_eval(inst, tau, seq, p, x)
                    per.append({"u": u, "prob": prob_by_size(aud), "comb": None, "tree_nodes": None,
                                "viol_1e6": sum(v["viol_1e6"] for v in aud.values())})
                    continue
                if g.startswith("CG"):
                    ctx = ma_d1.Ctx(inst, tau, seq)
                    trees, exs, _, _ = ma_d1.build(ctx, {"CG_IMM": "IMMEDIATE", "CG_OPD": "OPD_UNI"}[g], x)
                    actx = ctx
                    for kk in ("lp_solves", "decide_ms", "n_decisions_all"):
                        st[kk] = st.get(kk, 0) + ctx.stats.get(kk, 0)
                else:
                    R = Runner(inst, tau, seq)
                    trees, exs = R.build(g, p, x)
                    actx = R.ctx
                    st["decisions"] = st.get("decisions", 0) + R.stats["decisions"]
                    st["eps_true_max"] = max(st.get("eps_true_max", 0.0), R.stats["eps_true_max"])
                aud, comb = ma_d1.audit_exact(actx, trees, exs, x)
                per.append({"u": utility_exact(T, exs, x), "prob": prob_by_size(aud), "comb": comb_by_size(actx, trees, x),
                            "tree_nodes": len(trees[-1])})
            st["wall_ms"] = (time.perf_counter() - t0) * 1e3
            rt[gname(g, p)] = {"utility": float(np.mean([q["u"] for q in per])), "per_episode": per, "stats": st}
        out["res"][str(tau)] = rt
    return out if out["res"] else None


def _run(args):
    seed, N = args
    try:
        return run(seed, N)
    except Exception as e:  # recorded, never silently dropped
        import traceback
        return {"seed": seed, "N": N, "error": repr(e), "tb": traceback.format_exc()}


def main(stage, N, procs):
    t0 = time.time()
    with Pool(procs) as pool:
        rows = [r for r in pool.imap_unordered(_run, [(s, N) for s in SEEDS[stage]], chunksize=1) if r]
    path = HERE / "results" / f"xp_{stage}_N{N}_raw.json.gz"
    path.parent.mkdir(exist_ok=True)
    with gzip.open(path, "wt") as h:
        json.dump(rows, h, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print(json.dumps({"stage": stage, "N": N, "instances": len(rows), "errors": sum("error" in r for r in rows),
                      "wall_s": round(time.time() - t0, 1), "out": str(path.relative_to(ROOT))}))


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 4)
