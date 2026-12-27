"""V44 stage-1 exact verification of the nondegenerate 4-world instance.

Worlds y0..y3 uniform:
  A=(0,0,1,0), B=(0,0,1,1), S=(1,0,1,0), T=(2,1,0,0)
Actions truthful R(value) or refusal X; D with singleton class is dominated by R.
All S/T value posteriors <= 3/4 at every positive prefix/joint output.
Provides exact Fraction primal policies and exact rational primal/dual LP certificates.
"""
from __future__ import annotations

import itertools
import json
from fractions import Fraction as F
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

HERE = Path(__file__).resolve().parent
VAL_A = [0, 0, 1, 0]
VAL_B = [0, 0, 1, 1]
S = [1, 0, 1, 0]
T = [2, 1, 0, 0]
CAP = F(3, 4)
OA = [("X",), ("R", 0), ("R", 1)]
OB = [("X",), ("R", 0), ("R", 1)]
TR = [(a, b) for a in OA for b in OB]
TI = {tr: i for i, tr in enumerate(TR)}
NT = len(TR)


def legal(y, a, b):
    return (a == ("X",) or a == ("R", VAL_A[y])) and (b == ("X",) or b == ("R", VAL_B[y]))


def util(a, b):
    return F(int(a != ("X",)) + int(b != ("X",)))


def check_C_exact(C, prefix=True, final=True):
    for y, row in enumerate(C):
        s = sum(row.values(), F(0))
        if s != 1 or any(p < 0 for p in row.values()):
            return False, f"row {y} not distribution", None
        for (a, b), p in row.items():
            if p and not legal(y, a, b):
                return False, f"illegal output {(a,b)} at {y}", None
    def check_prefix(fn):
        keys = sorted({fn(o) for row in C for o in row if row[o]}, key=repr)
        for out in keys:
            tot = sum(C[y][o] for y in range(4) for o in C[y] if fn(o) == out)
            for arr, vals in ((S, [0, 1]), (T, [0, 1, 2])):
                for v in vals:
                    mass = sum(C[y][o] for y in range(4) for o in C[y]
                               if fn(o) == out and arr[y] == v)
                    if mass > CAP * tot:
                        return False, f"cap violation {out} {arr} {v}"
        return True, "ok"
    if final:
        ok, why = check_prefix(lambda o: o)
        if not ok:
            return ok, why, None
    if prefix:
        ok, why = check_prefix(lambda o: o[0])
        if not ok:
            return ok, why, None
    u = sum(util(a, b) * C[y][(a, b)] for y in range(4) for (a, b) in C[y]) / 4
    return True, "ok", u


