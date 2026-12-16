"""EDU-P1 offline exact runner.

Usage (worktree root):
  PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 <venv>/python -m experiments.v21_edu_p1.run_edu dev|main
Stages (registered in PREREG_EDU_P1.md):
  dev   EDU seeds 900000-900029 per scenario E0-E4; SENS: the first 2 OULAD configurations (both variants)
  main  EDU seeds 100000-100499 per scenario E0-E4; SENS: all OULAD configurations (both variants)
Output: results/edu_<stage>_raw.json.gz (one row per (scenario, seed); errors recorded, never dropped).
"""

from __future__ import annotations

import gzip
import json
import resource
import sys
import time
import tracemalloc
import traceback
from fractions import Fraction
from multiprocessing import Pool
from pathlib import Path

from experiments.cogniguard_ma_dual_20261130 import ma_d1
from experiments.v21_edu_p1 import edu_assets as EA
from experiments.v21_edu_p1 import edu_core as EC

HERE = Path(__file__).parent
TAUS = (0.5, 0.75)
STAGES = {"dev": (range(900000, 900030), 2), "main": (range(100000, 100500), None)}
MEM_EVERY = 10          # tracemalloc pass on seeds with seed % 10 == 0 and on every SENS configuration


def initial_ok(inst, tau):
    """Registered tau filter (EDU scenarios): every protected view starts at V1 <= tau (exact)."""
    T = inst["T"]
    tq = Fraction(str(tau))
    for b in inst["beta0"].values():
        ps = {}
        for y, p in b.items():
            ps[int(T.sidx[y])] = ps.get(int(T.sidx[y]), Fraction(0)) + Fraction(p)
        if max(ps.values()) / sum(ps.values()) > tq:
            return False
    return True


def lat_summary(xs):
    xs = sorted(xs)
    if not xs:
        return None
    n = len(xs)
    return {"n": n, "sum": sum(xs), "p50": xs[n // 2], "p95": xs[min(n - 1, int(0.95 * n))], "max": xs[-1]}


def one(inst, tau, arm, mem):
    seq = list(range(len(inst["types"])))
    ctx = EC.EduCtx(inst, tau, seq, EC.ARM_FLAGS[arm])
    t0 = time.perf_counter()
    trees, exs = EC.build_x(ctx, arm)
    build_ms = (time.perf_counter() - t0) * 1e3
    a = EC.audit_x(ctx, trees, exs, inst["labels"], inst["sens"])
    a["build_ms"] = build_ms
    a["lat"] = lat_summary(ctx.dec_ms)
    a["tree_nodes"] = [len(t) for t in trees]
    a["cert"] = {k: ctx.stats.get(k, 0) for k in ("cert_fail_lp", "lp_repaired", "dropped_lp", "dropped_R",
                                                  "dropped_D", "x_fail", "lp_truncated")}
    a["float_exact_support_ok"] = all({nd for nd, _ in tr} == set(e) and all(p > 0 for p in e.values())
                                      for tr, e in zip(trees, exs))
    if mem:
        c2 = EC.EduCtx(inst, tau, seq, EC.ARM_FLAGS[arm])
        tracemalloc.start()
        tr2, ex2 = EC.build_x(c2, arm)
        EC.audit_x(c2, tr2, ex2, inst["labels"], inst["sens"])
        a["mem_peak_kib"] = tracemalloc.get_traced_memory()[1] / 1024
        tracemalloc.stop()
    return a, exs[-1]


def job(spec):
    kind, key = spec
    try:
        if kind == "EDU":
            scn, seed = key
            inst = EA.make_instance(scn, seed)
            EA.check_instance(inst)
            mem = seed % MEM_EVERY == 0
            taus = [t for t in TAUS if initial_ok(inst, t)]
        else:
            cfg, variant, counts = key
            inst = EA.sens_instance(cfg, {tuple(map(int, k)): v for k, v in counts.items()}, variant)
            scn, seed, mem = f"SENS_{variant}", cfg, True
            taus = list(TAUS)                         # registered: no tau filter for SENS (skewed prior)
        row = {"scenario": scn, "seed": seed, "meta": inst["meta"], "taus": taus, "res": {}}
        for tau in taus:
            r, finals = {}, {}
            for arm in EC.ARMS:
                r[arm], finals[arm] = one(inst, tau, arm, mem)
            r["_equiv"] = {"SEQ_CP_eq_IMM": finals["SEQ_CP"] == finals["IMM"],
                           "OPD_eq_IMM": finals["OPD"] == finals["IMM"]}
            row["res"][str(tau)] = r
        row["maxrss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
        return row
    except Exception as e:
        return {"scenario": spec[1][0] if kind == "EDU" else "SENS", "seed": str(spec[1][:2]), "error": repr(e),
                "tb": traceback.format_exc()}


def specs(stage):
    seeds, nsens = STAGES[stage]
    out = [("EDU", (scn, s)) for s in seeds for scn in EA.SCENARIOS]
    joint = EA.oulad_joint()
    cfgs = sorted(joint)[:nsens] if nsens else sorted(joint)
    for cfg in cfgs:
        for v in ("SKEW", "UNIF"):
            out.append(("SENS", (cfg, v, {"".join(map(str, k)): c for k, c in joint[cfg].items()})))
    return out


def main(stage):
    sp = specs(stage)
    t0 = time.time()
    rows = []
    with Pool(8) as pool:
        for n, r in enumerate(pool.imap_unordered(job, sp, chunksize=1), 1):
            rows.append(r)
            if n % 100 == 0:
                print(f"{n}/{len(sp)} {time.time() - t0:.0f}s", flush=True)
    path = HERE / "results" / f"edu_{stage}_raw.json.gz"
    with gzip.open(path, "wt") as h:
        json.dump({"stage": stage, "seconds": time.time() - t0, "rows": rows}, h,
                  default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print(stage, len(rows), "errors", sum("error" in r for r in rows), f"{time.time() - t0:.0f}s")


if __name__ == "__main__":
    main(sys.argv[1])
