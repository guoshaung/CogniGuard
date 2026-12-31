"""V57 stage 0 (offline, no model call): one DEV instance per unit.  Usage: stage0_v57.py <worker>  (atomic claims)
env: V49_BANK, V57_RUN_DIR (outside the repository).

Along CG-C's own tree (requester information sets = the states CogniGuard visits) every state is solved four times with
the unchanged v27 menu and the exact certification of the policy CG-C:
  joint   : mode 'joint'  privacy bound + reconstruction check + recovery caps (the CG-C decision itself)
  no_know : mode 'prob'   recovery caps AND reconstruction check removed
  no_priv : mode 'comb'   privacy bound removed
  none    : neither       (refusal, complete, degraded and LP items without constraints)
The removal concerns the current decision only; the state is the one reached by CG-C.
co-binding   : u(no_know) - u(joint) > 1e-9 and u(no_priv) - u(joint) > 1e-9
masked       : neither removal alone helps, removing both does (reported separately, not in G1)
It also exports the full output distribution of CG-C and of B4mix-same at these states (sep_baselines.per_decision keeps
utilities only) and checks both utilities row by row against the unchanged per_decision (tolerance 1e-9).
"""
from __future__ import annotations

import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[_k] = "1"
import gzip  # noqa: E402
import json  # noqa: E402
import pickle  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402
from collections import defaultdict  # noqa: E402
from dataclasses import replace  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_v57 as G7  # noqa: E402
import run_v49 as R1  # noqa: E402
import run_v49b as RB9  # noqa: E402

assert R1.GV is G7.GV
SB, CG, A, FA, M = R1.SB, R1.CG, R1.A, R1.SB.FA, R1.SB.M
RUN = Path(os.environ["V57_RUN_DIR"]).expanduser()
EPS = F(1, 10 ** 9)
ROB = tuple(json.loads((HERE.parent / "v49_real_programs/ROBUST_FROZEN_V49B.json").read_text())["chosen"])
ROB = (ROB[0], F(ROB[1]))
METHODS = ("NONE", "J2|IMM", "B4mix-same", "CG-C", "R-CG-C", "V41-CG-C")
OFFLINE = ("K2|IMM", "P|IMM", "ALLX")          # offline only: knowledge caps only, privacy only, refuse all
S0 = "stage0_v2"                              # the first dev files (stage0/) lack the per-world mechanisms


def dist(I, G, ex):
    """exact output distribution of a mechanism at a state."""
    base = I.agg(G)
    z = sum(base.values())
    d = defaultdict(F)
    for y, w in base.items():
        for o, p in ex[y].items():
            if p:
                d[o] += w * p / z
    return dict(d)


def states(inst):
    okey = SB._okey()
    cfg = M.cfg_main()
    ctx = A.Ctx(inst)
    out, st = [], defaultdict(float)
    fst = {k: FA.FStats() for k in ("joint", "prob", "comb", "none")}

    def chooser(G, ti):
        items = FA.menu(ctx, G, ti, cfg, fst["joint"], FA.FAST)
        best = SB._best(items, okey)
        u = {"joint": best[3]}
        for tag, mode in (("no_know", "prob"), ("no_priv", "comb"), ("none", "none")):
            its = FA.menu(ctx, G, ti, replace(cfg, mode=mode), fst[mode], FA.FAST)
            u[tag] = max(it[3] for it in its)
        b4 = SB._best(SB.menus(ctx, G, ti, st)["B4mix-same"], okey)
        r = ctx.I.types[ti][0]
        t = len(next(iter(G))[1])
        own = {tuple((s, o) for s, (rr, o) in enumerate(h) if rr == r) for (_, h) in G}
        assert len(own) == 1, "a state is one requester information set"
        out.append({"t": t, "r": r, "mass": sum(G.values()), "u": u, "b4": b4[3], "kind": best[0], "b4_kind": b4[0],
                    "own": next(iter(own)), "cg_dist": dist(ctx.I, G, best[6]), "b4_dist": dist(ctx.I, G, b4[6]),
                    "base": dict(ctx.I.agg(G)), "cg_ex": {y: dict(best[6][y]) for y in ctx.I.agg(G)}, "b4_ex": {y: dict(b4[6][y]) for y in ctx.I.agg(G)}})
        return best
    with CG.using(CG.MAIN, CG.Stats()):
        trees, _ = FA.build_rec(ctx, inst.seq, cfg, chooser, FA.FStats())
    lv = {k: {a: int(b) for a, b in v.level.items()} for k, v in fst.items()}
    return out, trees, lv


