"""Audit whether H=2 local-cell choices are globally consistent across requester information sets.

V44/V47 enforce channel constancy on sender-local role cells WITHIN each requester information set G.
This script checks whether the same sender-local key receives different channels in different G/t.
Run: python audit_local_planner.py v29 703001
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiments.v41_core_engine.engine.adapters import snapshot_from_old
from experiments.v41_core_engine.engine.engine import Policy, Config
from experiments.v44_local_coordination.v44_worker import load_old
from experiments.v47_unified_algo.algorithms_v47 import make_v47_engine


def audit(ds, seed, tau="3/4"):
    old = load_old(ds, seed, tau)
    snap = snapshot_from_old(old)
    units = old.meta["units"]
    u2r = {u: info["agent"] for u, info in units.items()}
    roles = defaultdict(list)
    for u, r in u2r.items():
        roles[r].append(u)
    ru = {"roles": {k: sorted(v) for k, v in roles.items()}, "unit_to_role": u2r}
    cg = Policy("C", F(3, 4), F(3), True, None, True)
    cfg = Config(mode="joint", sel="IMMEDIATE", kappa=F(999, 1000), solver_mode="certified")
    eng = make_v47_engine(snap, cg, cfg, ru, "sequential_joint")
    res = eng.run()
    trees = res["trees"]
    by_role_key = defaultdict(dict)
    for d in res["decisions"]:
        t, key = d["t"], d["key"]
        r, opts = snap.types[t]
        G = {(y, h): w for (y, h), w in trees[t].items()
             if w and snap.view_key((r,), y, h) == key}
        if d["kind"] == "LP" and d["oi"] is not None and 0 <= d["oi"] < len(opts):
            role = u2r[opts[d["oi"]]]
        else:
            role = None
        if role not in roles:
            continue
        for y, h in G:
            lk = tuple((uu, snap.values[uu][y], snap.classes[uu][y]) for uu in sorted(roles[role]))
            ch = tuple(sorted((repr(o), str(p)) for o, p in d["chan"].get(y, {}).items()))
            by_role_key[(role, lk)].setdefault(t, set()).add(ch)
    varying = []
    for (role, lk), per_t in by_role_key.items():
        if any(len(s) > 1 for s in per_t.values()):
            varying.append({"role": role,
                            "n_world_keys": len(lk),
                            "n_times_varying": sum(1 for s in per_t.values() if len(s) > 1)})
    return {"dataset": ds, "seed": seed, "n_sender_local_keys": len(by_role_key),
            "keys_with_cross_G_or_cross_t_channel_differences": len(varying),
            "details": varying[:10],
            "caveat": "within-G constancy holds by local cells, but cross-G consistency is NOT enforced; "
                      "planner selection/evaluation can depend on the full requester information set G."}


if __name__ == "__main__":
    out = audit(sys.argv[1], int(sys.argv[2]))
    print(json.dumps(out, indent=1, ensure_ascii=False))
