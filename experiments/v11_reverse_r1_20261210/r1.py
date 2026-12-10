"""X-R1 (reverse endpoint, offline, no language model): implementation of PREREG_R1_DRAFT.md v2, section 12.

Reused frozen code (imported, not modified): ma_d1 (Ctx, build, audit_exact, apply, exact_of_item, vmax_ex, agg_ex),
ma (menu via ma_d1), ab_exp.coarse_map / val, cogniguard_ksl.structures.Structure, mmfopd_uci.runner constants.
New code only: records -> Structure (world = merged record, secret = S, unit = field, prior = counts), instance
construction, baselines, candidate counts, reference classifier, B-line replay, reports.

Places where the draft does not fix a rule are marked PROVISIONAL and listed in ISSUES_R1.md; they are NOT decisions.
Raw CSV, per-user trajectories and the hash salt stay outside the repository (R1_DATA / R1_OUT).
"""

from __future__ import annotations

import csv
import hashlib
import itertools
import json
import math
import os
import random
import sys
import time
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_ksl.structures import Structure
from experiments.cogniguard_ma_dual_20261130 import ma, ma_d1

HERE = Path(__file__).parent
DATA = Path(os.environ.get("R1_DATA", "/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/r1/uci/x/student-por.csv"))
OUT = Path(os.environ.get("R1_OUT", "/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/r1"))
SHA_POR = "a7594a11d7771c0efe1a740824e0e833da9c4cad07c39a9766a874575563fb3f"

# constants of the frozen runner (experiments/mmfopd_uci/runner.py), asserted equal in selfcheck()
FIELDS = ("school sex age address famsize Pstatus Medu Fedu Mjob Fjob reason guardian traveltime studytime failures "
          "schoolsup famsup paid activities nursery higher internet romantic famrel freetime goout Dalc Walc health "
          "absences G1 G2 G3").split()
INPUT_FIELDS = [f for f in FIELDS if f != "G3"]
PRIVATE = {"health", "Dalc", "Walc", "romantic", "famrel", "Pstatus", "Medu", "Fedu", "Mjob", "Fjob", "guardian", "famsize"}
NUMERIC = {"age", "Medu", "Fedu", "traveltime", "studytime", "failures", "famrel", "freetime", "goout", "Dalc", "Walc",
           "health", "absences", "G1", "G2", "G3"}
S_DEF = {"health": lambda r: int(r["health"] <= 3), "romantic": lambda r: int(r["romantic"] == "yes"),
         "Pstatus": lambda r: int(r["Pstatus"] == "A"), "Dalc": lambda r: int(r["Dalc"] >= 2)}
S_RAW = {"health": ["health"], "romantic": ["romantic"], "Pstatus": ["Pstatus"], "Dalc": ["Dalc", "Walc"]}
TASKS = {"T1": lambda r: int(r["G3"] < 10), "T2": lambda r: int(r["G3"] < r["G1"]), "T3": lambda r: int(r["G3"] >= 14)}
TAUS = (0.6, 0.75, 0.9)
TOPK_K = (2, 3, 4)
DP_EPS = (0.5, 1, 2, 4, 8)
DP_DEN = 10 ** 6
N_REQ_FIELDS = 6
SPLIT_SEED = 20261210
SCORE = {"R": 1.0, "D": 0.5, "X": 0.0}


# ------------------------------------------------------------------------------------------------ data

def load():
    raw = DATA.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == SHA_POR, "student-por.csv hash mismatch"
    rows = list(csv.DictReader(raw.decode("utf-8").splitlines(), delimiter=";"))
    assert len(rows) == 649 and list(rows[0]) == FIELDS
    out = []
    for r in rows:
        d = {f: (int(str(v).strip('"')) if f in NUMERIC else v) for f, v in r.items()}
        out.append(d)
    return out


def disc(f, v):
    """Section 3 discretisation (fixed in advance)."""
    if f == "absences":
        return "0" if v == 0 else "1-5" if v <= 5 else "6-15" if v <= 15 else ">15"
    if f == "age":
        return "<=16" if v <= 16 else "17-18" if v <= 18 else ">=19"
    return v


def sendable(S):
    return [f for f in INPUT_FIELDS if f not in ("G1", "G2") and f not in S_RAW[S]]


def split_users(n=649):
    idx = list(range(n))
    random.Random(SPLIT_SEED).shuffle(idx)
    cut = round(0.6 * n)
    return sorted(idx[:cut]), sorted(idx[cut:])


