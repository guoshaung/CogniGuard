"""Round-3 theory checks (exact rational LPs via the frozen exact_bland simplex; float only for screening).

Model: one information set, uniform prior, worlds y; m options i, each with R_i (utility 1, reveals val_i(y)),
D_i (utility 1/2, reveals cls_i(y)); X (utility 0) shared by all options.  K rows: P(T = v | o) <= b_v (CG-C caps,
0 < p0 < 1); P rows: P(S = s | o) <= max(tau, V1(prior)); for EVERY output o of the alphabet (X included).

Method spaces (per information set):
  Pi_i      channels with support in {R_i, D_i, X}                       (one option's alphabet)
  B5        max_i max{U(x): x in Pi_i ∩ F_K ∩ F_P}                    (CG-C, exact LP per option)
  IND*_i    max U over conv(Opt_K,i ∪ Opt_P,i ∪ {R_i, D_i, X}) ∩ F     (whole optimal faces, any mixture)
  B4mix_i   max U over conv{R_i, D_i, X, v_K,i, v_P,i, CMB_i} ∩ F       (v = Bland vertices, CMB = per-world min)
  IND*_x    max U over conv(∪_i (Opt_K,i ∪ Opt_P,i ∪ {R_i, D_i}) ∪ {X}) ∩ F   (cross-option mixing)
  FULL      max U over channels on the union alphabet ∩ F                (joint LP across options)
Usage: python joint_theory_v3.py example | search N
"""
from __future__ import annotations

import json
import random
import sys
from fractions import Fraction as F

import numpy as np
from scipy.optimize import linprog

from common import HERE  # noqa: F401
import exact_bland as EB

THETA, LAM, BETA = F(3, 4), F(3), F(1, 2)
Z = F(0)


class Model:
    def __init__(self, T, S, vals, clss, tau, prior=None):
        n = len(T)
        self.n, self.T, self.S, self.m = n, T, S, len(vals)
        self.prior = prior or [F(1, n)] * n
        self.out = {y: [("R", i, vals[i][y]) for i in range(self.m)] + [("D", i, clss[i][y]) for i in range(self.m)]
                    + [("X",)] for y in range(n)}
        self.idx = {}
        for y in range(n):
            for o in self.out[y]:
                self.idx[(y, o)] = len(self.idx)
        self.N = len(self.idx)
        self.U = [Z] * self.N
        for (y, o), j in self.idx.items():
            self.U[j] = self.prior[y] * (1 if o[0] == "R" else (BETA if o[0] == "D" else 0))
        outs = sorted({o for y in range(n) for o in self.out[y]})
        self.K, self.P = [], []
        for v in sorted(set(T)):
            p0 = sum(self.prior[y] for y in range(n) if T[y] == v)
            if not 0 < p0 < 1:
                continue
            b = min(max(THETA, p0), LAM * p0)
            for o in outs:
                ys = [y for y in range(n) if (y, o) in self.idx]
                if any(T[y] == v for y in ys):
                    self.K.append({self.idx[(y, o)]: self.prior[y] * ((1 if T[y] == v else 0) - b) for y in ys})
        ms = {}
        for y in range(n):
            ms[S[y]] = ms.get(S[y], Z) + self.prior[y]
        thr = max(tau, max(ms.values()))
        for s in sorted(set(S)):
            for o in outs:
                ys = [y for y in range(n) if (y, o) in self.idx]
                if any(S[y] == s for y in ys):
                    self.P.append({self.idx[(y, o)]: self.prior[y] * ((1 if S[y] == s else 0) - thr) for y in ys})
        self.tau, self.thr = tau, thr

    def cols(self, i):
        """columns of option i's alphabet (None = union alphabet)."""
        return [j for (y, o), j in self.idx.items() if i is None or o[0] == "X" or o[1] == i]

    def det(self, i, kind):
        x = [Z] * self.N
        for y in range(self.n):
            x[self.idx[(y, next(o for o in self.out[y] if o[0] == kind and (kind == "X" or o[1] == i)))]] = F(1)
        return x


def dense(rows, N):
    M = np.zeros((len(rows), N))
    for r_, row in enumerate(rows):
        for j, v in row.items():
            M[r_, j] = float(v)
    return M


