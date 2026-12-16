"""D1-family inference metrics (D1 / E-V1 arms, D1 fifth-class ACTUAL_GATE, EDU-P1 incl. OULAD SENS).

Read-only: frozen modules are imported unchanged from worktrees/v21-p0p1 (ma.py, ma_d1.py, md.py, ab_exp.py are
byte-identical to v9-host-infer; actual_gate_arm.py and edu_*.py are frozen with their PREREGs). Each tree is
rebuilt deterministically with the frozen builders on the frozen seeds; no new experiment, no LLM/API.
Float64 joint weights from the frozen float tree (the frozen exact weights are used only by the builders).

Usage: python d1fam_infer.py d1|fifth|edu <procs>   -> ../raw/<mode>_slots.csv.gz, ../raw/<mode>_amp.json,
       ../raw/<mode>_union.csv.gz (union over protected views per (unit, sequence))
"""
from __future__ import annotations

import csv
import gzip
import json
import os
import random
import sys
import time
import traceback
from collections import defaultdict
from fractions import Fraction
from multiprocessing import Pool

ROOT = "/Users/MBP/Exp/CogniGuard/worktrees/v21-p0p1"
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from experiments.cogniguard_cgc4 import ab_exp as AB  # noqa: E402
from experiments.cogniguard_dual_followup_20261130 import md  # noqa: E402
from experiments.cogniguard_ma_dual_20261130 import ma, ma_d1  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infer_core as IC  # noqa: E402

OUT = os.path.join(HERE, "..", "raw")
MODE = None
D1_ARMS = ("IMMEDIATE", "OPD_UNI", "I_ONLY_IMM", "MD_IMM", "NO_COMB_IMM", "UNPROTECTED")
FIFTH_ARMS = ("IMMEDIATE", "ACTUAL_GATE")
FLAGS = {"I_ONLY_IMM": ("i_only",), "NO_COMB_IMM": ("no_comb",)}
GRAND = (0, 1, 2)


def build_unprot(ctx):
    """Copied from v18 finite/d1_export.py (derived UNPROTECTED arm: release the first option everywhere)."""
    T = ctx.T
    tree = [((y, ()), float(T.prior[y])) for y in ctx.Y]
    ex = {(y, ()): Fraction(float(T.prior[y])) for y in ctx.Y}
    trees = [tree]
    for t, ti in enumerate(ctx.seq):
        i = ctx.reqs[t]
        new, nex = [], {}
        u = ctx.types[ti][0]
        for ki, G in ctx.group(tree, (i,)).items():
            base = ma.agg(G)
            it = ("R", 0, u, 1.0, {y: {("R", AB.val(T, u, y)): 1.0} for y in base}, i)
            ma_d1.apply(ctx, G, ex, it, new, nex)
        tree, ex = new, nex
        trees.append(tree)
    return trees


class Enc:
    """Y-encoding: value sets relative to the requester's information set at that step (per tree)."""

    def __init__(self, ctx, trees):
        self.ctx, self.trees = ctx, trees
        self.base = {}
        self.cache = {}

    def vals(self, s, nd_pre, u):
        ctx = self.ctx
        r = ctx.reqs[s]
        if s not in self.base:
            self.base[s] = {k: sorted({y for (y, _), _ in g}) for k, g in ctx.group(self.trees[s], (r,)).items()}
        kk = ctx.key((r,), nd_pre)
        ck = (s, kk, u)
        if ck not in self.cache:
            self.cache[ck] = sorted({AB.val(ctx.T, u, y) for y in self.base[s][kk]}, key=repr)
        return self.cache[ck]

    def y(self, s, nd, u, o):
        if o[0] == "X" and u is None:
            return (None, "BOT")
        if o[0] == "R":
            return (u, frozenset([o[1]]))
        vals = self.vals(s, (nd[0], nd[1][:s]), u)
        if o[0] == "D":
            return (u, frozenset(v for i, v in enumerate(vals) if i % 2 == o[1]))
        return (u, frozenset(vals))


def view_levels(ctx, trees, c, cellmap, enc):
    T = ctx.T
    obs = [t for t in range(len(ctx.seq)) if ctx.reqs[t] in c]
    tot = sum(w for _, w in trees[0])
    L0 = defaultdict(lambda: defaultdict(float))
    for (y, _), w in trees[0]:
        L0[cellmap[y]][int(T.sidx[y])] += w / tot
    levels = [{(cl, ()): ((), (), dict(sd)) for cl, sd in L0.items()}]
    for k, t in enumerate(obs, 1):
        L = {}
        sds = defaultdict(lambda: defaultdict(float))
        for nd, w in trees[t + 1]:
            y, hist = nd
            key = (cellmap[y], tuple((s, hist[s]) for s in obs[:k]))
            if key not in L:
                L[key] = (tuple(hist[s][1][0] for s in obs[:k]),
                          tuple((s,) + enc.y(s, nd, hist[s][0], hist[s][1]) for s in obs[:k]))
            sds[key][int(T.sidx[y])] += w / tot
        levels.append({kk: (d, yy, dict(sds[kk])) for kk, (d, yy) in L.items()})
    return levels, obs


