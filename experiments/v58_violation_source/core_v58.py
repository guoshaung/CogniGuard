"""V58 core: re-evaluate SAVED policies under many target distributions.  No solving, no model calls, frozen code read-only.

A saved execution tree holds w(y, h) = prior(y) * mechanism(h | y).  Under a target q the weights are w * q(y) / prior(y);
caps, prior guesses and MAP answers are recomputed under q (same rules as v43 robust.audit and eval_v29.evaluate_v2).
`compiled(...)` stores the group structure once, `evaluate(Q)` handles all draws (columns) at once in floating point.
Excess counts as > d when it exceeds d + TOL.  `exact(...)` is the frozen rational audit, used for checking.
"""
from __future__ import annotations

import gzip
import hashlib
import importlib
import os
import pickle
import sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
sys.dont_write_bytecode = True
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
ROB = "R-CG-C[K=5,r=1/10]"
METHODS = ("V41-CG-C", ROB, "CG-C", "J2|IMM", "OCB-match", "NONE", "ALLX")
DEL = (0.0, 0.01, 0.05, 0.1)
TOL = 1e-9
COURSES = ("refactory", "introclass")
RUNS = {"refactory": "V58_RUNS_REFACTORY", "introclass": "V58_RUNS_INTROCLASS"}


class Course:
    """binds ONE course per process (the V56 binding patches the V49 generator in place)."""

    def __init__(self, name, stage="formal"):
        os.environ["V49_RUN_DIR"] = os.environ[RUNS[name]]
        self.name, self.stage, self.runs = name, stage, Path(os.environ[RUNS[name]])
        if name == "refactory":
            sys.path[:0] = [str(EXP.parent), str(EXP / "v49_real_programs")]
            self.R = importlib.import_module("run_v49b")
        else:
            sys.path[:0] = [str(EXP.parent), str(EXP / "v56_introclass")]
            self.R = importlib.import_module("run_v56").R
        self.R1, self.GV = self.R.R1, self.R.GV
        self.stream = self.R.STREAM[stage]
        self.dir = self.runs / "trees_tau_3-4" / self.stream / "trees"
        self.qs = self.GV.QUESTIONS

    def file(self, q, i):
        return self.dir / f"q{q}_{i}_3-4.pkl.gz"

    def margin(self):
        return [(q, i) for q in self.qs for i, L, _ in self.R.strata(q, self.stage)[0] if L == "margin"]

    def counts(self, q):
        """train and test counts of the classes seen in train; and the number of test submissions outside them."""
        a = self.GV.RealAsset(q)
        tr, _ = a.freq("train")
        te, n = a.freq("test")
        cl = sorted(tr)
        return cl, np.array([tr[v] for v in cl]), np.array([te.get(v, 0) for v in cl]), n - sum(te.get(v, 0) for v in cl)

    def unit(self, q, i):
        return Unit(self, q, i)