def lp(m, rows, cols, exact=True):
    """max U over channels supported on `cols` satisfying rows. Returns (value, x) exact (Bland) or float value."""
    cs = set(cols)
    rws = [{j: v for j, v in r.items() if j in cs} for r in rows]
    rws = [r for r in rws if r]
    eq = [{m.idx[(y, o)]: F(1) for o in m.out[y] if m.idx[(y, o)] in cs} for y in range(m.n)]
    pos = {j: k for k, j in enumerate(sorted(cs))}
    if not exact:
        res = linprog(-np.array([float(m.U[j]) for j in sorted(cs)]),
                      A_ub=dense([{pos[j]: v for j, v in r.items()} for r in rws], len(cs)) if rws else None,
                      b_ub=np.zeros(len(rws)) if rws else None,
                      A_eq=dense([{pos[j]: v for j, v in r.items()} for r in eq], len(cs)), b_eq=np.ones(m.n),
                      bounds=(0, None), method="highs")
        return -res.fun
    A = [[r.get(j, Z) for j in sorted(cs)] for r in rws]
    E = [[r.get(j, Z) for j in sorted(cs)] for r in eq]
    v, xs = EB.lp_max([m.U[j] for j in sorted(cs)], A, [Z] * len(A), E, [F(1)] * len(E))
    x = [Z] * m.N
    for j, k in pos.items():
        x[j] = xs[k]
    return v, x


def face_extreme(m, rows, cols, Uopt, target, sense):
    """exact max (sense=+1) or min (sense=-1) of coordinate `target` over the optimal face {x on cols, rows, U = Uopt}."""
    cs = sorted(set(cols))
    pos = {j: k for k, j in enumerate(cs)}
    rws = [[r.get(j, Z) for j in cs] for r in rows if any(j in pos for j in r)]
    wof = {j: y for (y, o), j in m.idx.items()}
    E = [[F(1) if wof[j] == y else Z for j in cs] for y in range(m.n)]
    E.append([m.U[j] for j in cs])
    b = [F(1)] * m.n + [Uopt]
    c = [Z] * len(cs)
    c[pos[target]] = F(sense)
    v, _ = EB.lp_max(c, rws, [Z] * len(rws), E, b)
    return sense * v


def mix_lp(m, gens, faces, float_only=False):
    """max U over conv(gens ∪ faces) ∩ F.  gens: fixed channels; faces: [(rows, cols, Uopt)] whole optimal faces
    (homogenised).  Exact unless float_only."""
    N = m.N
    nf = len(faces)
    # variable layout: [face copies (N each)] [lambda per face] [mu per gen]
    nv = nf * N + nf + len(gens)
    Aub, Aeq, beq = [], [], []

    def row(d):
        r = [Z] * nv
        for j, v in d.items():
            r[j] += v
        return r
    for k, (rows, cols, Uopt) in enumerate(faces):
        cs = set(cols)
        off = k * N
        for r in rows:
            Aub.append(row({off + j: v for j, v in r.items() if j in cs}))
        for j in range(N):
            if j not in cs:                                   # outside the face's alphabet: fixed to 0
                Aeq.append(row({off + j: F(1)}))
                beq.append(Z)
        for y in range(m.n):
            d = {off + m.idx[(y, o)]: F(1) for o in m.out[y] if m.idx[(y, o)] in cs}
            d[nf * N + k] = F(-1)
            Aeq.append(row(d))
            beq.append(Z)
        d = {off + j: m.U[j] for j in cs}
        d[nf * N + k] = -Uopt
        Aeq.append(row(d))
        beq.append(Z)
    for r in m.K + m.P:                                       # mixture satisfies the joint rows
        d = {}
        for j, v in r.items():
            for k in range(nf):
                d[k * N + j] = d.get(k * N + j, Z) + v
            for g, x in enumerate(gens):
                if x[j]:
                    d[nf * N + nf + g] = d.get(nf * N + nf + g, Z) + v * x[j]
        Aub.append(row(d))
    Aeq.append(row({**{nf * N + k: F(1) for k in range(nf)}, **{nf * N + nf + g: F(1) for g in range(len(gens))}}))
    beq.append(F(1))
    c = [Z] * nv
    for k in range(nf):
        for j in range(N):
            c[k * N + j] += m.U[j]
    for g, x in enumerate(gens):
        c[nf * N + nf + g] = sum((u * xx for u, xx in zip(m.U, x)), Z)
    if float_only:
        res = linprog(-np.array([float(v) for v in c]), A_ub=np.array([[float(v) for v in r] for r in Aub]),
                      b_ub=np.zeros(len(Aub)), A_eq=np.array([[float(v) for v in r] for r in Aeq]),
                      b_eq=np.array([float(v) for v in beq]), bounds=(0, None), method="highs")
        return -res.fun if res.status == 0 else None
    res = EB.lp_max(c, Aub, [Z] * len(Aub), Aeq, beq)
    return None if res is None else res[0]


