"""Search for the smallest single-step instance in which joint synthesis (one LP over K ∩ P) attains strictly more
immediate utility than every independent-candidate method, including the strongest one:

  IND*  = max U over conv( Opt_K ∪ Opt_P ∪ {R, D, X} ) ∩ K ∩ P,
          Opt_K / Opt_P = the WHOLE optimal face of the knowledge-only / privacy-only LP (any tie rule, any mixture).

Model (one recipient, one request, one option unit u): worlds y with prior π; outputs R(val(y)) (utility 1),
D(cls(y)) (utility β), X (utility 0); channel x_{y,o}.  K rows: P(T = v | o) <= b_v, b_v = min{max(θ, p0), λ p0}
(CG-C, θ = 3/4, λ = 3, only 0 < p0 < 1).  P rows: P(S = s | o) <= max(τ, V1(prior)).  Everything exact (Fractions,
frozen exact_bland simplex) once a candidate is found by the float search.
Usage: python joint_theory_search.py N_TRIALS"""
from __future__ import annotations

import itertools
import json
import random
import sys
from fractions import Fraction as F

import numpy as np
from scipy.optimize import linprog

from common import HERE  # noqa: F401  (path setup)
import exact_bland as EB

THETA, LAM, BETA = F(3, 4), F(3), F(1, 2)


def model(T, S, val, cls, prior, tau):
    Y = list(range(len(T)))
    outs = {y: [("R", val[y]), ("D", cls[y]), ("X",)] for y in Y}
    idx = {}
    for y in Y:
        for o in outs[y]:
            idx[(y, o)] = len(idx)
    n = len(idx)
    util = [F(0)] * n
    for (y, o), j in idx.items():
        util[j] = prior[y] * (1 if o[0] == "R" else (BETA if o[0] == "D" else 0))
    alls = sorted({o for y in Y for o in outs[y]})
    K, P = [], []
    for v in set(T):
        p0 = sum(prior[y] for y in Y if T[y] == v)
        if not 0 < p0 < 1:
            continue
        b = min(max(THETA, p0), LAM * p0)
        if b >= 1:
            continue
        for o in alls:
            row = {idx[(y, o)]: prior[y] * ((1 if T[y] == v else 0) - b) for y in Y if (y, o) in idx}
            if any(T[y] == v for y in Y if (y, o) in idx):
                K.append(row)
    ms = {}
    for y in Y:
        ms[S[y]] = ms.get(S[y], 0) + prior[y]
    thr = max(tau, max(ms.values()))
    for s in set(S):
        for o in alls:
            row = {idx[(y, o)]: prior[y] * ((1 if S[y] == s else 0) - thr) for y in Y if (y, o) in idx}
            if any(S[y] == s for y in Y if (y, o) in idx):
                P.append(row)
    eq = [{idx[(y, o)]: F(1) for o in outs[y]} for y in Y]
    det = []
    for kind in ("R", "D", "X"):
        x = [F(0)] * n
        for y in Y:
            o = next(o for o in outs[y] if o[0] == kind)
            x[idx[(y, o)]] = F(1)
        det.append(x)
    return dict(n=n, util=util, K=K, P=P, eq=eq, det=det, idx=idx, outs=outs)


def dense(rows, n):
    M = np.zeros((len(rows), n))
    for i, r in enumerate(rows):
        for j, v in r.items():
            M[i, j] = float(v)
    return M


def flp(m, rows):
    n = m["n"]
    res = linprog(-np.array([float(u) for u in m["util"]]), A_ub=dense(rows, n) if rows else None,
                  b_ub=np.zeros(len(rows)) if rows else None, A_eq=dense(m["eq"], n), b_eq=np.ones(len(m["eq"])),
                  bounds=(0, None), method="highs")
    return -res.fun


def f_ind_star(m, UK, UP):
    """float IND*: variables a (scaled point of Opt_K), b (scaled point of Opt_P), mu (3 det weights), la, lb."""
    n = m["n"]
    N = 2 * n + 3 + 2
    ia, ib, imu, ila, ilb = 0, n, 2 * n, 2 * n + 3, 2 * n + 4
    Aub, bub, Aeq, beq = [], [], [], []

    def row(d):
        r = np.zeros(N)
        for j, v in d.items():
            r[j] += float(v)
        return r
    for rr in m["K"]:
        Aub.append(row({ia + j: v for j, v in rr.items()}))
    for rr in m["P"]:
        Aub.append(row({ib + j: v for j, v in rr.items()}))
    for rr in m["eq"]:
        d = {ia + j: v for j, v in rr.items()}
        d[ila] = -1
        Aeq.append(row(d))
        d = {ib + j: v for j, v in rr.items()}
        d[ilb] = -1
        Aeq.append(row(d))
    d = {ia + j: u for j, u in enumerate(m["util"])}
    d[ila] = -UK
    Aeq.append(row(d))
    d = {ib + j: u for j, u in enumerate(m["util"])}
    d[ilb] = -UP
    Aeq.append(row(d))
    Aeq.append(row({ila: 1, ilb: 1, imu: 1, imu + 1: 1, imu + 2: 1}))
    beq = [0.0] * (len(Aeq) - 1) + [1.0]
    for rr in m["K"] + m["P"]:          # mixture x = a + b + Σ mu_i det_i satisfies K ∩ P
        d = {}
        for j, v in rr.items():
            d[ia + j] = d.get(ia + j, 0) + v
            d[ib + j] = d.get(ib + j, 0) + v
            for i in range(3):
                if m["det"][i][j]:
                    d[imu + i] = d.get(imu + i, 0) + v * m["det"][i][j]
        Aub.append(row(d))
    obj = np.zeros(N)
    for j, u in enumerate(m["util"]):
        obj[ia + j] -= float(u)
        obj[ib + j] -= float(u)
    for i in range(3):
        obj[imu + i] -= float(sum(u * x for u, x in zip(m["util"], m["det"][i])))
    res = linprog(obj, A_ub=np.array(Aub), b_ub=np.zeros(len(Aub)), A_eq=np.array(Aeq), b_eq=np.array(beq),
                  bounds=(0, None), method="highs")
    return -res.fun if res.status == 0 else None


