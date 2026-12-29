"""V53 external methods ("依据论文重新实现"): v52 implementations with a wider parameter grid, plus the PML
two-budget version (one ε for the asset tuple, one for the attribute).  The v52 module is imported unchanged.

PML two-budget: identical to v52 `pml_chooser(version='fav')` except that the ratio bound is e^{eps_asset} for
X = asset tuple and e^{eps_attr} for X = attribute S.  eps_attr = 'same' (equal to eps_asset) or 'cap': the largest
value that guarantees the attribute cap, ln(max(tau_P, V1) / max_s P0(s)) with V1 = max_s P0(s), floored at 0, computed
from the prior of the coalition's initial-knowledge cell (the same P0 the constraint uses).
"""
from __future__ import annotations

import math
import sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "v52_external_joint")]
import ext_methods as M  # noqa: E402  (frozen v52 module, unchanged)
from ext_methods import XOUT, emit, outputs, init_key, km2_key  # noqa: E402


def pml2_chooser(inst, eps_asset, eps_attr="same", allow_D=True):
    import numpy as np
    from scipy.optimize import linprog
    I = inst.I
    keys = [M.asset_tuple(inst), lambda y: I.sec[y]]
    views = sorted({tuple(sorted(c)) for c in list(I.views_comb) + list(I.views_prob)}, key=repr)
    p0cache = {}

    def P0c(c, ik):
        if (c, ik) not in p0cache:
            ws = [y for y in I.Y if I.prior[y] > 0 and init_key(I, c, y) == ik]
            z = sum(I.prior[y] for y in ws)
            dists = []
            for key in keys:
                d = defaultdict(F)
                for y in ws:
                    d[key(y)] += I.prior[y] / z
                dists.append(d)
            v1 = max(dists[1].values())
            ea = eps_asset if eps_attr == "same" else max(0.0, math.log(float(max(F(I.tau), v1) / v1)))
            p0cache[(c, ik)] = (dists, [math.exp(eps_asset), math.exp(ea)])
        return p0cache[(c, ik)]

    def f(G, ti, t):
        r = I.types[ti][0]
        nodes = list(G.items())
        cand = outputs(I, ti, allow_D) + [("X", None)]
        K, n = len(cand), len(nodes)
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
            sub = defaultdict(list)
            for i, (nd, w) in enumerate(nodes):
                sub[km2_key(I, c, nd)].append(i)
            for skey, members in sub.items():
                p0c, Es = P0c(c, skey[0])
                for k, (kind, u) in enumerate(cand):
                    byval = defaultdict(list)
                    for i in members:
                        byval[None if kind == "X" else emit(I, kind, u, nodes[i][0][0])].append(i)
                    for cell in byval.values():
                        for key, p0, E in zip(keys, p0c, Es):
                            xs = defaultdict(list)
                            for i in cell:
                                xs[key(nodes[i][0][0])].append(i)
                            for x, ii in xs.items():
                                row = np.zeros(n * K)
                                for i in cell:
                                    row[idx(i, k)] -= E * float(p0[x]) * float(nodes[i][1])
                                for i in ii:
                                    row[idx(i, k)] += float(nodes[i][1])
                                if np.any(row > 0):
                                    rows.append(row)
        res = linprog(c_obj, A_ub=np.array(rows) if rows else None, b_ub=np.zeros(len(rows)) if rows else None,
                      A_eq=A_eq, b_eq=np.ones(n), bounds=(0, 1), method="highs")
        if res.status != 0:
            return [(G, {nd[0]: {XOUT: F(1)} for nd, _ in nodes})]
        out = []
        for i, (nd, w) in enumerate(nodes):
            fr = [F(max(0.0, res.x[idx(i, k)])).limit_denominator(10 ** 9) for k in range(K)]
            tot = sum(fr)
            fr = [x / tot for x in fr] if tot > 0 else [F(0)] * (K - 1) + [F(1)]
            y = nd[0]
            mech = {}
            for k, (kind, u) in enumerate(cand):
                if fr[k] > 0:
                    o = XOUT if kind == "X" else emit(I, kind, u, y)
                    mech[o] = mech.get(o, F(0)) + fr[k]
            out.append(({nd: w}, {y: mech}))
        return out
    return f


EPS = [("ln1.5", math.log(1.5)), ("ln2", math.log(2)), ("ln2.5", math.log(2.5)), ("ln3", math.log(3)),
       ("ln4", math.log(4))]
BT_ASSET = [F(k, 20) for k in range(10, 20)]                   # 0.50 .. 0.95 step 0.05
BITS = [F(k, 4) for k in range(2, 17)]                         # 0.5 .. 4 step 0.25


def grid(dataset):
    """[(name, factory(inst, worlds) -> trees)] for the external methods (fixed grid, PREREG_V53)."""
    g = []
    for t in BT_ASSET:
        for d in (False, True):
            g.append((f"BT{'+D' if d else ''}[a={t}]",
                      (lambda t, d: lambda inst, w: M.build(inst, M.bt_chooser(inst, t, inst.I.tau, allow_D=d)))(t, d)))
    for tag, e in EPS:
        g.append((f"PML-fav[{tag}]", (lambda e: lambda inst, w: M.build(inst, M.pml_chooser(inst, e, "fav")))(e)))
        for ea in ("same", "cap"):
            g.append((f"PML2[{tag},attr={ea}]",
                      (lambda e, ea: lambda inst, w: M.build(inst, pml2_chooser(inst, e, ea)))(e, ea)))
    if True:                                                   # both datasets (real programs need new instances)
        import run_v49 as R49
        for b in BITS:
            g.append((f"OCB-b{float(b):g}", (lambda b: lambda inst, w: R49.ocb_run(inst, w, "bits", b))(b)))
    return g