def cmb(m, a, b):
    x = [Z] * m.N
    for y in range(m.n):
        rest = F(1)
        for o in m.out[y]:
            if o[0] == "X":
                continue
            j = m.idx[(y, o)]
            x[j] = min(a[j], b[j])
            rest -= x[j]
        x[m.idx[(y, ("X",))]] = rest
    return x


def certified(m, x):
    return all(sum((v * x[j] for j, v in r.items()), Z) <= 0 for r in m.K + m.P)


def analyse(m, exact=True):
    """all method values for one model (exact)."""
    out = {}
    per = []
    for i in range(m.m):
        cols = m.cols(i)
        UJ, xJ = lp(m, m.K + m.P, cols)
        UK, xK = lp(m, m.K, cols)
        UP, xP = lp(m, m.P, cols)
        C = cmb(m, xK, xP)
        det = [m.det(i, "R"), m.det(i, "D")]
        gens_b4 = det + [m.det(0, "X"), xK, xP, C]
        b3 = max([UJ * 0] + [sum((u * x for u, x in zip(m.U, g)), Z) for g in det + [m.det(0, "X"), C] if certified(m, g)])
        b4 = max([Z] + [sum((u * x for u, x in zip(m.U, g)), Z) for g in gens_b4 if certified(m, g)])
        b4mix = mix_lp(m, gens_b4, [])
        ind = mix_lp(m, det + [m.det(0, "X")], [(m.K, cols, UK), (m.P, cols, UP)])
        per.append({"B5_i": UJ, "UK": UK, "UP": UP, "B3_i": b3, "B4_i": b4, "B4mix_i": b4mix, "IND_i": ind,
                    "xK": xK, "xP": xP, "xJ": xJ})
    out["per_option"] = per
    out["B5"] = max(p["B5_i"] for p in per)
    out["B4mix_same"] = max(p["B4mix_i"] for p in per)
    out["IND_same"] = max(p["IND_i"] for p in per)
    out["B4"] = max(p["B4_i"] for p in per)
    out["B3"] = max(p["B3_i"] for p in per)
    if m.m > 1:
        gens = [m.det(i, k) for i in range(m.m) for k in ("R", "D")] + [m.det(0, "X")]
        faces = []
        for i in range(m.m):
            faces += [(m.K, m.cols(i), per[i]["UK"]), (m.P, m.cols(i), per[i]["UP"])]
        out["IND_cross"] = mix_lp(m, gens, faces)
        allg = gens + [p[k] for p in per for k in ("xK", "xP")] + [cmb(m, p["xK"], p["xP"]) for p in per]
        out["B4mix_cross"] = mix_lp(m, allg, [])
        out["FULL"] = lp(m, m.K + m.P, m.cols(None))[0]
    return out


