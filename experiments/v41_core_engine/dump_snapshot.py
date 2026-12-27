"""Dump one representative old V29/V32/V38 instance into a V41 snapshot (no model calls)."""
from __future__ import annotations

import argparse
import os
import sys
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from experiments.v41_core_engine.engine.adapters import save_snapshot  # noqa: E402

WBASE = Path("/Users/MBP/Exp/CogniGuard/worktrees")


def dump(dataset, seed, tau, out):
    if dataset == "v29":
        sys.path.insert(0, str(ROOT / "experiments" / "v29_cgc"))
        import run_v29 as R
        inst = R.make_instance("A", seed, F(tau), False)
    elif dataset == "v32":
        w = WBASE / "v32-algorithm-enhancement"
        sys.path.insert(0, str(w / "experiments" / "v25_edujoint" / "proto"))
        sys.path.insert(0, str(w / "experiments" / "v32_algorithm_enhancement"))
        sys.path.insert(0, str(w / "experiments" / "v32_algorithm_enhancement" / "formal"))
        import formal_run as FR
        inst = FR.make_instance("main", seed, tau)
    elif dataset == "v38":
        w = WBASE / "v38-edu-mas"
        sys.path.insert(0, str(w / "experiments" / "v38_edu_mas"))
        import edu_case as C
        inst = C.instance(seed, tau=F(tau))
    else:
        raise SystemExit(dataset)
    save_snapshot(inst, Path(out), name=f"{dataset}/{seed}/{tau}",
                  extra_meta={"dataset": dataset, "seed": seed, "tau": str(tau)})
    print(f"wrote {out}: worlds={len(inst.I.Y)} H={len(inst.seq)} rules={len(inst.M.rules or ())} wits={len(inst.M.wits)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True, choices=["v29", "v32", "v38"])
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--tau", default="3/4")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    dump(a.dataset, a.seed, a.tau, a.out)