def literal_fn(ctx, c, cellmap, levels):
    T = ctx.T
    Lm = levels[-1]
    prior = {y: float(T.prior[y]) for y in ctx.Y}

    def lit(nk):
        dseq, yseq, _ = Lm[nk]
        out = defaultdict(float)
        for y in ctx.Y:
            if cellmap[y] != nk[0]:
                continue
            if all(d == "X" or AB.val(T, ye[1], y) in ye[2] for d, ye in zip(dseq, yseq)):
                out[int(T.sidx[y])] += prior[y]
        return out
    return lit


def analyze_tree(ctx, trees, views, protected, s_true, cellmaps, tau, meta, amps, arm):
    enc = Enc(ctx, trees)
    rows, flagsets = [], {}
    for c in views:
        levels, obs = view_levels(ctx, trees, c, cellmaps[c], enc)
        if not obs:
            continue
        r, amp = IC.analyze_slot(levels, tau, s_true, literal_fn(ctx, c, cellmaps[c], levels))
        r.update(meta)
        r.update({"view": "/".join(map(str, c)), "coalition_size": len(c), "protected": c in protected})
        rows.append(r)
        a = amps.setdefault(f"{arm}|{len(c)}", [{}, {}])
        IC.merge_hist(a[0], amp["o"])
        IC.merge_hist(a[1], amp["s"])
        if c in protected:
            flagsets[c] = (obs, amp["flags"])
    # union over protected views, per global final node (prior-weighted)
    final = trees[-1]
    tot = sum(w for _, w in final)
    u = 0.0
    for nd, w in final:
        y, hist = nd
        bad = False
        for c, (obs, fl) in flagsets.items():
            key = (cellmaps[c][y], tuple((s, hist[s]) for s in obs))
            if fl.get(key):
                bad = True
                break
        u += w * bad
    return rows, u / tot


def work_d1(args):
    seed, arms, mode = args
    t0 = time.time()
    try:
        inst = md.make(seed, 3, 2)
        if inst is None:
            return None
        T, x = inst["T"], inst["x"]
        s_true = int(T.sidx[x])
        rows, unions, amps = [], [], {}
        for tau in ma.TAUS:
            if any(AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values()):
                continue
            for arm in arms:
                ctx = ma_d1.Ctx(inst, tau, [0] * ma.H, FLAGS.get(arm, ()))
                cellmaps = dict(ctx.cell)
                cellmaps[GRAND] = {y: int(T.gid[inst["K0"][0] | inst["K0"][1] | inst["K0"][2], y]) for y in ctx.Y}
                for e in range(ma.E):
                    srng = random.Random(f"dual/seq/{seed}/{e}")
                    seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(ma.H)]
                    ctx.reset_seq(seq)
                    if arm == "UNPROTECTED":
                        trees = build_unprot(ctx)
                    elif arm == "ACTUAL_GATE":
                        trees = AG.build_act(ctx, x)[0]
                    else:
                        trees = ma_d1.build(ctx, arm, x)[0]
                    meta = {"source": mode, "arm": arm, "seed": seed, "tau": tau, "episode": e,
                            "structure": T.st.name}
                    rr, un = analyze_tree(ctx, trees, list(ctx.views) + [GRAND], list(ctx.views), s_true,
                                          cellmaps, tau, meta, amps, arm)
                    rows.extend(rr)
                    unions.append({"source": mode, "arm": arm, "seed": seed, "tau": tau, "episode": e,
                                   "union_cum_viol_rel": un})
        return seed, rows, unions, amps, time.time() - t0, None
    except Exception:
        return seed, [], [], {}, time.time() - t0, traceback.format_exc()


def work_edu(spec):
    kind, key = spec
    t0 = time.time()
    try:
        if kind == "EDU":
            scn, seed = key
            inst = EA.make_instance(scn, seed)
            taus = [t for t in RE.TAUS if RE.initial_ok(inst, t)]
            name = f"{scn}-{seed}"
        else:
            cfg, variant, counts = key
            inst = EA.sens_instance(cfg, {tuple(map(int, k)): v for k, v in counts.items()}, variant)
            scn, seed, taus = f"SENS_{variant}", cfg, list(RE.TAUS)
            name = f"{scn}-{cfg}"
        rows, unions, amps = [], [], {}
        seq = list(range(len(inst["types"])))
        for tau in taus:
            for arm in EDU_ARMS:
                ctx = EC.EduCtx(inst, tau, seq, EC.ARM_FLAGS[arm])
                trees, exs = EC.build_x(ctx, arm)
                cellmaps = {c: ctx.cell[c] for c in ctx.pviews}
                meta = {"source": "EDU", "scenario": scn, "unit": name, "arm": arm, "seed": seed, "tau": tau,
                        "episode": 0}
                rr, un = analyze_tree(ctx, trees, list(ctx.pviews), list(ctx.pviews), inst["sens"], cellmaps, tau,
                                      meta, amps, f"{scn}|{tau}|{arm}")
                rows.extend(rr)
                unions.append({"source": "EDU", "scenario": scn, "unit": name, "arm": arm, "tau": tau,
                               "union_cum_viol_rel": un})
        return name, rows, unions, amps, time.time() - t0, None
    except Exception:
        return str(key[:2]), [], [], {}, time.time() - t0, traceback.format_exc()