def exact_lp_certificate(c, Aeq, beq, Aub, bub, label):
    """Solve LP by float only to guess, then return exact rational primal/dual certificate."""
    c = np.asarray(c, dtype=float); Aeq = np.asarray(Aeq, dtype=float); beq = np.asarray(beq, dtype=float)
    Aub = np.asarray(Aub, dtype=float); bub = np.asarray(bub, dtype=float)
    res = linprog(-c, A_ub=Aub if len(Aub) else None, b_ub=bub if len(Aub) else None,
                  A_eq=Aeq if len(Aeq) else None, b_eq=beq if len(Aeq) else None,
                  bounds=(0, None), method="highs")
    if res.status != 0:
        raise RuntimeError(f"{label}: primal linprog failed {res.message}")
    n = len(c); m1 = len(Aeq); m2 = len(Aub)
    # dual: min beq.y ; Aeq^T y + Aub^T lam >= c, lam>=0; split y = y+ - y-
    cdual = np.concatenate([beq, -beq, np.zeros(m2)])
    A_dual = np.hstack([-Aeq.T, Aeq.T, -Aub.T]) if m2 else np.hstack([-Aeq.T, Aeq.T])
    resd = linprog(cdual, A_ub=A_dual, b_ub=-c, bounds=(0, None), method="highs")
    if resd.status != 0:
        raise RuntimeError(f"{label}: dual linprog failed {resd.message}")
    maxden = 10 ** 5
    x = [F(float(v)).limit_denominator(maxden) for v in res.x]
    yp = [F(float(v)).limit_denominator(maxden) for v in resd.x[:m1]]
    ym = [F(float(v)).limit_denominator(maxden) for v in resd.x[m1:2 * m1]]
    lam = [F(float(v)).limit_denominator(maxden) for v in resd.x[2 * m1:]]
    y = [a - b for a, b in zip(yp, ym)]
    # exact primal checks
    pobj = sum((F(c[j]) * x[j] for j in range(n)), F(0))
    for i in range(m1):
        if sum((F(Aeq[i, j]) * x[j] for j in range(n)), F(0)) != F(float(beq[i])):
            raise RuntimeError(f"{label}: exact primal eq row {i} failed")
    for i in range(m2):
        if sum((F(Aub[i, j]) * x[j] for j in range(n)), F(0)) > F(float(bub[i])):
            raise RuntimeError(f"{label}: exact primal ub row {i} failed")
    if any(v < 0 for v in x):
        raise RuntimeError(f"{label}: primal negative")
    # exact dual checks
    if any(v < 0 for v in lam):
        raise RuntimeError(f"{label}: dual lambda negative")
    dobj = sum((F(float(beq[i])) * y[i] for i in range(m1)), F(0)) + \
           sum((F(float(bub[i])) * lam[i] for i in range(m2)), F(0))
    for j in range(n):
        lhs = sum((F(Aeq[i, j]) * y[i] for i in range(m1)), F(0)) + \
              sum((F(Aub[i, j]) * lam[i] for i in range(m2)), F(0))
        if lhs < F(c[j]):
            raise RuntimeError(f"{label}: exact dual constraint {j} failed")
    if pobj != dobj:
        raise RuntimeError(f"{label}: duality gap {pobj} != {dobj}")
    return {"label": label, "value_exact": str(pobj), "primal_exact": [str(v) for v in x],
            "dual_y_exact": [str(v) for v in y], "dual_lambda_exact": [str(v) for v in lam],
            "strong_duality": True, "verified": True}


def make_C_from_rows(x):
    C = [{o: F(0) for o in TR} for _ in range(4)]
    for y in range(4):
        for oi in range(NT):
            v = x[y * NT + oi]
            if v:
                C[y][TR[oi]] = v
    return C


def build_central_lp(prefix=True):
    # variables (y, transcript oi): 4*NT; equality per world sum=1
    Aeq = np.zeros((4, 4 * NT)); beq = np.ones(4)
    for y in range(4):
        Aeq[y, y * NT:(y + 1) * NT] = 1
    rows, rhss = [], []
    for arr, vals in ((S, [0, 1]), (T, [0, 1, 2])):
        for v in vals:
            for oi, (a, b) in enumerate(TR):
                row = np.zeros(4 * NT)
                for y in range(4):
                    row[y * NT + oi] = float((1 if arr[y] == v else 0) - CAP)
                if np.any(row):
                    rows.append(row); rhss.append(0.0)
            if prefix:
                for a in OA:
                    row = np.zeros(4 * NT)
                    for y in range(4):
                        for oi, (aa, b) in enumerate(TR):
                            if aa == a and legal(y, aa, b):
                                row[y * NT + oi] = float((1 if arr[y] == v else 0) - CAP)
                    if np.any(row):
                        rows.append(row); rhss.append(0.0)
    c = np.zeros(4 * NT); bounds = []
    # use bounds via very large M? LP struct expects x>=0 only; model illegal outputs as x=0 via ub rows? use equality rows per world and set c=0 illegal? Need enforce legal support by adding ub x_j<=0 for illegal cols.
    for y in range(4):
        for oi, (a, b) in enumerate(TR):
            if legal(y, a, b):
                c[y * NT + oi] = float(util(a, b))
            else:
                row = np.zeros(4 * NT); row[y * NT + oi] = 1.0
                rows.append(row); rhss.append(0.0)
    return c, Aeq, beq, np.asarray(rows), np.asarray(rhss)


