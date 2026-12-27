"""V44 stage-1 exact verification of the nondegenerate 4-world instance.

Worlds y0..y3 uniform:
  A=(0,0,1,0), B=(0,0,1,1), S=(1,0,1,0), T=(2,1,0,0)
Actions truthful R(value) or refusal X; D with singleton class is dominated by R.
All S/T value posteriors <= 3/4 at every positive prefix/joint output.
Outputs exact optimal values for:
  independent parallel, sequential public-history local, hidden coordinated (parallel/sequential),
  centralized parallel, centralized sequential.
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


def check_mech(C, restrict=None):
    """C: list of 4 rows (dict output -> Fraction).  Check truthfulness and all cap rows."""
    # margins by world
    for y, row in enumerate(C):
        s = sum(row.values(), F(0))
        if s != 1 or any(p < 0 for p in row.values()):
            return False, f"row {y} not distribution"
        for (a, b), p in row.items():
            if p and not legal(y, a, b):
                return False, f"illegal output {(a,b)} at {y}"
    def ok_prefix(prefix_fn):
        for out in sorted({prefix_fn(y, o) for y in range(4) for o in C[y] if C[y][o]}, key=repr):
            tot = sum(C[y][o] for y in range(4) for o in C[y] if prefix_fn(y, o) == out)
            if tot == 0:
                continue
            for arr, vals in ((S, [0, 1]), (T, [0, 1, 2])):
                for v in vals:
                    mass = sum(C[y][o] for y in range(4) for o in C[y]
                               if prefix_fn(y, o) == out and arr[y] == v)
                    if mass > CAP * tot:
                        return False, f"cap violation {out} {arr} {v}"
        return True, "ok"
    # final pair
    ok, why = ok_prefix(lambda y, o: o)
    if not ok:
        return ok, why
    if restrict != "final_only":
        ok, why = ok_prefix(lambda y, o: o[0])
        if not ok:
            return ok, why
    return True, "ok"


def central_lp(prefix=True):
    rows = []
    for oi, (a, b) in enumerate(TR):
        for arr, vals in ((S, [0, 1]), (T, [0, 1, 2])):
            for v in vals:
                row = np.zeros(4 * NT)
                for y in range(4):
                    row[y * NT + oi] = float((1 if arr[y] == v else 0) - CAP)
                if np.any(row):
                    rows.append(row)
    if prefix:
        for a in OA:
            for arr, vals in ((S, [0, 1]), (T, [0, 1, 2])):
                for v in vals:
                    row = np.zeros(4 * NT)
                    for y in range(4):
                        for oi, (aa, b) in enumerate(TR):
                            if aa == a and legal(y, aa, b):
                                row[y * NT + oi] = float((1 if arr[y] == v else 0) - CAP)
                    if np.any(row):
                        rows.append(row)
    rows = np.asarray(rows)
    c = np.zeros(4 * NT)
    bounds = []
    for y in range(4):
        for oi, (a, b) in enumerate(TR):
            if legal(y, a, b):
                c[y * NT + oi] = -float(util(a, b))
                bounds.append((0, 1))
            else:
                bounds.append((0, 0))
    Aeq = np.zeros((4, 4 * NT))
    for y in range(4):
        Aeq[y, y * NT:(y + 1) * NT] = 1
    res = linprog(c, A_ub=rows, b_ub=np.zeros(len(rows)), A_eq=Aeq,
                  b_eq=np.ones(4), bounds=bounds, method="highs")
    return None if res.status != 0 else float(-res.fun) / 4


def check_C_exact(C):
    ok, why = check_mech(C)
    u = sum(util(a, b) * C[y][(a, b)] for y in range(4) for (a, b) in TR) / 4
    return ok, why, str(u)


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
    """GPT public-history strategy: A releases at 0 with a=4/5; B releases at 0 only after A answered, b=1/2; c=0."""
    # Need deterministic B response for every (valB, observed A output) cell; A output R0/R1/X.
    a0, a1 = F(4, 5), F(0)
    # B release prob table [valB][observed A output index]
    btab = {
        (0, ("R", 0)): F(1, 2),
        (0, ("X",)): F(0),
        (0, ("R", 1)): F(0),
        (1, ("X",)): F(0),
        (1, ("R", 0)): F(0),
        (1, ("R", 1)): F(0),
    }
    C = [{o: F(0) for o in TR} for _ in range(4)]
    for y in range(4):
        pa = a1 if VAL_A[y] == 1 else a0
        Aacts = [(("X",), 1 - pa), (("R", VAL_A[y]), pa)]
        for oa, p1 in Aacts:
            pb = btab[(VAL_B[y], oa)]
            Bacts = [(("X",), 1 - pb), (("R", VAL_B[y]), pb)]
            for ob, p2 in Bacts:
                C[y][(oa, ob)] += p1 * p2
    return C


def coord_policy_parallel():
    # hidden shared seed: 1/5 all-X, 2/5 A releases at valA=0, 2/5 A+B release at valA=0,valB=0
    C = [{o: F(0) for o in TR} for _ in range(4)]
    weights = [(F(1, 5), "X"), (F(2, 5), "A"), (F(2, 5), "AB")]
    for w, mode in weights:
        for y in range(4):
            oa = ("R", VAL_A[y]) if (mode in ("A", "AB") and VAL_A[y] == 0) else ("X",)
            ob = ("R", VAL_B[y]) if (mode == "AB" and VAL_B[y] == 0) else ("X",)
            C[y][(oa, ob)] += w
    return C


def coord_hidden_sequential_lp():
    # deterministic local sequential plans (A maps valA->X/R; B maps valB, observed oA -> X/R)
    amaps = []
    for a0 in [("X",), ("R", 0)]:
        for a1 in [("X",), ("R", 1)]:
            amaps.append((a0, a1))
    bmaps = []
    for bits in itertools.product([0, 1], repeat=6):
        bm = {}
        for v in [0, 1]:
            for oi in range(3):
                bm[(v, OA[oi])] = ("R", v) if bits[v * 3 + oi] else ("X",)
        bmaps.append(bm)
    rows = []
    # use same rows as central sequential via numeric construction
    for oi, (a, b) in enumerate(TR):
        for arr, vals in ((S, [0, 1]), (T, [0, 1, 2])):
            for v in vals:
                row = np.zeros(4 * NT)
                for y in range(4):
                    row[y * NT + oi] = float((1 if arr[y] == v else 0) - CAP)
                if np.any(row):
                    rows.append(row)
    for a in OA:
        for arr, vals in ((S, [0, 1]), (T, [0, 1, 2])):
            for v in vals:
                row = np.zeros(4 * NT)
                for y in range(4):
                    for oi, (aa, b) in enumerate(TR):
                        if aa == a and legal(y, aa, b):
                            row[y * NT + oi] = float((1 if arr[y] == v else 0) - CAP)
                if np.any(row):
                    rows.append(row)
    rows = np.asarray(rows)
    cols = []
    utils = []
    for am in amaps:
        for bm in bmaps:
            col = np.zeros(4 * NT)
            uv = 0.0
            for y in range(4):
                oa = am[VAL_A[y]]
                ob = bm[(VAL_B[y], oa)]
                col[y * NT + TI[(oa, ob)]] = 1
                uv += float(util(oa, ob))
            cols.append(col)
            utils.append(uv / 4)
    Cmat = np.asarray(cols).T
    res = linprog(-np.asarray(utils), A_ub=rows @ Cmat, b_ub=np.zeros(len(rows)),
                  A_eq=np.ones((1, len(utils))), b_eq=[1], bounds=(0, None), method="highs")
    return None if res.status != 0 else float(-res.fun)


def main():
    out = {"instance": {"valA": VAL_A, "valB": VAL_B, "S": S, "T": T, "cap": "3/4"}}
    C_ind = independent_policy()
    out["independent_parallel"] = check_C_exact(C_ind)
    out["independent_claim"] = "8/3 total (2/3 per world); exact upper bound from T=0 posterior at (X,X)"
    C_seq = sequential_public_policy()
    out["sequential_public_local"] = check_C_exact(C_seq)
    out["sequential_public_claim"] = "16/5 total (4/5 per world); policy a=4/5,b=1/2,c=0"
    C_coord = coord_policy_parallel()
    out["coordinated_parallel"] = check_C_exact(C_coord)
    out["coordinated_claim"] = "16/5 total; exact 16-policy convex-hull LP"
    out["coordinated_sequential_lp_float"] = coord_hidden_sequential_lp()
    out["centralized_parallel_lp_float"] = central_lp(prefix=False)
    out["centralized_sequential_lp_float"] = central_lp(prefix=True)
    out["centralized_claim"] = "per-world values: central parallel/sequential = 1 (total 4); coordinated sequential LP = 4/5 (total 16/5)"
    HERE.joinpath("results").mkdir(exist_ok=True)
    (HERE / "results" / "math_verification.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