def edu_specs():
    """Env V22_EDU_SCN (comma list, default all + SENS) and V22_EDU_NSEED (first n seeds, default 500)."""
    scns = os.environ.get("V22_EDU_SCN", ",".join(EA.SCENARIOS) + ",SENS").split(",")
    nseed = int(os.environ.get("V22_EDU_NSEED", "500"))
    out = [("EDU", (scn, s)) for s in range(100000, 100000 + nseed) for scn in EA.SCENARIOS if scn in scns]
    if "SENS" in scns:
        joint = EA.oulad_joint()
        for cfg in sorted(joint):
            for v in ("SKEW", "UNIF"):
                out.append(("SENS", (cfg, v, {"".join(map(str, k)): c for k, c in joint[cfg].items()})))
    return out


def main(mode, procs, lo=None, hi=None):
    os.makedirs(OUT, exist_ok=True)
    if mode == "d1":
        jobs, fn = [(s, D1_ARMS, "D1") for s in range(200000, 200400)], work_d1
    elif mode == "fifth":
        jobs, fn = [(s, FIFTH_ARMS, "D1FIFTH") for s in range(520000, 521000)], work_d1
    else:
        jobs, fn = edu_specs(), work_edu
    if lo is not None:
        jobs = jobs[lo:hi]
    tag = mode if lo is None else f"{mode}_{lo}_{hi}"
    tag += os.environ.get("V22_TAG", "")
    fo = gzip.open(os.path.join(OUT, f"{tag}_slots.csv.gz"), "wt", newline="")
    fu = gzip.open(os.path.join(OUT, f"{tag}_union.csv.gz"), "wt", newline="")
    wo = wu = None
    amp_all, errors = {}, []
    t0 = time.time()
    with Pool(procs) as pool:
        for n, got in enumerate(pool.imap_unordered(fn, jobs, chunksize=1), 1):
            if got is None:
                continue
            key, rows, unions, amps, sec, err = got
            if err:
                errors.append({"key": str(key), "tb": err})
                print("ERROR", key, err[-300:], flush=True)
                continue
            if rows:
                if wo is None:
                    cols = sorted({k for r in rows for k in r})
                    wo = csv.DictWriter(fo, fieldnames=cols, extrasaction="ignore")
                    wo.writeheader()
                wo.writerows(rows)
            if unions:
                if wu is None:
                    wu = csv.DictWriter(fu, fieldnames=list(unions[0].keys()))
                    wu.writeheader()
                wu.writerows(unions)
            for k, (ao, as_) in amps.items():
                a = amp_all.setdefault(k, [{}, {}])
                IC.merge_hist(a[0], {str(z): v for z, v in ao.items()})
                IC.merge_hist(a[1], {str(z): v for z, v in as_.items()})
            if n % 10 == 0:
                print(n, len(jobs), key, round(sec, 1), round(time.time() - t0), flush=True)
    fo.close()
    fu.close()
    json.dump(amp_all, open(os.path.join(OUT, f"{tag}_amp.json"), "w"))
    json.dump(errors, open(os.path.join(OUT, f"{tag}_errors.json"), "w"))
    print("done", mode, len(jobs), "errors", len(errors), round(time.time() - t0), flush=True)


if __name__ == "__main__":
    MODE = sys.argv[1]
if MODE == "fifth" or os.environ.get("V22_MODE") == "fifth":
    from experiments.v21_theory_d1fifth import actual_gate_arm as AG  # noqa: E402
if MODE == "edu" or os.environ.get("V22_MODE") == "edu":
    from experiments.v21_edu_p1 import edu_assets as EA  # noqa: E402
    from experiments.v21_edu_p1 import edu_core as EC  # noqa: E402
    from experiments.v21_edu_p1 import run_edu as RE  # noqa: E402
    EDU_ARMS = tuple(a for a in EC.ARMS if a != "SEQ_CP")
if __name__ == "__main__":
    a = sys.argv[2:]
    main(MODE, int(a[0]), *(int(z) for z in a[1:3]))
