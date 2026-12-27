"""Small V43-style finite multi-prior robust pilot on the V46 two-step clinical handoff instance.

Same two-step protocol as business_instance.py; robust constraints must hold for every listed candidate prior;
utility is maximized under the nominal prior pi0; candidate-set guarantee is checked exactly (Fraction).
"""
from __future__ import annotations

import itertools
import json
from fractions import Fraction as F
from pathlib import Path

import numpy as np
from scipy.optimize import linprog, differential_evolution

from experiments.v44_local_coordination.verify_math import VAL_A, VAL_B, S, T, TR, TI, NT, legal, util, check_C_exact

HERE = Path(__file__).resolve().parent
PRIOR0 = (F(1, 4),) * 4
PRIORS = [
    PRIOR0,
    (F(3, 10), F(1, 4), F(1, 4), F(1, 5)),
    (F(1, 5), F(3, 10), F(3, 10), F(1, 5)),
    (F(1, 4), F(1, 5), F(3, 10), F(1, 4)),
]
OUT_PRIOR = (F(1, 10), F(2, 5), F(2, 5), F(1, 10))
TAU = F(3, 4)


def cap_for(p0):
    return min(max(F(3, 4), p0), 3 * p0)


def prior_rows(prior, prefix_ok=True):
    rows = []
    for arr, vals in ((S, [0, 1]), (T, [0, 1, 2])):
        for v in vals:
            p0 = sum((prior[y] for y in range(4) if arr[y] == v), F(0))
            if arr is S:
                thr = max(TAU, max(sum((prior[y] for y in range(4) if S[y] == ss), F(0)) for ss in [0, 1]))
            else:
                thr = cap_for(p0)
            if arr is T and cap_for(p0) >= 1:
                continue
            # final transcript
            for oi, (a, b) in enumerate(TR):
                row = np.zeros(4 * NT)
                for y in range(4):
                    row[y * NT + oi] = float(prior[y] * ((1 if arr[y] == v else 0) - thr))
                if np.any(row):
                    rows.append(row)
            if prefix_ok:
                for a in [("X",), ("R", 0), ("R", 1)]:
                    row = np.zeros(4 * NT)
                    for y in range(4):
                        for oi, (aa, b) in enumerate(TR):
                            if aa == a and legal(y, aa, b):
                                row[y * NT + oi] = float(prior[y] * ((1 if arr[y] == v else 0) - thr))
                    if np.any(row):
                        rows.append(row)
    return rows


def plan_policies():
    amaps = [(a0, a1) for a0 in [("X",), ("R", 0)] for a1 in [("X",), ("R", 1)]]
    bmaps = []
    for bits in itertools.product([0, 1], repeat=6):
        bm = {}
        for v in [0, 1]:
            for oi in range(3):
                bm[(v, [("X",), ("R", 0), ("R", 1)][oi])] = ("R", v) if bits[v * 3 + oi] else ("X",)
        bmaps.append(bm)
    return amaps, bmaps


def central_robust():
    rows = []
    for p in PRIORS:
        rows += prior_rows(p, prefix_ok=True)
    # legality x<=0 via ub rows
    bounds = []
    c = np.zeros(4 * NT)
    for y in range(4):
        for oi, (a, b) in enumerate(TR):
            if legal(y, a, b):
                c[y * NT + oi] = -float(PRIOR0[y] * util(a, b))
                bounds.append((0, 1))
            else:
                row = np.zeros(4 * NT); row[y * NT + oi] = 1.0
                rows.append(row); bounds.append((0, 1))
    rows = np.asarray(rows)
    Aeq = np.zeros((4, 4 * NT))
    for y in range(4):
        Aeq[y, y * NT:(y + 1) * NT] = 1
    res = linprog(c, A_ub=rows, b_ub=np.zeros(len(rows)), A_eq=Aeq, b_eq=np.ones(4),
                  bounds=bounds, method="highs")
    if res.status != 0:
        return None
    x = res.x.reshape(4, NT)
    C = []
    for y in range(4):
        d = {TR[oi]: F(float(x[y, oi])).limit_denominator(10000) for oi in range(NT) if x[y, oi] > 1e-9}
        s = sum(d.values(), F(0))
        if s:
            d = {o: v / s for o, v in d.items()}
        C.append(d)
    return C