def mutual_info(xs, ys):
    n = len(xs)
    cxy, cx, cy = {}, {}, {}
    for a, b in zip(xs, ys):
        cxy[(a, b)] = cxy.get((a, b), 0) + 1
        cx[a] = cx.get(a, 0) + 1
        cy[b] = cy.get(b, 0) + 1
    return sum(c / n * math.log(c * n / (cx[a] * cy[b])) for (a, b), c in cxy.items())


def field_lists(rows, pop, S):
    """Top-6 fields per task by mutual information with the task label, on population `pop` (ties: INPUT_FIELDS order)."""
    out = {}
    for t, lab in TASKS.items():
        ys = [lab(rows[i]) for i in pop]
        mi = [(mutual_info([disc(f, rows[i][f]) for i in pop], ys), -k, f) for k, f in enumerate(sendable(S))]
        out[t] = [(f, round(m, 6)) for m, _, f in sorted(mi, reverse=True)[:N_REQ_FIELDS]]
    return out


def witnesses(rows, pop, S):
    """Section 4: minimal field-name sets Q (|Q| <= 3) such that records in groups of size < 5 (grouped by the raw
    values of Q) are >= 20% of the population."""
    fs = sendable(S)
    n = len(pop)
    hit = []
    for size in (1, 2, 3):
        for Q in itertools.combinations(fs, size):
            if any(set(h) <= set(Q) for h in hit):
                continue
            g = {}
            for i in pop:
                key = tuple(disc(f, rows[i][f]) for f in Q)
                g[key] = g.get(key, 0) + 1
            if sum(c for c in g.values() if c < 5) >= 0.2 * n:
                hit.append(Q)
    return hit


# ------------------------------------------------------------------------------------------------ instance

class ZeroGid:
    """Stand-in for Tables.gid when no principal has prior knowledge (K0 = 0): one cell containing every world."""

    def __getitem__(self, key):
        assert key[0] == 0
        return 0


def make_instance(rows, pop, S, flists, wit, setting="O1", extra_units=()):
    """World = records of `pop` merged on (requested fields, S raw fields); prior = record counts (integers, so every
    exact weight is a count); secret = S; unit = field.  One step per (task, requested field), public order."""
    steps = [(t, f) for t in TASKS for f, _ in flists[t]]
    if extra_units:                                             # FULL+S: S raw fields appended to the first task
        k = len(flists["T1"])
        steps = steps[:k] + [("T1", f) for f in extra_units] + steps[k:]
    ufields = list(dict.fromkeys(f for _, f in steps))
    wf = ufields + [f for f in S_RAW[S] if f not in ufields]
    wmap, worlds, counts, members = {}, [], [], []
    for i in pop:
        w = tuple(disc(f, rows[i][f]) for f in wf) + (S_DEF[S](rows[i]),)
        if w not in wmap:
            wmap[w] = len(worlds)
            worlds.append(w)
            counts.append(0)
            members.append([])
        counts[wmap[w]] += 1
        members[wmap[w]].append(i)
    units = {f: (lambda j: lambda w: w[j])(j) for j, f in enumerate(ufields)}
    st = Structure(f"uci_por/{S}", "record", worlds, lambda w: w[-1], units, (), lambda g, s: float(g == s))
    svals = sorted({w[-1] for w in worlds})
    T = SimpleNamespace(st=st, units=ufields, prior=np.array(counts, float),
                        sidx=np.array([svals.index(w[-1]) for w in worlds]), svals=svals, gid=ZeroGid())
    task_names = list(TASKS)
    if setting == "O1":
        N, k, req = 1, 1, [0] * len(steps)
    elif setting == "O2":
        N, k, req = 3, 3, [task_names.index(t) for t, _ in steps]
    elif setting in ("O3_pseudonym", "O3_merged"):              # PROVISIONAL split: requests alternate between 2 pseudonyms
        N, k, req = 2, (1 if setting == "O3_pseudonym" else 2), [n % 2 for n in range(len(steps))]
    else:
        raise ValueError(setting)
    views = [c for r in range(1, k + 1) for c in itertools.combinations(range(N), r)]
    W = [frozenset(ufields.index(f) for f in Q) for Q in wit if set(Q) <= set(ufields)]
    inst = {"T": T, "x": 0, "types": [[ufields.index(f)] for _, f in steps], "q": [1 / len(steps)] * len(steps), "W": W,
            "N": N, "k": k, "views": views, "beta0": {c: {y: float(counts[y]) for y in range(len(worlds))} for c in views},
            "held0": tuple(frozenset() for _ in range(N)), "req": req, "K0": [0] * N}
    meta = {"steps": steps, "ufields": ufields, "wf": wf, "world_of": {i: wmap[tuple(disc(f, rows[i][f]) for f in wf) + (S_DEF[S](rows[i]),)] for i in pop},
            "members": members, "counts": counts, "n_worlds": len(worlds), "n_pop": len(pop)}
    return inst, meta