class Unit:
    def __init__(self, C, q, i):
        self.C, self.q, self.i = C, q, i
        self.inst, self.a, self.dr, self.worlds = C.GV.instance(q, i, layer=C.stream, tau=F(3, 4))
        d = pickle.load(gzip.open(C.file(q, i), "rb"))
        self.I = I = self.inst.I
        self.p = {y: F(I.prior[y]) for y in I.Y}
        R1 = C.R1
        self.test_cls, _ = R1.class_dist(self.a, self.dr, "test")
        self.train_cls, _ = R1.class_dist(self.a, self.dr, "train")
        qt = R1.world_prior(self.worlds, self.test_cls) if self.test_cls else None
        fam = list(self.a.progs)
        assert d["prior"] == self.p and d["test_prior"] == qt and d["tau"] == F(3, 4) == F(I.tau), (q, i)
        assert all(d["labels"][y]["BEH"] == repr(self.a.behaviour_class(w["th"], fam)) and d["labels"][y]["S"] == I.sec[y]
                   for y, w in enumerate(self.worlds)), (q, i)
        self.trees = {m: d["trees"][m] for m in METHODS if m != "ALLX"}
        self.trees["ALLX"] = R1.EV.const_trees(self.inst, R1.CG.XOUT)
        self.sup = list(self.dr["support"])
        self.wcls = np.array([self.sup.index(w["xT"]) for w in self.worlds])
        self._c = {}

    def Q(self, cls):
        """class distributions (S x support) -> world weights (n_worlds x S): th uniform on the 12 pairs."""
        cls = np.asarray(cls, float)
        cls = cls / cls.sum(1, keepdims=True)
        return cls[:, self.wcls].T / 12

    def ev(self, m, cls):
        if m not in self._c:
            self._c[m] = compiled(self, self.trees[m])
        return evaluate(self._c[m], self.Q(cls))

    def exact(self, m, cls):
        """frozen rational evaluation; cls: list of Fraction over the support."""
        R1, RB = self.C.R1, self.C.R1.RB
        z = sum(cls)
        q = R1.world_prior(self.worlds, {v: x / z for v, x in zip(self.sup, cls)})
        tr = R1.reweight(self.trees[m], self.p, q)
        it = R1.shifted(self.inst, q)
        snap = R1.snapshot_from_old(self.inst)
        old, RB.DELTAS = RB.DELTAS, (F(0), F(1, 100), F(5, 100), F(1, 10))
        try:
            au = R1.rb_audit(snap, [{(y, h): w for (y, h), w in t.items()} for t in tr], tuple(q[y] for y in range(len(q))))
        finally:
            RB.DELTAS = old
        me = R1.metrics(it, tr)
        out = {f"{a}_{d:g}": au[f"{b}_mass_gt_{d}"] for a, b in (("cap", "cap"), ("priv", "priv"), ("any", "joint")) for d in DEL}
        out.update(SU=me["SU_task"] if me["coverage"] else None, SSU=me["SSU_viol_task"] if me["coverage"] else None,
                   cap_v29=me["R_C0.75x3:viol"], priv_v29=me["PVR"])
        return out


def ids(keys):
    m = {}
    return np.array([m.setdefault(k, len(m)) for k in keys]), list(m)


def onehot(g, n):
    M = np.zeros((n, len(g)))
    M[g, np.arange(len(g))] = 1
    return M


def compiled(U, trees):
    from km2 import km2_key
    I, inst = U.I, U.inst
    EV = U.C.R1.EV
    nY = len(I.Y)
    H = len(trees) - 1
    vs = EV._vsets(inst)
    Yv = np.array([[y in ys for y in range(nY)] for _, _, ys in vs], float)                       # targets x worlds
    lev = []
    for t in range(H + 1):
        nd = [k for k, w in trees[t].items() if w]
        lev.append({"nd": nd, "ix": {k: j for j, k in enumerate(nd)}, "y": np.array([y for y, _ in nd]),
                    "m": np.array([float(trees[t][k] / U.p[k[0]]) for k in nd])})
    cap, priv, judge = [], [], []
    for t in range(1, H + 1):
        L = lev[t]
        for c in I.views_comb:
            keys = [km2_key(I, c, k) for k in L["nd"]]
            g, uk = ids(keys)
            cy, cells = ids([km2_key(I, c, (y, ()))[0] for y in range(nY)])
            gc = np.array([cells.index(k[0]) for k in uk])
            G = onehot(g, len(uk))
            cap.append((t, g, G, np.stack([G * Yv[v][L["y"]] for v in range(len(vs))]), onehot(cy, len(cells)), gc))
        r = I.types[inst.seq[t - 1]][0]
        P = lev[t - 1]
        for c in I.views_prob:
            if r not in c:
                continue
            kn = [I.key(c, k) for k in L["nd"]]
            kp = [I.key(c, (y, h[:-1])) for y, h in L["nd"]]
            g, uk = ids(kn)
            gp, up = ids([I.key(c, k) for k in P["nd"]])
            par = np.zeros(len(uk), int)
            for j, k in enumerate(kp):
                par[g[j]] = up.index(k)
            S = sorted(set(I.sec.values()) if isinstance(I.sec, dict) else set(I.sec))
            s1 = np.array([S.index(I.sec[y]) for y in L["y"]])
            s0 = np.array([S.index(I.sec[y]) for y in P["y"]])
            G, G0 = onehot(g, len(uk)), onehot(gp, len(up))
            priv.append((t, g, par, np.stack([G * (s1 == s) for s in range(len(S))]), np.stack([G0 * (s0 == s) for s in range(len(S))])))
        us = [u for u in I.types[inst.seq[t - 1]][1] if u in EV.own_units(inst, r) and u in I.val]
        if us:
            g, uk = ids([I.key((r,), k) for k in L["nd"]])
            G = onehot(g, len(uk))
            tab = []
            for u in us:
                vid, vals = ids([I.val[u][y] for y in L["y"]])
                tab.append((vid, np.stack([G * (vid == v) for v in range(len(vals))])))
            judge.append((t, g, tab))
    leaves = lev[H]["nd"]
    anc = [None] + [np.array([lev[t]["ix"][(y, h[:t])] for y, h in leaves]) for t in range(1, H + 1)]
    return {"lev": lev, "Yv": Yv, "cap": cap, "priv": priv, "judge": judge, "anc": anc, "tau": float(I.tau), "H": H}