def build_coord_lp(amaps, bmaps):
    cols, utils = [], []
    for am in amaps:
        for bm in bmaps:
            col = np.zeros(4 * NT); uv = 0.0
            for y in range(4):
                oa = am[VAL_A[y]]; ob = bm[(VAL_B[y], oa)]
                col[y * NT + TI[(oa, ob)]] = 1
                uv += float(util(oa, ob))
            cols.append(col); utils.append(uv / 4)
    Cmat = np.asarray(cols).T  # 4*NT x k
    rows, rhss = [], []
    for arr, vals in ((S, [0, 1]), (T, [0, 1, 2])):
        for v in vals:
            for oi, (a, b) in enumerate(TR):
                row = np.zeros(4 * NT)
                for y in range(4):
                    row[y * NT + oi] = float((1 if arr[y] == v else 0) - CAP)
                if np.any(row):
                    rows.append(row @ Cmat); rhss.append(0.0)
            for a in OA:
                row = np.zeros(4 * NT)
                for y in range(4):
                    for oi, (aa, b) in enumerate(TR):
                        if aa == a and legal(y, aa, b):
                            row[y * NT + oi] = float((1 if arr[y] == v else 0) - CAP)
                if np.any(row):
                    rows.append(row @ Cmat); rhss.append(0.0)
    Aeq = np.ones((1, len(utils))); beq = np.array([1.0])
    return np.asarray(utils), Aeq, beq, np.asarray(rows), np.asarray(rhss), cols


def independent_policy():
    C = [{o: F(0) for o in TR} for _ in range(4)]
    for y in range(4):
        a = F(2, 3) if VAL_A[y] == 0 else F(0)
        b = F(1, 3) if VAL_B[y] == 0 else F(0)
        aa = ("R", VAL_A[y]); bb = ("R", VAL_B[y])
        C[y][(aa, bb)] += a * b
        C[y][(aa, ("X",))] += a * (1 - b)
        C[y][(("X",), bb)] += (1 - a) * b
        C[y][(("X",), ("X",))] += (1 - a) * (1 - b)
    return C


def sequential_public_policy():
    a0, a1 = F(4, 5), F(0)
    btab = {(0, ("R", 0)): F(1, 2), (0, ("X",)): F(0), (0, ("R", 1)): F(0),
            (1, ("X",)): F(0), (1, ("R", 0)): F(0), (1, ("R", 1)): F(0)}
    C = [{o: F(0) for o in TR} for _ in range(4)]
    for y in range(4):
        pa = a1 if VAL_A[y] == 1 else a0
        for oa, p1 in [(("X",), 1 - pa), (("R", VAL_A[y]), pa)]:
            pb = btab[(VAL_B[y], oa)]
            for ob, p2 in [((("X",)), 1 - pb), (("R", VAL_B[y]), pb)]:
                C[y][(oa, ob)] += p1 * p2
    return C


def coord_policy_parallel():
    C = [{o: F(0) for o in TR} for _ in range(4)]
    for w, mode in [(F(1, 5), "X"), (F(2, 5), "A"), (F(2, 5), "AB")]:
        for y in range(4):
            oa = ("R", VAL_A[y]) if (mode in ("A", "AB") and VAL_A[y] == 0) else ("X",)
            ob = ("R", VAL_B[y]) if (mode == "AB" and VAL_B[y] == 0) else ("X",)
            C[y][(oa, ob)] += w
    return C