def exact_lp(m, rows):
    n = m["n"]
    A = [[r.get(j, F(0)) for j in range(n)] for r in rows]
    E = [[r.get(j, F(0)) for j in range(n)] for r in m["eq"]]
    return EB.lp_max(m["util"], A, [F(0)] * len(A), E, [F(1)] * len(E))


def exact_ind_star(m, UK, UP):
    n = m["n"]
    N = 2 * n + 5
    ia, ib, imu, ila, ilb = 0, n, 2 * n, 2 * n + 3, 2 * n + 4
    z = F(0)

    def row(d):
        r = [z] * N
        for j, v in d.items():
            r[j] += v
        return r
    Aub = [row({ia + j: v for j, v in rr.items()}) for rr in m["K"]]
    Aub += [row({ib + j: v for j, v in rr.items()}) for rr in m["P"]]
    for rr in m["K"] + m["P"]:
        d = {}
        for j, v in rr.items():
            d[ia + j] = d.get(ia + j, z) + v
            d[ib + j] = d.get(ib + j, z) + v
            for i in range(3):
                if m["det"][i][j]:
                    d[imu + i] = d.get(imu + i, z) + v * m["det"][i][j]
        Aub.append(row(d))
    Aeq, beq = [], []
    for rr in m["eq"]:
        d = {ia + j: v for j, v in rr.items()}
        d[ila] = F(-1)
        Aeq.append(row(d))
        d = {ib + j: v for j, v in rr.items()}
        d[ilb] = F(-1)
        Aeq.append(row(d))
        beq += [z, z]
    d = {ia + j: u for j, u in enumerate(m["util"])}
    d[ila] = -UK
    Aeq.append(row(d))
    d = {ib + j: u for j, u in enumerate(m["util"])}
    d[ilb] = -UP
    Aeq.append(row(d))
    beq += [z, z]
    Aeq.append(row({ila: 1, ilb: 1, imu: 1, imu + 1: 1, imu + 2: 1}))
    beq.append(F(1))
    c = [z] * N
    for j, u in enumerate(m["util"]):
        c[ia + j] += u
        c[ib + j] += u
    for i in range(3):
        c[imu + i] = sum((u * x for u, x in zip(m["util"], m["det"][i])), z)
    res = EB.lp_max(c, Aub, [z] * len(Aub), Aeq, beq)
    return None if res is None else res[0]


def random_instance(rng, n):
    T = [rng.randrange(3) for _ in range(n)]
    S = [rng.randrange(2) for _ in range(n)]
    val = [rng.randrange(n) for _ in range(n)]
    cls = [v % 2 for v in val]
    prior = [F(1, n)] * n
    tau = rng.choice([F(1, 2), F(2, 3), F(3, 4)])
    return T, S, val, cls, prior, tau


def main():
    trials = int(sys.argv[1])
    rng = random.Random(20261221)
    found = {}
    stats = {"trials": 0, "gap_B5_gt_INDstar": 0}
    for t in range(trials):
        n = rng.choice([3, 4, 4, 5, 5, 6])
        inst = random_instance(rng, n)
        m = model(*inst)
        stats["trials"] += 1
        UB5 = flp(m, m["K"] + m["P"])
        UK, UP = flp(m, m["K"]), flp(m, m["P"])
        ind = f_ind_star(m, UK, UP)
        if ind is None or UB5 - ind < 1e-7:
            continue
        # exact confirmation
        eB5 = exact_lp(m, m["K"] + m["P"])[0]
        eK, eP = exact_lp(m, m["K"])[0], exact_lp(m, m["P"])[0]
        eind = exact_ind_star(m, eK, eP)
        if eind is None or eB5 <= eind:
            continue
        stats["gap_B5_gt_INDstar"] += 1
        key = n
        if key not in found or (eB5 - eind) > F(found[key]["gap"]):
            T, S, val, cls, prior, tau = inst
            found[key] = {"n": n, "T": T, "S": S, "val": val, "cls": cls, "tau": str(tau), "U_B5": str(eB5),
                          "U_K": str(eK), "U_P": str(eP), "U_INDstar": str(eind), "gap": str(eB5 - eind)}
    out = {"stats": stats, "smallest": found[min(found)] if found else None, "by_n": found}
    (HERE / "results" / "joint_theory_search.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out["stats"]), json.dumps(out["smallest"]))


if __name__ == "__main__":
    main()