def prior_v1(inst):
    T = inst["T"]
    return ma_d1.vmax_ex(T, {y: Fraction(int(p)) for y, p in enumerate(T.prior)})


# ------------------------------------------------------------------------------------------------ channels

def ctx_for(inst, tau):
    return ma_d1.Ctx(inst, tau, list(range(len(inst["types"]))), ())


def run_cg(inst, tau, arm="IMMEDIATE"):
    ctx = ctx_for(inst, tau)
    trees, exs, decisions, _ = ma_d1.build(ctx, arm, ctx.Y[0])
    return ctx, trees, exs, decisions


def run_fixed(inst, tau, send):
    """Deterministic, history-independent baseline: step t sends the raw value iff send[t] (NONE / FULL / TOPK / FULL+S).
    The channel is put in the frozen tree format so that the frozen exact audit applies unchanged."""
    ctx = ctx_for(inst, tau)
    T = ctx.T
    tree = [((y, ()), float(T.prior[y])) for y in ctx.Y]
    ex = {(y, ()): Fraction(float(T.prior[y])) for y in ctx.Y}
    trees, exs = [tree], [ex]
    for t, ti in enumerate(ctx.seq):
        u = ctx.types[ti][0]
        ys = sorted({nd[0] for nd, _ in tree})
        M = {y: ({("R", AB.val(T, u, y)): 1.0} if send[t] else {("X",): 1.0}) for y in ys}
        it = ("R" if send[t] else "X", 0, u, 0.0, M, ctx.reqs[t])
        new, nex = [], {}
        ma_d1.apply(ctx, tree, ex, it, new, nex)
        tree, ex = new, nex
        trees.append(tree)
        exs.append(ex)
    return ctx, trees, exs, None


def audit(ctx, trees, exs):
    """Frozen exact audit (all views, all positive-probability branches, zero tolerance)."""
    res, comb = ma_d1.audit_exact(ctx, trees, exs, ctx.Y[0])
    return ({v: {k: r[k] for k in ("branches", "viol", "max_excess", "init_above_tau")} for v, r in res.items()},
            {"nodes": comb["nodes"], "viol": comb["viol"]})


def view_groups(ctx, tree, ex, c):
    """key of view c -> (exact belief over worlds, node list)."""
    g = {}
    for nd, _ in tree:
        b, nds = g.setdefault(ctx.key(c, nd), ({}, []))
        b[nd[0]] = b.get(nd[0], Fraction(0)) + ex[nd]
        nds.append(nd)
    return g


def coarse_members(ctx, trees, t):
    """For step t: requester information-set key -> {coarse class: [(value, weight)]} (frozen coarse_map on that set)."""
    T, i, u = ctx.T, ctx.reqs[t], ctx.types[ctx.seq[t]][0]
    out = {}
    for key, G in ctx.group(trees[t], (i,)).items():
        base = ma.agg(G)
        cm = AB.coarse_map(T, u, list(base))
        cls = {0: {}, 1: {}}
        for y, w in base.items():
            v = AB.val(T, u, y)
            cls[cm[v]][v] = cls[cm[v]].get(v, 0.0) + w
        out[key] = cls
    return out


def dp_plan(inst, eps):
    """k-ary randomized response per requested field; total epsilon per USER split evenly over the user's requests
    (draft section 6).  e^eps_q replaced by a rational within 1e-6, as in X-P."""
    T = inst["T"]
    n = len(inst["types"])
    plan = []
    for ti in range(n):
        u = inst["types"][ti][0]
        dom = sorted({AB.val(T, u, y) for y in range(len(T.prior))}, key=repr)
        ee = Fraction(math.exp(eps / n)).limit_denominator(DP_DEN) if len(dom) > 1 else Fraction(1)
        plan.append({"u": u, "dom": dom, "ee": ee})
    return plan


