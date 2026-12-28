"""V52: published methods re-implemented on the joint task ("依据论文重新实现"; not official implementations).

Every method is a *chooser* for the frozen v25 tree builder (`methods.build_tree(I, seq, chooser)`): called once per
request and per information set G of the requester (G = all tree nodes the requester cannot tell apart), it returns
[(subset, {world y: {output: probability}})] with outputs ("R", u, value) full, ("D", u, class) degraded, XOUT refusal.
Same instances, request order, outputs, utility (R = 1, D = beta, X = 0) and evaluation as every other arm.
None of these methods uses CogniGuard's reconstruction check, its two caps, or joint synthesis.

1. BT  belief threshold (Mardziel et al., J. Computer Security 21(4), 2013): the querier's belief about each
       protected object is tracked exactly; a request is answered only if, for EVERY possible output (i.e. every
       world the querier still considers possible), the querier's posterior vulnerability (max posterior probability)
       of every protected object stays <= its threshold; otherwise it is refused.  The decision depends only on the
       querier's information set, never on the actual secret.  Thresholds per object (assets: each registered target;
       attribute: S); a threshold below the object's initial vulnerability is raised to the initial value.  Main
       version: answer or refuse only (R of the first allowed option, in option order).  Supplementary version
       (allow_D): if no R passes, the first D that passes.  Collusion is not modelled by the method (single querier).
2. PML ε-pointwise-maximal-leakage optimal mechanism (Saeidian et al., IEEE T-IT 69(12), 2023; LP design after
       Grosse, Saeidian, Oechtering, arXiv:2310.07381), adapted: per request and information set, a linear program
       over P(output | world) maximises expected utility subject to, for every coalition view containing the
       requester (the same views CogniGuard evaluates) and every resulting cell, P(x | cell) <= e^ε P0(x) for every
       value x of the secret X with P0(x) > 0 (cumulative leakage w.r.t. the initial prior).  version 'state': X = the
       whole hidden state (original definition); version 'fav': one constraint per protected object, X = the tuple of
       registered asset values, and X = the attribute S (weaker; favours the method).  Outputs restricted to R/D/X.
3. OCB the accounting rule after arXiv:2606.12341 ("按论文公式实现的记账规则"): `run_v49.ocb_run` unchanged
       (bits mode).  For EduJoint the hidden asset `th` is the tuple of registered target values of the world.
"""
from __future__ import annotations

import math
import sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path[:0] = [str(EXP / "v29_cgc"), str(EXP / "v29_cgc" / "cgc"), str(EXP / "v25_edujoint" / "proto")]
import cgc_algo as CG  # noqa: E402
import eval_v29 as EV  # noqa: E402
import methods as V25  # noqa: E402
from km2 import init_key, km2_key  # noqa: E402  (same coalition cells as the evaluation: initial knowledge + observations)

XOUT = CG.XOUT


# ------------------------------------------------------------------------------------------------ protected objects
def objects(inst):
    """[(name, key: y -> value)]: one per registered asset target, plus the attribute S."""
    I = inst.I
    by_t = defaultdict(dict)
    for tid, v, Yv in EV._vsets(inst):
        for y in Yv:
            by_t[tid][y] = v
    out = [(f"T:{tid}", (lambda m: (lambda y: m.get(y)))(m)) for tid, m in sorted(by_t.items(), key=repr)]
    out.append(("S", lambda y: I.sec[y]))
    return out


def asset_tuple(inst):
    """y -> tuple of registered target values (the joint asset)."""
    by_t = defaultdict(dict)
    for tid, v, Yv in EV._vsets(inst):
        for y in Yv:
            by_t[tid][y] = v
    tids = sorted(by_t, key=repr)
    return lambda y: tuple(by_t[t].get(y) for t in tids)


def vuln(mass: dict, key) -> F:
    b = defaultdict(F)
    for y, w in mass.items():
        b[key(y)] += w
    z = sum(b.values())
    return max(b.values()) / z if z else F(0)


def outputs(I, ti, allow_D=True):
    """Candidate deterministic responses in decreasing utility: R of each option, then D of each option."""
    r, opts = I.types[ti]
    out = [("R", u) for u in opts]
    if allow_D:
        out += [("D", u) for u in opts]
    return out


def emit(I, kind, u, y):
    return ("R", u, I.val[u][y]) if kind == "R" else ("D", u, I.cls[u][y])


def util(I, o):
    return F(1) if o[0] == "R" else (F(I.beta) if o[0] == "D" else F(0))


