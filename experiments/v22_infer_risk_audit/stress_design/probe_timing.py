"""Timing probe only (NOT a formal experiment). Imports frozen ma / ma_d1; modifies nothing.

For a handful of dry-range seeds (300000+, never formal seeds), runs the exact D1 pipeline
(build with exact certification + exact zero-tolerance audit) with horizon T in a fixed list,
arms IMMEDIATE and OPD_UNI, one sequence per (seed, tau, T). Sequences are drawn i.i.d. from q as in ma.run
(seed string "probe/seq/{seed}/{T}"). Records wall time, tree nodes, information sets per step, exact-weight
denominator bit size. Output: probe_timing.json next to this file.
Usage (from worktree root): python -m experiments.v22_infer_risk_audit.stress_design.probe_timing 3,5,10 300000 300006 TAG [N k]
"""
from __future__ import annotations

import json
import random
import sys
import time
from pathlib import Path

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_followup_20261130 import md
from experiments.cogniguard_ma_dual_20261130 import ma, ma_d1

HERE = Path(__file__).parent


def one(seed, Ts, arms=("IMMEDIATE", "OPD_UNI"), budget_s=60.0, N=3, k=2):
    inst = md.make(seed, N, k)
    if inst is None:
        return []
    T, x = inst["T"], inst["x"]
    out = []
    for tau in ma.TAUS:
        if any(AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values()):
            continue
        for Th in Ts:
            srng = random.Random(f"probe/seq/{seed}/{Th}")
            seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(Th)]
            for arm in arms:
                ctx = ma_d1.Ctx(inst, tau, seq, ())
                t0 = time.perf_counter()
                trees, exs, decisions, hidden = ma_d1.build(ctx, arm, x)
                t1 = time.perf_counter()
                aud, comb = ma_d1.audit_exact(ctx, trees, exs, x)
                t2 = time.perf_counter()
                dbits = max(p.denominator.bit_length() for p in exs[-1].values())
                out.append({"N": N, "k": k, "seed": seed, "name": T.st.name, "n_worlds": len(ctx.Y), "tau": tau, "T": Th, "arm": arm,
                            "n_types": len(inst["q"]), "distinct_types_in_seq": len(set(seq)),
                            "build_s": t1 - t0, "audit_s": t2 - t1,
                            "tree_nodes": [len(tr) for tr in trees], "infosets": [len(d) for d in decisions],
                            "lp_solves": ctx.stats["lp_solves"], "viol": sum(v["viol"] for v in aud.values()),
                            "comb_viol": comb["viol"], "max_denominator_bits": dbits})
                if t2 - t0 > budget_s:      # stop growing T for this arm/seed if a single run is already long
                    return out
    return out


if __name__ == "__main__":
    Ts = [int(v) for v in sys.argv[1].split(",")]
    s0, s1 = int(sys.argv[2]), int(sys.argv[3])
    N = int(sys.argv[5]) if len(sys.argv) > 5 else 3
    k = int(sys.argv[6]) if len(sys.argv) > 6 else 2
    rows = []
    for s in range(s0, s1):
        rows += one(s, Ts, N=N, k=k)
        print(s, len(rows), flush=True)
    tag = sys.argv[4] if len(sys.argv) > 4 else "a"
    (HERE / f"probe_timing_{tag}.json").write_text(json.dumps(rows, indent=1))
