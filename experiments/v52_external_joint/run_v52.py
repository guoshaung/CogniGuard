"""V52 runner (CPU only, no model calls).  Usage:
    run_v52.py <dataset: edu|real> <stage: dev|formal> <worker> <n_workers> [--limit N]

edu  : EduJoint.  formal = main segment A 703000-703999 and second segment ANF 704000-704499, tau in {1/2, 3/4}
       (the v29 formal units; CogniGuard and the v29 arms are REUSED from the saved v29 unit rows, not rerun);
       dev = the v29 development segment 680220-680239 (layer A generator), where CogniGuard and NONE are run here
       because dev units were never saved.  ALLX (refuse everything) is computed for every unit (constant tree).
real : real student programs (V49B units, 4 questions x 60 instances x 3 tau tags); formal = stream v49b-formal,
       dev = stream v49b-dev.  Existing arms are reused from the saved V49B rows; only BT and PML are new.
       Metrics in both views of V49B: model (registered prior) and test (test-part prior).
Rows are written outside the repository (directory in env V52_RAW).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
import traceback
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
ROOT = EXP.parent
sys.path[:0] = [str(HERE), str(EXP / "v29_cgc"), str(EXP / "v49_real_programs"), str(ROOT)]
RAW = Path(os.environ["V52_RAW"])                      # raw rows: outside the repository

EPS = [("ln1.25", math.log(1.25)), ("ln1.5", math.log(1.5)), ("ln2", math.log(2)), ("ln3", math.log(3)),
       ("ln4", math.log(4))]
BT_CURVE = [F(3, 5), F(7, 10), F(3, 4), F(4, 5), F(9, 10)]
BITS = [F(1, 4), F(1, 2), F(1), F(2), F(4)]


def grid(dataset):
    """[(method name, factory(inst, worlds) -> trees)]; the parameter grid is fixed here (PREREG_V52 section 3)."""
    import ext_methods as M
    g = [("BT", lambda inst, w: M.build(inst, M.bt_chooser(inst, F(3, 4), inst.I.tau))),
         ("BT+D", lambda inst, w: M.build(inst, M.bt_chooser(inst, F(3, 4), inst.I.tau, allow_D=True)))]
    for t in BT_CURVE:
        g.append((f"BT-curve[{t}]", (lambda t: lambda inst, w: M.build(inst, M.bt_chooser(inst, t, t)))(t)))
    for ver in ("fav", "state"):
        for tag, e in EPS:
            g.append((f"PML-{ver}[{tag}]",
                      (lambda e, ver: lambda inst, w: M.build(inst, M.pml_chooser(inst, e, ver)))(e, ver)))
    if dataset == "edu":
        import run_v49 as R49
        for b in BITS:
            g.append((f"OCB-b{float(b):g}", (lambda b: lambda inst, w: R49.ocb_run(inst, w, "bits", b))(b)))
        g.append(("OCB-match", lambda inst, w: R49.ocb_run(inst, w, "match")))
    return g


# ------------------------------------------------------------------------------------------------ EduJoint
def edu_units(stage):
    if stage == "dev":
        return [("A", s, t, True) for s in range(680220, 680240) for t in (F(1, 2), F(3, 4))]
    return ([("A", s, t, False) for s in range(703000, 704000) for t in (F(1, 2), F(3, 4))]
            + [("ANF", s, t, False) for s in range(704000, 704500) for t in (F(1, 2), F(3, 4))])


def edu_metrics(R, inst, trees):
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


def run_edu_unit(layer, seed, tau, dev, methods):
    import run_v29 as R
    import ext_methods as M
    inst = R.make_instance(layer, seed, tau, dev)
    at = M.asset_tuple(inst)
    worlds = {y: {"th": at(y)} for y in inst.I.Y}
    arms = {}
    base = [("ALLX", None)] + ([("NONE", None), ("CG-C", None)] if dev else [])
    for name, fac in base + methods:
        c0 = time.process_time()
        trees = R.run_arm(inst, name)[1]["trees"] if fac is None else fac(inst, worlds)
        cpu = time.process_time() - c0
        arms[name] = {"cpu_s": cpu, **edu_metrics(R, inst, trees)}
    return {"dataset": "edu", "layer": "DEV" if dev else layer, "seed": seed, "tau": str(tau),
            "n_worlds": len(inst.I.Y), "arms": arms}


# ------------------------------------------------------------------------------------------------ real programs
def real_rows(stage):
    d = Path(os.environ["V49_RUN_DIR"]) / stage
    rows = {}
    for f in sorted(d.glob("rows_w*.jsonl")):
        for line in open(f):
            r = json.loads(line)
            if not r.get("error"):
                rows[(r["q"], r["seed"], r["tau"])] = r
    return rows


def run_real_unit(stage, row, methods):
    import run_v49 as R1
    import gen_v49 as GV
    q, i, tag, tv = row["q"], row["seed"], row["tau"], F(row["tau_value"])
    inst, a, dr, worlds = GV.instance(q, i, layer=f"v49b-{stage}", tau=tv)
    p = dict(inst.I.prior)
    tcls, _ = R1.class_dist(a, dr, "test")
    qt = R1.world_prior(worlds, tcls) if tcls else None
    inst_t = R1.shifted(inst, qt) if qt else None
    arms = {}
    for name, fac in methods:
        c0 = time.process_time()
        trees = fac(inst, worlds)
        cpu = time.process_time() - c0
        d = {"cpu_s": cpu, "model": R1.metrics(inst, trees)}
        if inst_t is not None:
            d["test"] = R1.metrics(inst_t, R1.reweight(trees, p, qt))
        arms[name] = d
    return {"dataset": "real", "stage": stage, "q": q, "seed": i, "tau": tag, "tau_value": str(tv),
            "stratum": row.get("stratum"), "arms": arms}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", choices=["edu", "real"])
    ap.add_argument("stage", choices=["dev", "formal"])
    ap.add_argument("worker", type=int)
    ap.add_argument("nw", type=int)
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args()
    methods = grid(a.dataset)
    if a.dataset == "real":
        methods = [m for m in methods if not m[0].startswith("OCB")]
    out = RAW / a.dataset / a.stage
    out.mkdir(parents=True, exist_ok=True)
    fn = out / f"rows_w{a.worker}.jsonl"
    done = set()
    if fn.exists():
        for line in open(fn):
            r = json.loads(line)
            done.add(r["key"])
    if a.dataset == "edu":
        units = edu_units(a.stage)
    else:
        rr = real_rows(a.stage)
        units = sorted(rr, key=str)
    units = units[a.worker::a.nw]
    if a.limit:
        units = units[:a.limit]
    with open(fn, "a") as h:
        for u in units:
            key = repr(u if a.dataset == "real" else (u[0], u[1], str(u[2])))
            if key in done:
                continue
            t0 = time.process_time()
            try:
                row = run_edu_unit(*u, methods) if a.dataset == "edu" else run_real_unit(a.stage, rr[u], methods)
                row["error"] = None
            except Exception as e:                                   # kept and counted, never dropped silently
                row = {"error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()[-2000:]}
            row["key"] = key
            row["unit_cpu_s"] = time.process_time() - t0
            h.write(json.dumps(row) + "\n")
            h.flush()


if __name__ == "__main__":
    main()
