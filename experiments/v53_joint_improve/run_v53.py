"""V53 runner (CPU only).  Usage:  run_v53.py <edu|real> <dev|formal> <worker> <n_workers> [--limit N]

edu : fresh EduJoint seeds (dev 852000-852039, formal 853000-853999; never used before), tau_P in {1/2, 3/4}.
real: new real-program instances (gen_v53: new draw streams, new split salt 'v53-split/', F test part), tau tags
      1/2, 3/4, rel; metrics in the model view and the test view (test view missing when the support has no
      test-part submission; counted).
Per unit: NONE, ALLX, CogniGuard (CG-C) and enhanced (A1-J) at lambda_K in {2, 2.5, 3, 4, 5}; real programs also the
robust variants (V43 RobustEngine, K = 5, r = 1/10, with and without the A1-J second stage); the external grid of
ext_v53.grid.  Rows go to V53_RAW (outside the repository).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
ROOT = EXP.parent
sys.path[:0] = [str(HERE), str(EXP / "v52_external_joint"), str(EXP / "v29_cgc"), str(EXP / "v49_real_programs"),
                str(ROOT)]
RAW = Path(os.environ["V53_RAW"])
SEG = {"dev": (852000, 852039), "formal": (853000, 853999)}
LAMS = (F(2), F(5, 2), F(3), F(4), F(5))


def make_edu(seed, tau, stage):
    import gen
    import run_v29 as R
    lo, hi = SEG[stage]
    assert lo <= seed <= hi
    olo, ohi = gen.SEED_LO, gen.SEED_HI
    gen.SEED_LO, gen.SEED_HI = lo, hi                  # runtime only; gen.py unchanged (as run_v29.make_instance)
    try:
        inst = gen.layer1(seed)
    finally:
        gen.SEED_LO, gen.SEED_HI = olo, ohi
    inst.I.tau = F(tau)
    inst.meta["tau"] = str(F(tau))
    return inst, R


def own_methods(robust_ctx=None):
    import a1j as AJ
    g = []
    for lam in LAMS:
        g.append((f"CG-C[l={lam}]", (lambda lam: lambda inst, w: AJ.run_cgc(inst, lam))(lam)))
        g.append((f"A1J[l={lam}]", (lambda lam: lambda inst, w: AJ.run_a1j(inst, lam))(lam)))
    if robust_ctx is not None:
        snap, refv, cands = robust_ctx
        for lam in LAMS:
            g.append((f"R-CG-C[l={lam}]", (lambda lam: lambda inst, w: AJ.run_a1j_robust(snap, refv, cands, lam,
                                                                                          a1j=False)[0])(lam)))
            g.append((f"R-A1J[l={lam}]", (lambda lam: lambda inst, w: AJ.run_a1j_robust(snap, refv, cands, lam)[0])(lam)))
    return g


def run_edu(seed, tau, stage):
    import ext_methods as M
    import ext_v53 as X
    inst, R = make_edu(seed, tau, stage)
    at = M.asset_tuple(inst)
    worlds = {y: {"th": at(y)} for y in inst.I.Y}
    arms = {}
    for name, fac in [("NONE", None), ("ALLX", None)] + own_methods() + X.grid("edu"):
        c0 = time.process_time()
        trees = R.run_arm(inst, name)[1]["trees"] if fac is None else fac(inst, worlds)
        cpu = time.process_time() - c0
        arms[name] = {"cpu_s": cpu, "model": metrics(R, inst, trees)}
    return {"dataset": "edu", "stage": stage, "seed": seed, "tau": str(tau), "n_worlds": len(inst.I.Y), "arms": arms}


def metrics(R, inst, trees):
    Ut, cov = R.EV.task_judge(inst, trees)
    ev = R.EV.evaluate(inst, trees, R.A, R.RP, Ut)
    ev2 = R.EV.evaluate_v2(inst, trees, R.A, R.RP, Ut)
    nm = R.NC.unit_metrics(inst, trees, R.A)
    out = {k: (float(ev[k]) if ev.get(k) is not None else None) for k in ("SU_task", "refuse")}
    out.update({k: (float(ev2[k]) if ev2.get(k) is not None else None)
                for k in ("R_exact", "R_C0.75x3:viol", "PVR", "SSU_viol_task")})
    out.update({k: nm.get(k) for k in ("bgT_post", "bgT_prior", "bgS_post", "bgS_prior", "bgS_gain")})
    out["coverage"] = float(cov)
    return out


def run_real(q, i, stratum, tag, stage):
    import run_v29 as R
    import run_v49 as R1
    import gen_v53 as G3
    import ext_v53 as X
    from experiments.v41_core_engine.engine.adapters import snapshot_from_old
    inst0, a, dr, worlds = G3.instance_v53(q, i, stage)
    v0 = max(sum(inst0.I.prior[z] for z in inst0.I.Y if inst0.I.sec[z] == s) for s in inst0.I.S)
    tau = {"1/2": F(1, 2), "3/4": F(3, 4), "rel": (1 + F(v0)) / 2}[tag]
    inst, a, dr, worlds = G3.instance_v53(q, i, stage, tau=tau)
    p = dict(inst.I.prior)
    tcls = G3.class_dist_v53(a, dr, "test")[0]
    qt = R1.world_prior(worlds, tcls) if tcls else None
    inst_t = R1.shifted(inst, qt) if qt else None
    snap = snapshot_from_old(inst, name=f"v53/{stage}/{q}/{i}/{tau}")
    n = len(snap.prior)
    ref_cls = G3.class_dist_v53(a, dr, "train")[0]
    refv = R1.vec(n, worlds, ref_cls)
    _, cl = R1.candidates(a, dr, worlds, 5, F(1, 10), q, i)
    cands = [refv] + [R1.vec(n, worlds, c) for c in cl]
    arms = {}
    for name, fac in [("NONE", None), ("ALLX", None)] + own_methods((snap, refv, cands)) + X.grid("real"):
        c0 = time.process_time()
        trees = R.run_arm(inst, name)[1]["trees"] if fac is None else fac(inst, worlds)
        cpu = time.process_time() - c0
        d = {"cpu_s": cpu, "model": metrics(R, inst, trees)}
        if inst_t is not None:
            d["test"] = metrics(R, inst_t, R1.reweight(trees, p, qt))
        arms[name] = d
    return {"dataset": "real", "stage": stage, "q": q, "seed": i, "stratum": stratum, "tau": tag, "tau_value": str(tau),
            "V0": float(v0), "test_view": inst_t is not None, "arms": arms}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", choices=["edu", "real"])
    ap.add_argument("stage", choices=["dev", "formal"])
    ap.add_argument("worker", type=int)
    ap.add_argument("nw", type=int)
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args()
    out = RAW / a.dataset / a.stage
    out.mkdir(parents=True, exist_ok=True)
    fn = out / f"rows_w{a.worker}.jsonl"
    done = {json.loads(line)["key"] for line in open(fn)} if fn.exists() else set()
    if a.dataset == "edu":
        lo, hi = SEG[a.stage]
        units = [("edu", s, t) for s in range(lo, hi + 1) for t in ("1/2", "3/4")]
    else:
        import gen_v53 as G3
        units = [("real", q, i, st, tag) for q in (1, 2, 3, 4) for i, st, *_ in G3.strata_v53(q, a.stage)
                 for tag in ("1/2", "3/4", "rel")]
    units = units[a.worker::a.nw][: a.limit]
    with open(fn, "a") as h:
        for u in units:
            key = repr(u)
            if key in done:
                continue
            t0 = time.process_time()
            try:
                row = run_edu(u[1], F(u[2]), a.stage) if u[0] == "edu" else run_real(u[1], u[2], u[3], u[4], a.stage)
                row["error"] = None
            except Exception as e:
                row = {"error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()[-2000:]}
            row["key"] = key
            row["unit_cpu_s"] = time.process_time() - t0
            h.write(json.dumps(row) + "\n")
            h.flush()


if __name__ == "__main__":
    main()