def joint_robust():
    amaps, bmaps = plan_policies()
    plans = []
    for am in amaps:
        for bm in bmaps:
            col = np.zeros(4 * NT)
            for y in range(4):
                oa = am[VAL_A[y]]; ob = bm[(VAL_B[y], oa)]
                col[y * NT + TI[(oa, ob)]] = 1
            plans.append(col)
    P = np.asarray(plans)  # nplans x (4*NT)
    k = len(P)
    rows = []
    for p in PRIORS:
        for r in prior_rows(p, prefix_ok=True):
            rows.append(r @ P.T)
    # compute nominal utility per plan directly
    u = np.zeros(k)
    idx = 0
    for am in amaps:
        for bm in bmaps:
            val = 0.0
            for y in range(4):
                oa = am[VAL_A[y]]; ob = bm[(VAL_B[y], oa)]
                val += float(PRIOR0[y] * util(oa, ob))
            u[idx] = val; idx += 1
    Aeq = np.ones((1, k)); beq = np.array([1.0])
    res = linprog(-u, A_ub=np.asarray(rows), b_ub=np.zeros(len(rows)), A_eq=Aeq, b_eq=beq,
                  bounds=(0, None), method="highs")
    if res.status != 0:
        return None
    lam = [F(float(v)).limit_denominator(10000) for v in res.x]
    if sum(lam, F(0)) != 1:
        s = sum(lam, F(0)); lam = [v / s for v in lam]
    C = [{o: F(0) for o in TR} for _ in range(4)]
    idx = 0
    for am in amaps:
        for bm in bmaps:
            w = lam[idx]; idx += 1
            if not w:
                continue
            for y in range(4):
                oa = am[VAL_A[y]]; ob = bm[(VAL_B[y], oa)]
                C[y][(oa, ob)] += w
    return C


def check_prior_exact(C, prior):
    # exact max posterior/cap excess for this prior over prefix and final observations
    worst = F(0)
    for keyfn in (lambda o: o[0], lambda o: o):
        keys = sorted({keyfn(o) for y in range(4) for o in C[y] if C[y][o]}, key=repr)
        for key in keys:
            tot = sum(C[y][o] for y in range(4) for o in C[y] if keyfn(o) == key)
            if not tot:
                continue
            for arr, vals in ((S, [0, 1]), (T, [0, 1, 2])):
                for v in vals:
                    p0 = sum((prior[y] for y in range(4) if arr[y] == v), F(0))
                    if arr is S:
                        thr = max(TAU, max(sum((prior[y] for y in range(4) if S[y] == ss), F(0)) for ss in [0, 1]))
                    else:
                        if p0 == 1:
                            continue
                        thr = cap_for(p0)
                    if arr is T and thr >= 1:
                        continue
                    mass = sum(C[y][o] for y in range(4) for o in C[y] if keyfn(o) == key and arr[y] == v)
                    worst = max(worst, mass / tot - thr)
    return worst


def main():
    out = {"priors": [[str(x) for x in p] for p in PRIORS], "out_of_set_prior": [str(x) for x in OUT_PRIOR],
           "note": "nominal objective pi0; robust feasibility over listed priors; out-of-set prior not guaranteed"}
    Ccent = central_robust()
    Cjoint = joint_robust()
    for name, C in (("Centralized Planning robust", Ccent), ("Sequential Joint Planning robust", Cjoint)):
        if C is None:
            out[name] = {"status": "infeasible_or_failed"}
            continue
        ok, why, u = check_C_exact(C, prefix=True)
        worst_set = max(check_prior_exact(C, p) for p in PRIORS)
        worst_out = check_prior_exact(C, OUT_PRIOR)
        out[name] = {"feasible_exact": bool(ok), "why": why,
                     "nominal_utility_per_world": str(u), "nominal_utility_total": str(u * 4),
                     "candidate_set_max_excess": str(worst_set),
                     "out_of_set_max_excess": str(worst_out)}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "v46_robust_pilot.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
