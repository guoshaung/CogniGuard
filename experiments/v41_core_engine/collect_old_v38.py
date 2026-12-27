"""Collect old (frozen) V38 seed 738000 CG-C decisions/tree for paired info-set audit."""
from __future__ import annotations

import pickle
import sys
import time
from pathlib import Path

V38 = Path("/Users/MBP/Exp/CogniGuard/worktrees/v38-edu-mas/experiments/v38_edu_mas")
OUT = Path("/Users/MBP/Exp/CogniGuard/worktrees/v41-core-engine/experiments/v41_core_engine/results/old_v38_738000.pkl")
sys.path.insert(0, str(V38))
import edu_case as C  # noqa: E402
import run_offline as R  # noqa: E402

inst = C.instance(738000)
idx = {y: i for i, y in enumerate(inst.I.Y)}
t0 = time.time(); c0 = time.process_time()
rec, raw, st = R.CG.run(inst, R.CG.ARMS_CG["CG-C"])
cpu = time.process_time() - c0
trees = [{(idx[y], h): w for (y, h), w in tr.items()} for tr in raw["trees"]]
dec = raw.get("dec") or []
out = {"seed": 738000, "trees": trees, "dec": dec, "rec": rec, "cpu_s": cpu,
       "wall_s": time.time() - t0, "n_nodes": len(trees[-1])}
OUT.parent.mkdir(parents=True, exist_ok=True)
with OUT.open("wb") as fh:
    pickle.dump(out, fh)
print("saved", OUT, "cpu", cpu, "wall", time.time() - t0, "nodes", len(trees[-1]), "decisions", len(dec))
