"""Read-only numeric check (no LLM, no file writes, frozen code imported unchanged).

N = 1, known public task sequence sigma (first episode sequence of dual.py), H = 5, V1(pi0) <= tau so thr = tau.
Compares, on the same output alphabet:
  FULL      realization-plan LP over the whole history tree: variables r(y,h) (prob. that the governor, in world y,
            produces public history h), sum_o r(y,h.o) = r(y,h), posterior rows
            sum_y pi0(y)(1[s(y)=s]-tau) r(y,h) <= 0 for every public h and s, comb = zero-fixing of R edges that
            complete a witness, objective = expected average utility.
  MENU_DP   exact DP over the frozen menu (LP_u/R_u/D_u/X) with the sequence known (= OPT_MENU with sigma known).
  OPD_UNI, IMMEDIATE, MPC2  frozen dual.choose, exact expectation over outputs.
To make the alphabets identical, AB.coarse_map is patched IN THIS PROCESS ONLY to the partition on the initial
support (dual.py recomputes it on the current support). Outputs of FULL are labelled by the unit u (the attacker sees
which unit is served), which is what the frozen menu reveals as well (the operator is public).
"""
import random
import sys
import time

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_20261129 import dual as D

YMAX = int(sys.argv[1]) if len(sys.argv) > 1 else 32
NMAX = int(sys.argv[2]) if len(sys.argv) > 2 else 40
_orig_cm = AB.coarse_map


def full_lp(T, pi0, W, held0, types, seq, tau, cm):
    Y = list(pi0)
    z = sum(pi0.values())
    p0 = {y: pi0[y] / z for y in Y}
    var, parent, util = {}, [], []          # var[(y,h)] -> col
    pub = {}                                # public h -> list of (y, col)
    frontier = [(y, ()) for y in Y]
    held_of = {(): frozenset(held0)}
    for t, j in enumerate(seq):
        nf = []
        for (y, h) in frontier:
            hd = held_of[h]
            outs = []
            for u in types[j]:
                v = AB.val(T, u, y)
                if D.comb_ok(W, hd, u):
                    outs.append(("R", u, v))
                outs.append(("D", u, cm[u][v]))
            outs.append(("X",))
            for o in outs:
                hh = h + (o,)
                if hh not in held_of:
                    held_of[hh] = hd | {o[1]} if o[0] == "R" else hd
                col = len(parent)
                var[(y, hh)] = col
                parent.append(var.get((y, h)))           # None at the root (r(y,()) = 1)
                util.append(p0[y] * (1.0 if o[0] == "R" else D.BETA if o[0] == "D" else 0.0) / len(seq))
                pub.setdefault(hh, []).append((y, col))
                nf.append((y, hh))
        frontier = nf
    n = len(parent)
    # flow: for each (y,h) node with children: sum children - r(y,h) = 0 ; root: sum children = 1
    eq_r, eq_c, eq_v, b_eq = [], [], [], []
    rowid = {}
    for (y, hh), col in var.items():
        par = (y, hh[:-1])
        if par not in rowid:
            rowid[par] = len(b_eq)
            b_eq.append(1.0 if len(hh) == 1 else 0.0)
            if len(hh) > 1:
                eq_r.append(rowid[par]); eq_c.append(var[par]); eq_v.append(-1.0)
        eq_r.append(rowid[par]); eq_c.append(col); eq_v.append(1.0)
    ub_r, ub_c, ub_v = [], [], []
    m = 0
    for hh, lst in pub.items():
        ss = {int(T.sidx[y]) for y, _ in lst}
        for s in ss:
            for y, col in lst:
                ub_r.append(m); ub_c.append(col); ub_v.append(p0[y] * ((1 if T.sidx[y] == s else 0) - tau))
            m += 1
    A_eq = coo_matrix((eq_v, (eq_r, eq_c)), shape=(len(b_eq), n)).tocsr()
    A_ub = coo_matrix((ub_v, (ub_r, ub_c)), shape=(m, n)).tocsr()
    t0 = time.perf_counter()
    res = linprog(-np.array(util), A_ub=A_ub, b_ub=np.zeros(m), A_eq=A_eq, b_eq=np.array(b_eq), bounds=(0, 1),
                  method="highs")
    return (-res.fun if res.status == 0 else None), n, m, time.perf_counter() - t0


def menu_dp(ctx, pi, held, seq, t, memo):
    if t == len(seq):
        return 0.0
    key = (D.pkey(pi), held, t)
    if key not in memo:
        memo[key] = max(it[3] + sum(p * menu_dp(ctx, g, h, seq, t + 1, memo) for p, g, h in D.branches(pi, held, it))
                        for it in D.menu(ctx, pi, held, seq[t]))
    return memo[key]


def policy_value(arm, ctx, pi, held, seq, t):
    if t == len(seq):
        return 0.0
    it = D.choose(arm, ctx, pi, held, seq[t], len(seq) - t, {})
    return it[3] + sum(p * policy_value(arm, ctx, g, h, seq, t + 1) for p, g, h in D.branches(pi, held, it))


if __name__ == "__main__":
    out = []
    for seed in range(200000, 200400):
        got = D.make(seed)
        if got is None:
            continue
        T, x, pi0, types, q, W, held0 = got
        if len(pi0) > YMAX:
            continue
        cm = {u: _orig_cm(T, u, list(pi0)) for o in types for u in o}
        AB.coarse_map = lambda T_, u, xs, _cm=cm: _cm[u]
        srng = random.Random(f"dual/seq/{seed}/0")
        seq = [srng.choices(range(len(q)), weights=q)[0] for _ in range(D.H)]
        for tau in D.TAUS:
            if AB.vmax(T, pi0) > tau - 1e-9:
                continue
            full, n, m, sec = full_lp(T, pi0, W, held0, types, seq, tau, cm)
            ctx = D.Ctx(T, W, types, q, tau)
            H = len(seq)
            mdp = menu_dp(ctx, pi0, held0, seq, 0, {}) / H
            vals = {a: policy_value(a, D.Ctx(T, W, types, q, tau), pi0, held0, seq, 0) / H
                    for a in ("IMMEDIATE", "OPD_UNI", "MPC2")}
            out.append((seed, tau, len(pi0), full, mdp, vals["OPD_UNI"], vals["IMMEDIATE"], vals["MPC2"], n, m, sec))
            print(f"seed {seed} tau {tau} |Y|={len(pi0):3d} FULL {full:.4f} MENU_DP {mdp:.4f} OPD {vals['OPD_UNI']:.4f} "
                  f"IMM {vals['IMMEDIATE']:.4f} MPC2 {vals['MPC2']:.4f}  vars {n} rows {m} {sec:.2f}s", flush=True)
        AB.coarse_map = _orig_cm
        if len(out) >= NMAX:
            break

    a = np.array([r[3:8] for r in out], dtype=float)
    print("\nN cases:", len(out))
    names = ["FULL", "MENU_DP", "OPD_UNI", "IMMEDIATE", "MPC2"]
    for k, nme in enumerate(names):
        print(f"mean {nme:10s} {a[:, k].mean():.4f}")
    for k in range(1, 5):
        g = a[:, 0] - a[:, k]
        print(f"FULL - {names[k]:10s} mean {g.mean():.4f} max {g.max():.4f}  #cases gap>1e-6: {(g > 1e-6).sum()}  "
              f"#negative(<-1e-6): {(g < -1e-6).sum()}")
    g = a[:, 1] - a[:, 2]
    print(f"MENU_DP - OPD_UNI mean {g.mean():.4f} max {g.max():.4f} #>1e-6: {(g > 1e-6).sum()}")
