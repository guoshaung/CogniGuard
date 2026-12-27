"""V43 phase-1 development run (not a formal experiment): 5 dev seeds, paired methods.

Distributions kept apart:
  pi_true  : the generator prior (also the attacker prior and the evaluation distribution);
  pi_ref   : controller reference prior = pi_true perturbed (V40 misspec rule, own stream);
  Pi_cand  : robust candidate set = {pi_ref} + (K-1) perturbations of pi_ref (own streams); pi_true is NOT in it.
Evaluation: out-of-set (pi_true) and in-set (every candidate != pi_ref; robust methods must show 0 there).
Usage: python -B experiments/v43_robust_prior/dev_v43.py <seed> <out.jsonl>
"""
from __future__ import annotations

import os
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
import json  # noqa: E402
import math  # noqa: E402
import random  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402
from dataclasses import replace  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "experiments" / "v40_redteam_audit"))
import run_v40 as RV  # noqa: E402
from experiments.v41_core_engine.engine.adapters import snapshot_from_old  # noqa: E402
from experiments.v43_robust_prior import robust as RB  # noqa: E402

TAUS = ("1/2", "3/4")
SIGMAS = (F(1, 4), F(1, 2))
KS = (3, 5)


def snapshot(R, seed, tau):
    inst = RV.make_mis(R, seed, tau)
    snap = snapshot_from_old(inst, name=f"v43dev/{seed}/{tau}")
    I = inst.I
    seq_types = tuple((r, tuple(opts)) for r, opts in (I.types[ti] for ti in inst.seq))
    return replace(snap, types=seq_types)


def perturb(p, sigma, stream):
    w = []
    for i in range(len(p)):
        z = random.Random(f"{stream}/{i}").gauss(0.0, 1.0)
        w.append(F(max(1, round(16 * math.exp(float(sigma) * z))), 16))
    z = sum(a * b for a, b in zip(p, w))
    return tuple(a * b / z for a, b in zip(p, w))


def tv(a, b):
    return float(sum(abs(x - y) for x, y in zip(a, b)) / 2)


def run_one(snap, seed, tau, sigma, K):
    true = snap.prior
    ref = perturb(true, sigma, f"v43/ref/{seed}")
    cands = [ref] + [perturb(ref, sigma, f"v43/cand/{seed}/{k}") for k in range(1, K)]
    methods = {
        "GP-C": (ref, None, RB.GP),
        "CG-C": (ref, None, RB.CG),
        "R-GP-C": (ref, cands, RB.GP),
        "R-CG-C": (ref, cands, RB.CG),
        "Oracle": (true, None, RB.CG),
    }
    rows = []
    for name, (rp, cs, pol) in methods.items():
        if name in ("GP-C", "CG-C", "Oracle") and K != KS[0]:
            continue  # non-robust methods do not depend on K; run once per (seed, tau, sigma)
        row = {"seed": seed, "tau": tau, "sigma": str(sigma), "K": K if cs else None, "method": name,
               "n_worlds": len(true), "H": len(snap.types), "tv_ref_true": tv(ref, true),
               "tv_cands_true": [tv(c, true) for c in cands], "tv_cands_ref": [tv(c, ref) for c in cands]}
        c0, w0 = time.process_time(), time.time()
        try:
            trees, recs, st = RB.plan(snap, rp, cs, pol)
            row.update({"cpu_s": time.process_time() - c0, "wall_s": time.time() - w0, "stats": st,
                        "n_refuse_only_dec": sum(r["kind"] == "X" for r in recs), "n_dec": len(recs)})
            row["eval_true"] = RB.audit(replace(snap, prior=true), RB.reweight(trees, rp, true), pol)
            row["eval_ref"] = RB.audit(replace(snap, prior=rp), trees, pol)
            ins = [RB.audit(replace(snap, prior=c), RB.reweight(trees, rp, c), pol) for c in cands[1:]]
            row["eval_inset_max"] = {k: max(e[k] for e in ins) for k in ins[0]} if ins else None
            row["error"] = None
        except Exception as e:  # noqa: BLE001
            row.update({"error": repr(e)[:400], "tb": traceback.format_exc()[-1500:],
                        "cpu_s": time.process_time() - c0})
        rows.append(row)
    return rows


def main():
    seed, out = int(sys.argv[1]), Path(sys.argv[2])
    R = RV.v29_stack()
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "a") as fh:
        for tau in TAUS:
            snap = snapshot(R, seed, tau)
            for sigma in SIGMAS:
                for K in KS:
                    for row in run_one(snap, seed, tau, sigma, K):
                        fh.write(json.dumps(row) + "\n")
                        fh.flush()
                        print(seed, tau, sigma, K, row["method"], row.get("error"), round(row.get("cpu_s", 0), 2),
                              flush=True)


if __name__ == "__main__":
    main()