# ------------------------------------------------------------------------------------------------ four-world example
def example():
    T, S = [1, 1, 2, 0], [1, 0, 1, 0]
    m = Model(T, S, [[0, 2, 2, 1]], [[0, 0, 0, 1]], F(3, 4))
    a = analyse(m)
    p = a["per_option"][0]
    rep = {"methods": {k: str(a[k]) for k in ("B5", "B3", "B4", "B4mix_same", "IND_same")},
           "UK": str(p["UK"]), "UP": str(p["UP"])}
    # full table of the joint optimum: every output, its probability, posteriors, certification
    xJ = p["xJ"]
    table = []
    outs = sorted({o for y in range(m.n) for o in m.out[y]})
    for o in outs:
        ys = [(y, xJ[m.idx[(y, o)]]) for y in range(m.n) if (y, o) in m.idx]
        mass = sum((m.prior[y] * q for y, q in ys), Z)
        row = {"output": str(o), "worlds": [f"y{y}:{q}" for y, q in ys if q], "P(o)": str(mass)}
        if mass:
            row["P(T|o)"] = {str(v): str(sum((m.prior[y] * q for y, q in ys if T[y] == v), Z) / mass) for v in set(T)}
            row["P(S|o)"] = {str(s): str(sum((m.prior[y] * q for y, q in ys if S[y] == s), Z) / mass) for s in set(S)}
        table.append(row)
    rep["joint_optimum_table"] = table
    rep["joint_optimum_certified"] = certified(m, xJ)
    rep["caps"] = {str(v): str(min(max(THETA, F(T.count(v), 4)), LAM * F(T.count(v), 4))) for v in set(T)}
    rep["privacy_thr"] = str(m.thr)
    # whole-face certificates: exact extreme values of the D0 coordinates over each optimal face
    j = {k: m.idx[(y, ("D", 0, 0))] for k, y in (("y0", 0), ("y1", 1), ("y2", 2))}
    cols = m.cols(0)
    rep["face_K"] = {f"{s}_{k}": str(face_extreme(m, m.K, cols, p["UK"], j[k], sg))
                     for k in j for s, sg in (("min", -1), ("max", 1))}
    rep["face_P"] = {f"{s}_{k}": str(face_extreme(m, m.P, cols, p["UP"], j[k], sg))
                     for k in j for s, sg in (("min", -1), ("max", 1))}
    rep["det_items_certified"] = {k: certified(m, m.det(0, k)) for k in ("R", "D", "X")}
    out = HERE / "results" / "joint_theory_v3_example.json"
    out.write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


# ------------------------------------------------------------------------------------------------ searches
def search(n_trials):
    rng = random.Random(20261222 + n_trials)
    found = {"B4mix_same>IND_same": None, "IND_same>B4mix_same": None, "IND_cross>B5": None,
             "B4mix_cross>B5": None, "FULL>B5": None}
    counts = {k: 0 for k in found}
    tried = 0
    for _ in range(n_trials):
        n = rng.choice([3, 4, 4, 5])
        mo = rng.choice([1, 1, 2, 2])
        T = [rng.randrange(3) for _ in range(n)]
        S = [rng.randrange(2) for _ in range(n)]
        vals = [[rng.randrange(n) for _ in range(n)] for _ in range(mo)]
        clss = [[v % 2 for v in vv] for vv in vals]
        tau = rng.choice([F(1, 2), F(2, 3), F(3, 4)])
        m = Model(T, S, vals, clss, tau)
        tried += 1
        try:
            a = analyse(m)
        except Exception:                                                   # noqa: BLE001
            continue
        rels = [("B4mix_same>IND_same", a["B4mix_same"], a["IND_same"]),
                ("IND_same>B4mix_same", a["IND_same"], a["B4mix_same"])]
        if mo > 1:
            rels += [("IND_cross>B5", a["IND_cross"], a["B5"]), ("B4mix_cross>B5", a["B4mix_cross"], a["B5"]),
                     ("FULL>B5", a["FULL"], a["B5"])]
        for k, x, y in rels:
            if x is not None and y is not None and x > y:
                counts[k] += 1
                if found[k] is None or n < found[k]["n"]:
                    found[k] = {"n": n, "options": mo, "T": T, "S": S, "vals": vals, "cls": clss, "tau": str(tau),
                                "lhs": str(x), "rhs": str(y),
                                "all": {kk: str(vv) for kk, vv in a.items() if kk != "per_option"}}
    rep = {"trials": tried, "counts": counts, "examples": found}
    (HERE / "results" / f"joint_theory_v3_search{n_trials}.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps({"trials": tried, "counts": counts}))
    for k, v in found.items():
        print(k, json.dumps(v)[:400])


if __name__ == "__main__":
    if sys.argv[1] == "example":
        example()
    else:
        search(int(sys.argv[2]))