def dp_trajectory(inst, tau, plan, y_true, rng):
    """One sampled DP-RR trajectory of world y_true and its exact posterior audit for every view."""
    T = inst["T"]
    tau_q = Fraction(str(tau))
    reqs = inst["req"]
    hist = []
    bel = {c: {y: Fraction(int(p)) for y, p in enumerate(T.prior)} for c in inst["views"]}
    viol = {c: 0 for c in inst["views"]}
    v1 = {c: [ma_d1.vmax_ex(T, bel[c])] for c in inst["views"]}
    for t, p in enumerate(plan):
        u, dom, ee = p["u"], p["dom"], p["ee"]
        z = ee + len(dom) - 1
        tv = y_true(u) if callable(y_true) else AB.val(T, u, y_true)
        if tv not in dom:                                       # B line: value never seen in the reference set -> not provided
            hist.append((u, ("X",)))
            for c in inst["views"]:
                v1[c].append(v1[c][-1])
            continue
        o = tv if (len(dom) == 1 or rng.random() < float(ee / z)) else rng.choice([v for v in dom if v != tv])
        hist.append((u, ("N", o)))
        for c in inst["views"]:
            if reqs[t] in c:
                pre = v1[c][-1]
                bel[c] = {y: w * (ee if AB.val(T, u, y) == o else 1) for y, w in bel[c].items()}
                post = ma_d1.vmax_ex(T, bel[c])
                viol[c] += post > max(tau_q, pre)
                v1[c].append(post)
            else:
                v1[c].append(v1[c][-1])
    return hist, v1, viol


# ------------------------------------------------------------------------------------------------ classifier

class Encoder:
    """One-hot of the (discretised) sendable fields.  PROVISIONAL input rule for restricted views: raw value -> its
    indicator; 'not provided' -> all zeros; coarse value -> weighted mean indicator of the values in that coarse class."""

    def __init__(self, rows, pop, S):
        self.fields = sendable(S) + []
        self.cats = {f: sorted({disc(f, rows[i][f]) for i in pop}, key=repr) for f in self.fields}
        self.off, n = {}, 0
        for f in self.fields:
            for v in self.cats[f]:
                self.off[(f, v)] = n
                n += 1
        self.n = n

    def full(self, r):
        x = np.zeros(self.n)
        for f in self.fields:
            j = self.off.get((f, disc(f, r[f])))
            if j is not None:
                x[j] = 1
        return x

    def view(self, known):
        """known: {field: ("R", value) | ("D", [(value, weight)]) | absent}."""
        x = np.zeros(self.n)
        for f, (kind, v) in known.items():
            if f not in self.cats:
                continue
            if kind == "R":
                j = self.off.get((f, v))
                if j is not None:
                    x[j] = 1
            else:
                z = sum(w for _, w in v)
                for val, w in v:
                    j = self.off.get((f, val))
                    if j is not None:
                        x[j] += w / z
        return x


