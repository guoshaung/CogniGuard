"""Mechanism unit tests for V42 on tiny synthetic instances (not benchmark data).

1) The strict cross-option dominance counterexample is in counterexample.py.
2) This file rebuilds a tiny 2-step synthetic instance on which H=2 lookahead
   (CG-L2) strictly improves over CG-C (13/36 -> 5/12), verifying that the
   lookahead path is active even though the five representative instances show
   no lookahead gain.  L1 is intentionally tie-only and does not change here.
"""
from __future__ import annotations

import json
from fractions import Fraction as F
from pathlib import Path

from experiments.v41_core_engine.engine.instance import Instance
from experiments.v42_joint_enhancement.engine_v42 import run_method
from experiments.v42_joint_enhancement.metrics import evaluate_result, serialize

HERE = Path(__file__).resolve().parent
OUT = HERE / "results" / "synthetic_L2_positive.json"


def build_l2_positive():
    W = 5
    atoms = {("tgt", "T", 0): frozenset({0, 1, 2}), ("tgt", "T", 1): frozenset({3, 4})}
    return Instance(
        name="v42/synthetic/lookahead",
        prior=tuple(F(1, W) for _ in range(W)),
        sec=(0, 1, 0, 0, 1),
        values={"u0": (2, 0, 2, 1, 0), "u1": (2, 2, 1, 2, 1)},
        classes={"u0": (1, 0, 1, 0, 0), "u1": (1, 1, 0, 1, 0)},
        types=((0, ("u0",)), (0, ("u1",))),
        K0={0: (0, 0, 0, 0, 0)},
        held0={0: frozenset()},
        views_comb=((0,),),
        views_prob=((0,),),
        tau=F(1, 2),
        beta=F(1, 2),
        atoms=atoms,
        witnesses=(),
        rules=(),
        targets=tuple((a[1], a[2], ys) for a, ys in atoms.items()),
        k_comb=1,
        k_prob=1,
        meta={"dataset": "v42_synthetic_lookahead", "note": "constructed mechanism unit test"},
    )


def main():
    inst = build_l2_positive()
    out = {"note": "constructed synthetic mechanism test, not benchmark data", "runs": {}}
    for m in ("CG-C", "CG-L1", "CG-L2"):
        res = run_method(inst, m)
        met = evaluate_result(inst, res)
        out["runs"][m] = {k: met[k] for k in (
            "U_mean_immediate", "U_total_cumulative", "rate_full_R", "rate_degrade_D",
            "rate_refuse_X", "nodes_final", "cap_max_excess", "km2_viol_mass", "pvr", "n_lp")}
    OUT.write_text(json.dumps(serialize(out), indent=1, ensure_ascii=False))
    print(json.dumps(serialize(out), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