def robust(inst, a, dr, worlds, q, i, cand):
    snap = R1.snapshot_from_old(inst, name=f"v57/{q}/{i}")
    n = len(snap.prior)
    ref, _ = R1.class_dist(a, dr, "train")
    refv = R1.vec(n, worlds, ref)
    cp = None
    if cand:
        _, cl = R1.candidates(a, dr, worlds, cand[0], cand[1], q, i)
        cp = [refv] + [R1.vec(n, worlds, c) for c in cl]
    trees, _, _ = R1.RB.plan(snap, refv, cp, R1.RB.CG)
    return trees, R1.rb_audit(snap, trees, refv)


def unit(q, i, v0, stage="dev"):
    inst, a, dr, worlds = G7.instance(q, i, stage)
    c0 = time.process_time()
    rows, cg_trees, levels = states(inst)
    t_states = time.process_time() - c0
    log, _ = SB.per_decision(inst)
    assert len(log) == len(rows)
    dev = 0.0
    for x, y in zip(rows, log):
        assert x["t"] == y["t"] and abs(float(x["mass"]) - y["mass"]) < 1e-12
        dev = max(dev, abs(float(x["u"]["joint"]) - y["B5"]), abs(float(x["b4"]) - y["B4mix-same"]))
    trees, cpu, aud = {}, {}, {}
    for m in METHODS:
        c0 = time.process_time()
        if m in ("NONE", "J2|IMM", "CG-C"):
            trees[m] = R1.R29.run_arm(inst, m)[1]["trees"]
        elif m == "B4mix-same":
            trees[m] = SB.run_method(inst, m)[0]
        else:
            trees[m], aud[m] = robust(inst, a, dr, worlds, q, i, ROB if m == "R-CG-C" else None)
        cpu[m] = time.process_time() - c0
    assert {k: v for k, v in trees["CG-C"][-1].items() if v} == {k: v for k, v in cg_trees[-1].items() if v}
    off = {m: (R1.EV.const_trees(inst, CG.XOUT) if m == "ALLX" else R1.R29.run_arm(inst, m)[1]["trees"]) for m in OFFLINE}
    met = {m: RB9.metrics(inst, t) for m, t in {**trees, **off}.items()}
    p = dict(inst.I.prior)
    tcls, _ = R1.class_dist(a, dr, "test")
    qt = R1.world_prior(worlds, tcls)                      # view of the test part (>= 5 submissions by selection)
    it = R1.shifted(inst, qt)
    met_t = {m: RB9.metrics(it, R1.reweight(t, p, qt)) for m, t in {**trees, **off}.items()}
    d = {"q": q, "i": i, "V0": str(v0), "rows": rows, "levels": levels, "check_max_abs": dev, "cpu": cpu,
         "cpu_states": t_states, "metrics": met, "metrics_test": met_t, "test_prior": qt, "audit": aud, "beta": str(inst.I.beta),
         "seq": [(inst.I.types[ti][0], tpl["template"]) for ti, tpl in zip(inst.seq, inst.meta["requests"])],
         "options": [inst.I.types[ti][1] for ti in inst.seq],
         "own_units": {r: sorted(R1.EV.own_units(inst, r)) for r in (0, 1)}, "trees": trees}
    f = RUN / S0 / f"{stage}_q{q}_{i}.pkl.gz"
    with gzip.open(f.with_suffix(".tmp"), "wb") as g:
        pickle.dump(d, g)
    f.with_suffix(".tmp").replace(f)                       # atomic: the host runner may already be waiting for it
    return d


def main():
    w, stage = sys.argv[1], (sys.argv[2:] or ["dev"])[0]
    import freeze_v57
    freeze_v57.need(stage)
    cd = RUN / S0 / f"claims_{stage}"
    cd.mkdir(parents=True, exist_ok=True)
    for q, i, v0 in sorted(G7.units(stage), key=lambda x: (x[1], x[0])):
        try:
            os.close(os.open(cd / f"q{q}_{i}", os.O_CREAT | os.O_EXCL))
        except FileExistsError:
            continue
        c0 = time.process_time()
        try:
            d = unit(q, i, v0, stage)
            print(w, q, i, "ok states", len(d["rows"]), "check", d["check_max_abs"], round(time.process_time() - c0, 1), flush=True)
        except Exception:  # noqa: BLE001
            print(w, q, i, "ERROR", traceback.format_exc()[-1500:], flush=True)


if __name__ == "__main__":
    main()