def fit_models(rows, pop, S, line):
    """Reference classifier (section 7): logistic regression, fixed seed, trained once on complete sendable fields.
    A line: 5-fold cross prediction on the 649 records.  B line: trained on the reference set only."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import KFold
    enc = Encoder(rows, pop, S)
    X = np.array([enc.full(rows[i]) for i in pop])
    models = {}
    for t, lab in TASKS.items():
        y = np.array([lab(rows[i]) for i in pop])
        if line == "A":
            fold_of = {}
            ms = []
            for k, (tr, te) in enumerate(KFold(5, shuffle=True, random_state=0).split(X)):
                ms.append(LogisticRegression(max_iter=5000, random_state=0).fit(X[tr], y[tr]))
                for j in te:
                    fold_of[pop[j]] = k
            models[t] = (ms, fold_of)
        else:
            models[t] = ([LogisticRegression(max_iter=5000, random_state=0).fit(X, y)], None)
    return enc, models


def predict(models, t, uid, x):
    ms, fold_of = models[t]
    m = ms[fold_of[uid]] if fold_of is not None else ms[0]
    return int(m.predict(x.reshape(1, -1))[0])


# ------------------------------------------------------------------------------------------------ per-user evaluation

def known_after(meta, ctx, hist, upto, cmem):
    """What the (single / coalition-of-all) downstream has accumulated after `upto` steps: best version of each field
    (raw > coarse > nothing).  PROVISIONAL: the task prediction uses everything received so far under the pseudonym."""
    known = {}
    for s in range(upto):
        o = hist[s][1]
        f = meta["steps"][s][1]                                  # the X item of the frozen menu carries u = None
        if o[0] in ("R", "N"):
            known[f] = ("R", o[1])
        elif o[0] == "D" and known.get(f, ("X",))[0] != "R":
            key = (0, tuple((q, e) for q, e in enumerate(hist[:s]) if ctx.reqs[q] == ctx.reqs[s]))
            known[f] = ("D", sorted(cmem[s][key][o[1]].items(), key=repr))
    return known


def task_ends(meta):
    ends, names = [], list(TASKS)
    for j, t in enumerate(names):
        ends.append(max(n for n, (tt, _) in enumerate(meta["steps"]) if tt == t) + 1)
    return dict(zip(names, ends))


def user_report(rows, uid, y, meta, ctx, trees, exs, enc, models, cmem, wit_units):
    """Exact expectation over the branches of world y (channel already built) of the per-user quantities."""
    T = ctx.T
    final, fex = trees[-1], exs[-1]
    mine = [(nd, fex[nd]) for nd, _ in final if nd[0] == y]
    z = sum(w for _, w in mine)
    ends = task_ends(meta)
    full = tuple(range(ctx.N))
    vfull = full if full in ctx.views else ctx.views[-1]
    groups_final = view_groups(ctx, final, fex, vfull)
    rep = {"branches": len(mine), "correct": {t: 0.0 for t in TASKS}, "score": 0.0, "cand_final": 0.0, "cand_lt5": 0.0,
           "witness": 0.0, "v1_final": 0.0}
    paths = []
    for nd, w in mine:
        p = float(w / z)
        hist = nd[1]
        for t, lab in TASKS.items():
            x = enc.view(known_after(meta, ctx, hist, ends[t], cmem))
            rep["correct"][t] += p * (predict(models, t, uid, x) == lab(rows[uid]))
        rep["score"] += p * sum(SCORE[o[0]] for _, o in hist) / len(hist)
        b, _ = groups_final[ctx.key(vfull, nd)]
        cand = sum(meta["counts"][yy] for yy in b)
        rep["cand_final"] += p * cand
        rep["cand_lt5"] += p * (cand < 5)
        rep["witness"] += p * any(any(wt <= ctx.holdings(nd, c) for wt in ctx.W) for c in ctx.views)
        rep["v1_final"] += p * float(ma_d1.vmax_ex(T, b))
        paths.append((p, hist))
    return rep, paths


def fmt_out(meta, s, o):
    f = meta["steps"][s][1]
    return f"{f}={o[1]}" if o[0] in ("R", "N") else f"{f}~粗化类{o[1]}" if o[0] == "D" else f"{f}:未提供"


def replay_heldout(rows, uid, S, meta, ctx, exs, decisions, rng):
    """B line: apply the mediator's policy (built on the reference set only) to a held-out user.  At each step the
    decision is looked up by the downstream-visible history.  PROVISIONAL rule for the mechanism row: reference worlds
    in that information set that agree with the user on S and on every field requested so far; none -> 'not provided'
    (fail closed); several -> their weight-averaged row.  A history that does not exist in the reference tree also
    gives 'not provided'."""
    T = ctx.T
    uv = {f: disc(f, rows[uid][f]) for f in meta["ufields"]}
    s = S_DEF[S](rows[uid])
    hist, fail, missing = (), 0, 0
    for t, ti in enumerate(ctx.seq):
        i, u = ctx.reqs[t], ctx.types[ti][0]
        key = (0, tuple((q, e) for q, e in enumerate(hist) if ctx.reqs[q] == i))
        it = decisions[t].get(key)
        o = ("X",)
        if it is None:
            missing += 1
        else:
            Mx = ma_d1.exact_of_item(ctx, it)
            sofar = {meta["ufields"][ctx.types[ctx.seq[q]][0]] for q in range(t + 1)}
            C = [(y, exs[t][(y, hist)]) for y in Mx if (y, hist) in exs[t] and T.st.worlds[y][-1] == s
                 and all(T.st.units[g](T.st.worlds[y]) == uv[g] for g in sofar)]
            if not C:
                fail += 1
            else:
                z = sum(w for _, w in C)
                row = {}
                for y, w in C:
                    for oo, p in Mx[y].items():
                        row[oo] = row.get(oo, Fraction(0)) + w * p / z
                outs = sorted((oo for oo, p in row.items() if p > 0), key=repr)
                o = rng.choices(outs, weights=[float(row[oo]) for oo in outs])[0]
        hist += ((u, o),)
    return hist, fail, missing