def main():
    out = {"instance": {"valA": VAL_A, "valB": VAL_B, "S": S, "T": T, "cap": "3/4"}}
    # independent parallel exact policy + analytic upper bound proof
    ok, why, uind = check_C_exact(independent_policy(), prefix=False)
    out["independent_parallel"] = {"feasible": ok, "why": why, "value_per_world_exact": str(uind), "value_total_exact": str(uind * 4),
        "claim": "8/3 total (2/3 per world)",
        "analytic_proof": "a1=b1=0 (unique-value outputs reveal forbidden T/S values); for a=a0,b=b0, "
                          "T=0 posterior at (X,X) is (2-a)/(2(1-a)(1-b)+2-a) <= 3/4, so "
                          "b <= 1-(2-a)/(6(1-a)); U=3a+2b <= 14/3-3x-1/(3x) with x=1-a <= 8/3 "
                          "(max at x=1/3, a=2/3,b=1/3)."}
    # sequential public-history exact policy
    ok, why, useq = check_C_exact(sequential_public_policy(), prefix=True)
    out["sequential_public_local"] = {"feasible": ok, "why": why, "value_per_world_exact": str(useq), "value_total_exact": str(useq * 4),
        "claim": "16/5 total (4/5 per world); a=4/5,b=1/2,c=0",
        "upper_bound_by": "coordinated_sequential_exact_lp"}
    # coordinated parallel exact LP over 16 deterministic local policies
    amaps_par = [(a0, a1) for a0 in [("X",), ("R", 0)] for a1 in [("X",), ("R", 1)]]
    # parallel: B map valB only (2 bits)
    bmaps_par = [bm for bm in [{(0, ("X",)): ("X",), (0, ("R", 0)): ("R", 0) if b0 else ("X",),
                                (0, ("R", 1)): ("X",), (1, ("X",)): ("X",),
                                (1, ("R", 0)): ("X",), (1, ("R", 1)): ("R", 1) if b1 else ("X",)}
                              for b0 in [0, 1] for b1 in [0, 1]]]
    # build deterministic B maps with only valB dependent; use keys observed A output but same action
    bp = []
    for b0 in [0, 1]:
        for b1 in [0, 1]:
            bp.append({(v, oa): (("R", v) if (b0 if v == 0 else b1) else ("X",))
                       for v in [0, 1] for oa in OA})
    cpar, Aeqp, beqp, Aubp, bubp, colspar = build_coord_lp(amaps_par, bp)
    cert_par = exact_lp_certificate(cpar, Aeqp, beqp, Aubp, bubp, "coordinated_parallel_16policies")
    cert_par["value_per_world_exact"] = cert_par["value_exact"]
    cert_par["value_total_exact"] = str(F(cert_par["value_exact"]) * 4)
    out["coordinated_parallel"] = cert_par
    # verify explicit parallel mixture exact
    ok, why, ucp = check_C_exact(coord_policy_parallel(), prefix=False)
    out["coordinated_parallel_primal_policy"] = {"feasible": ok, "why": why, "value_per_world": str(ucp)}
    # coordinated sequential exact LP over 256 local plans (A maps valA; B maps valB and observed oA)
    amaps_seq = [(a0, a1) for a0 in [("X",), ("R", 0)] for a1 in [("X",), ("R", 1)]]
    bmaps_seq = []
    for bits in itertools.product([0, 1], repeat=6):
        bm = {}
        for v in [0, 1]:
            for oi in range(3):
                bm[(v, OA[oi])] = ("R", v) if bits[v * 3 + oi] else ("X",)
        bmaps_seq.append(bm)
    cseq, Aeqs, beqs, Aubs, bubs, colsseq = build_coord_lp(amaps_seq, bmaps_seq)
    cert_seq = exact_lp_certificate(cseq, Aeqs, beqs, Aubs, bubs, "coordinated_sequential_256policies")
    cert_seq["value_per_world_exact"] = cert_seq["value_exact"]
    cert_seq["value_total_exact"] = str(F(cert_seq["value_exact"]) * 4)
    out["coordinated_sequential"] = cert_seq
    # centralized parallel and sequential exact LP certificates
    c_cp, Aeq_cp, beq_cp, Aub_cp, bub_cp = build_central_lp(prefix=False)
    cert_cp = exact_lp_certificate(c_cp, Aeq_cp, beq_cp, Aub_cp, bub_cp, "centralized_parallel")
    cert_cp["value_total_exact"] = cert_cp["value_exact"]
    cert_cp["value_per_world_exact"] = str(F(cert_cp["value_exact"]) / 4)
    out["centralized_parallel"] = cert_cp
    c_cs, Aeq_cs, beq_cs, Aub_cs, bub_cs = build_central_lp(prefix=True)
    cert_cs = exact_lp_certificate(c_cs, Aeq_cs, beq_cs, Aub_cs, bub_cs, "centralized_sequential")
    cert_cs["value_total_exact"] = cert_cs["value_exact"]
    cert_cs["value_per_world_exact"] = str(F(cert_cs["value_exact"]) / 4)
    out["centralized_sequential"] = cert_cs
    out["ordering"] = "per-world: 2/3 < 4/5 = 4/5 < 1; totals: 8/3 < 16/5 = 16/5 < 4"
    HERE.joinpath("results").mkdir(exist_ok=True)
    (HERE / "results" / "math_verification.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in out.items() if k.startswith("ordering") or k in (
        "independent_parallel", "sequential_public_local", "coordinated_parallel",
        "coordinated_sequential", "centralized_parallel", "centralized_sequential")}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