def evaluate(K, Q):
    lev, H = K["lev"], K["H"]
    W = [L["m"][:, None] * Q[L["y"]] for L in lev]
    n = Q.shape[1]
    ex = {"cap": [np.full(w.shape, -np.inf) for w in W], "priv": [np.full(w.shape, -np.inf) for w in W]}
    with np.errstate(invalid="ignore", divide="ignore"):
        for t, g, G, GV, C, gc in K["cap"]:
            z = G @ W[t]
            q = GV @ W[t] / z                                                                    # targets x groups x draws
            p0 = np.stack([(C * v) @ Q for v in K["Yv"]]) / (C @ Q)                               # targets x cells x draws
            u = np.minimum(np.maximum(.75, p0), 3 * p0)
            d = q - u[:, gc]
            d[~((p0 > 1e-12) & (p0 < 1 - 1e-12) & (u < 1 - 1e-12))[:, gc] | ~(z > 0)[None].repeat(len(q), 0)] = -np.inf
            ex["cap"][t] = np.maximum(ex["cap"][t], d.max(0)[g])
        for t, g, par, G1, G0 in K["priv"]:
            a, b = G1 @ W[t], G0 @ W[t - 1]
            v1, v0 = a.max(0) / a.sum(0), b.max(0) / b.sum(0)
            d = v1 - np.maximum(K["tau"], v0[par])
            ex["priv"][t] = np.maximum(ex["priv"][t], np.where(a.sum(0) > 0, d, -np.inf)[g])
        leaf = {k: np.max([v[t][K["anc"][t]] for t in range(1, H + 1)], axis=0) for k, v in ex.items()}
        leaf["any"] = np.maximum(leaf["cap"], leaf["priv"])
        w = W[H]
        out = {f"{k}_{d:g}": (w * (v > d + TOL)).sum(0) for k, v in leaf.items() for d in DEL}
        out["mass"] = w.sum(0)
        if not K["judge"]:
            out["SU"] = out["SSU"] = np.full(n, np.nan)
            return out
        acc = 0
        for t, g, tab in K["judge"]:
            s = 0
            for vid, GV in tab:
                pv = GV @ W[t]                                                                   # values x groups x draws
                top = pv >= pv.max(0) - TOL * pv.sum(0)
                s = s + (top[vid, g] / top.sum(0)[g])
            acc = acc + (s / len(tab))[K["anc"][t]]
        U = acc / len(K["judge"])
        out["SU"] = (w * U).sum(0)
        out["SSU"] = (w * U * (leaf["any"] <= TOL)).sum(0)
    return out


def rng(*key):
    return np.random.default_rng(int.from_bytes(hashlib.sha256("/".join(map(str, ("v58", *key))).encode()).digest()[:8], "big"))


SCEN = {"main": (0.5, False), "alpha0.1": (0.1, False), "alpha1": (1.0, False), "pooled": (0.5, True)}


def draws(C, q, scen, S):
    """theta ~ Dirichlet(counts + alpha) over the classes seen in train; f = frequencies of n simulated test submissions."""
    al, pooled = SCEN[scen]
    cl, tr, te, _ = C.counts(q)
    g = rng(C.name, C.stage, q, scen)
    th = g.dirichlet((tr + te if pooled else tr) + al, size=S)
    n = int(te.sum())
    f = np.array([g.multinomial(n, x / x.sum()) for x in th])
    return cl, th, f, n
