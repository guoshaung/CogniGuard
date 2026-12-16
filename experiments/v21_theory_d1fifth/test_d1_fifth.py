"""Pipeline checks on DEV seeds only (ma_d1 dry-run seeds 300000-300019, already used by D1).  Frozen with the protocol.

T1  build_act_traced reproduces build_act (verbatim exploration code) exactly: trees, exact weights, varying count.
T2  key_any equals the frozen ctx.key on every protected view.
T3  IMMEDIATE, OPD_UNI, I_ONLY_IMM, NO_COMB_IMM reproduce the frozen D1 dry-run raw data (utility and per-view exact
    violation counts, per sequence) for the dev seeds.
T4  audit_detail enumerates exactly the branches counted by ma_d1.audit_exact (asserted inside ep_record).
Usage: python test_d1_fifth.py [n_seeds]
"""
from __future__ import annotations

import gzip
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from experiments.cogniguard_cgc4 import ab_exp as AB  # noqa: E402
from experiments.cogniguard_ma_dual_20261130 import ma, ma_d1  # noqa: E402
from experiments.v21_theory_d1fifth import actual_gate_arm as AG  # noqa: E402
from experiments.v21_theory_d1fifth import run_d1_fifth as R  # noqa: E402

FROZEN_DRY = HERE.parents[0] / "cogniguard_ma_dual_20261130" / "results" / "ma_d1_dry_raw.json.gz"


def main(n):
    frozen = {r["seed"]: r for r in json.load(gzip.open(FROZEN_DRY, "rt"))}
    seeds = sorted(frozen)[:n]
    checked = {"T1": 0, "T2": 0, "T3": 0}
    for seed in seeds:
        inst = ma.md.make(seed, 3, 2)
        T, x = inst["T"], inst["x"]
        for tau in ma.TAUS:
            if any(AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values()):
                continue
            fz = frozen[seed]["res"][str(tau)]
            for e in range(ma.E):
                srng = random.Random(f"dual/seq/{seed}/{e}")
                seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(ma.H)]
                c1 = ma_d1.Ctx(inst, tau, [0] * ma.H)
                c1.reset_seq(seq)
                tr1, ex1, v1 = AG.build_act(c1, x)
                c2 = ma_d1.Ctx(inst, tau, [0] * ma.H)
                c2.reset_seq(seq)
                tr2, ex2, v2, decs, _ = AG.build_act_traced(c2, x)
                assert v1 == v2 and ex1 == ex2 and [sorted(n for n, _ in t) for t in tr1] == \
                    [sorted(n for n, _ in t) for t in tr2], (seed, tau, e)
                checked["T1"] += 1
                for c in c2.views:
                    for nd, _ in tr2[-1]:
                        assert R.key_any(c2, c, nd) == c2.key(c, nd)
                checked["T2"] += 1
                R.ep_record(c2, "ACTUAL_GATE", tr2, ex2, x, decs, {})
            for arm in ("IMMEDIATE", "OPD_UNI", "I_ONLY_IMM", "NO_COMB_IMM"):
                ctx = ma_d1.Ctx(inst, tau, [0] * ma.H, R.FLAGS.get(arm, ()))
                for e in range(ma.E):
                    srng = random.Random(f"dual/seq/{seed}/{e}")
                    seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(ma.H)]
                    ctx.reset_seq(seq)
                    trees, exs, _, _ = ma_d1.build(ctx, arm, x)
                    rec = R.ep_record(ctx, arm, trees, exs, x)
                    fe = fz[arm]["per_episode"][e]
                    assert abs(rec["utility"] - fe["u_exact"]) < 1e-12, (seed, tau, arm, e)
                    assert rec["viol_by_view"] == {v: a["viol"] for v, a in fe["audit"].items()}, (seed, tau, arm, e)
                    assert rec["comb_viol_nodes"] == fe["comb"]["viol"], (seed, tau, arm, e)
                    checked["T3"] += 1
        print(seed, "ok", flush=True)
    print("PASS", checked)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 15)