# ------------------------------------------------------------------------------------------------ 1. belief threshold
def bt_chooser(inst, thr_asset, thr_attr, allow_D=False):
    I = inst.I
    objs = objects(inst)
    cache = {}

    def thresholds(r, ik):
        """Per object: max(threshold, the querier's initial vulnerability given its initial knowledge ik)."""
        if (r, ik) not in cache:
            init = {y: I.prior[y] for y in I.Y if I.prior[y] > 0 and init_key(I, (r,), y) == ik}
            cache[(r, ik)] = {name: max(F(thr_attr) if name == "S" else F(thr_asset), vuln(init, key))
                              for name, key in objs}
        return cache[(r, ik)]

    def f(G, ti, t):
        r = I.types[ti][0]
        parts = defaultdict(dict)                       # the querier's information sets incl. initial knowledge
        for nd, w in G.items():
            parts[km2_key(I, (r,), nd)][nd] = w
        out = []
        for k, S in parts.items():
            thr = thresholds(r, k[0])
            base = I.agg(S)                             # querier's belief over worlds (unnormalised)
            mech = None
            for kind, u in outputs(I, ti, allow_D):
                cells = defaultdict(dict)
                for y, w in base.items():
                    cells[emit(I, kind, u, y)][y] = w
                if all(vuln(c, key) <= thr[name] for c in cells.values() for name, key in objs):
                    mech = {y: {emit(I, kind, u, y): F(1)} for y in base}
                    break
            out.append((S, mech or {y: {XOUT: F(1)} for y in base}))
        return out
    return f


# ------------------------------------------------------------------------------------------------ 2. PML LP mechanism
def pml_chooser(inst, eps, version="fav", allow_D=True):
    import numpy as np
    from scipy.optimize import linprog
    I = inst.I
    E = math.exp(eps)
    if version == "state":
        keys = [lambda y: y]
    elif version == "fav":
        keys = [asset_tuple(inst), lambda y: I.sec[y]]
    else:
        raise ValueError(version)
    P0 = []
    for key in keys:
        d = defaultdict(F)
        for y in I.Y:
            d[key(y)] += I.prior[y]
        P0.append(d)
    views = sorted({tuple(sorted(c)) for c in list(I.views_comb) + list(I.views_prob)}, key=repr)
    p0cache = {}

    def P0c(c, ik):
        if (c, ik) not in p0cache:
            ws = [y for y in I.Y if I.prior[y] > 0 and init_key(I, c, y) == ik]
            z = sum(I.prior[y] for y in ws)
            out = []
            for key in keys:
                d = defaultdict(F)
                for y in ws:
                    d[key(y)] += I.prior[y] / z
                out.append(d)
            p0cache[(c, ik)] = out
        return p0cache[(c, ik)]

    def f(G, ti, t):
        r = I.types[ti][0]
        nodes = list(G.items())                         # [((y, hist), w)]
        cand = outputs(I, ti, allow_D) + [("X", None)]
        K = len(cand)
        n = len(nodes)
        idx = lambda i, k: i * K + k                    # noqa: E731
        c_obj = np.zeros(n * K)
        for i, ((y, _), w) in enumerate(nodes):
            for k, (kind, u) in enumerate(cand):
                c_obj[idx(i, k)] = -float(w) * (1.0 if kind == "R" else (float(I.beta) if kind == "D" else 0.0))
        A_eq = np.zeros((n, n * K))
        for i in range(n):
            A_eq[i, idx(i, 0):idx(i, 0) + K] = 1
        rows = []
        for c in views:
            if r not in c:
                continue
            sub = defaultdict(list)                     # coalition cell before this step (initial knowledge + obs)
            for i, (nd, w) in enumerate(nodes):
                sub[km2_key(I, c, nd)].append(i)
            for skey, members in sub.items():
                p0c = P0c(c, skey[0])                   # prior given the coalition's initial knowledge
                for k, (kind, u) in enumerate(cand):
                    byval = defaultdict(list)
                    for i in members:
                        y = nodes[i][0][0]
                        byval[None if kind == "X" else emit(I, kind, u, y)].append(i)
                    for cell in byval.values():
                        for key, p0 in zip(keys, p0c):
                            xs = defaultdict(list)
                            for i in cell:
                                xs[key(nodes[i][0][0])].append(i)
                            for x, ii in xs.items():
                                # P(x, cell) - e^eps P0(x) P(cell) <= 0  (linear in the mechanism)
                                row = np.zeros(n * K)
                                for i in cell:
                                    row[idx(i, k)] -= E * float(p0[x]) * float(nodes[i][1])
                                for i in ii:
                                    row[idx(i, k)] += float(nodes[i][1])
                                if np.any(row > 0):
                                    rows.append(row)
        A_ub = np.array(rows) if rows else None
        b_ub = np.zeros(len(rows)) if rows else None
        res = linprog(c_obj, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=np.ones(n), bounds=(0, 1), method="highs")
        if res.status != 0:
            return [(G, {nd[0]: {XOUT: F(1)} for nd, _ in nodes})]   # infeasible -> refuse (safe fallback)
        out = []
        for i, (nd, w) in enumerate(nodes):
            q = [max(0.0, res.x[idx(i, k)]) for k in range(K)]
            fr = [F(v).limit_denominator(10 ** 9) for v in q]
            tot = sum(fr)
            fr = [x / tot for x in fr] if tot > 0 else [F(0)] * (K - 1) + [F(1)]   # exact: sums to 1 per node
            y = nd[0]
            mech = {}
            for k, (kind, u) in enumerate(cand):
                if fr[k] > 0:
                    o = XOUT if kind == "X" else emit(I, kind, u, y)
                    mech[o] = mech.get(o, F(0)) + fr[k]
            out.append(({nd: w}, {y: mech}))
        return out
    return f


def build(inst, chooser):
    trees, _ = V25.build_tree(inst.I, inst.seq, chooser)
    return trees
