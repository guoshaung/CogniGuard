"""One-case worker for V44 (separate process avoids old-dataset import conflicts)."""
from __future__ import annotations

import json
import sys
import time
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiments.v41_core_engine.engine.adapters import snapshot_from_old
from experiments.v41_core_engine.engine.engine import Policy, Config
from experiments.v42_joint_enhancement.engine_v42 import run_method
from experiments.v42_joint_enhancement.metrics import evaluate_result, serialize
from experiments.v44_local_coordination.v44_methods import make_local_engine

WBASE = Path("/Users/MBP/Exp/CogniGuard/worktrees")


def load_old(dataset, seed, tau):
    if dataset == "v29":
        sys.path.insert(0, str(ROOT / "experiments" / "v29_cgc"))
        import run_v29 as R
        return R.make_instance("A", seed, F(tau), False)
    if dataset == "v32":
        w = WBASE / "v32-algorithm-enhancement"
        for p in (w / "experiments/v25_edujoint/proto",
                  w / "experiments/v32_algorithm_enhancement",
                  w / "experiments/v32_algorithm_enhancement/formal"):
            sys.path.insert(0, str(p))
        import formal_run as FR
        return FR.make_instance("main", seed, tau)
    if dataset == "v38":
        w = WBASE / "v38-edu-mas"
        sys.path.insert(0, str(w / "experiments/v38_edu_mas"))
        import edu_case as C
        return C.instance(seed, tau=F(tau))
    raise ValueError(dataset)


def run_case(dataset, seed, tau="3/4"):
    old = load_old(dataset, seed, tau)
    snap = snapshot_from_old(old, name=f"{dataset}/{seed}/{tau}")
    units = old.meta["units"]
    unit_to_role = {u: info["agent"] for u, info in units.items()}
    roles = defaultdict(list)
    for u, role in unit_to_role.items():
        roles[role].append(u)
    roles_units = {"roles": {k: sorted(v) for k, v in roles.items()}, "unit_to_role": unit_to_role}
    cg = Policy("C", F(3, 4), F(3), True, None, True)
    gp = Policy("C", F(3, 4), F(3), False, None, True)
    cfg = Config(mode="joint", sel="IMMEDIATE", kappa=F(999, 1000), solver_mode="certified")
    out = {"dataset": dataset, "seed": seed, "tau": tau,
           "worlds": snap.W, "H": len(snap.types),
           "roles": {k: v for k, v in roles_units["roles"].items()},
           "runs": {}}

    def rec(name, fn):
        t0, c0 = time.time(), time.process_time()
        try:
            res = fn()
            wall, cpu = time.time() - t0, time.process_time() - c0
            met = evaluate_result(snap, res)
            met["wall_s"] = round(wall, 4)
            met["cpu_s"] = round(cpu, 4)
            out["runs"][name] = serialize(met)
            print(dataset, seed, name, met["U_mean_immediate"], met["nodes_final"],
                  met["n_lp"], met["lp_max_cols"], met["lp_max_rows"],
                  met["cap_max_excess"], met["pvr"], met["cpu_s"], flush=True)
        except Exception as e:
            import traceback
            out["runs"][name] = {"error": f"{type(e).__name__}: {e}",
                                 "trace": traceback.format_exc(limit=3)}
            print(dataset, seed, name, "ERROR", e, flush=True)

    def local(coordinated=False):
        eng = make_local_engine(snap, cg, cfg, roles_units, coordinated=coordinated)
        res = eng.run()
        res["method"] = "Coordinated CG" if coordinated else "Independent Local"
        return res

    rec("Centralized GP-C", lambda: run_method(snap, "GP-C"))
    rec("Centralized CG-C", lambda: run_method(snap, "CG-C"))
    rec("Independent Local", lambda: local(False))
    # No explicit public broadcast channel in these snapshots: Sequential Local = Independent Local.
    rec("Sequential Local", lambda: local(False))
    rec("Coordinated CG", lambda: local(True))
    return out


if __name__ == "__main__":
    ds, seed = sys.argv[1], int(sys.argv[2])
    outp = Path(sys.argv[3]) if len(sys.argv) > 3 else None
    res = run_case(ds, seed)
    if outp:
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text(json.dumps(serialize(res), indent=1, ensure_ascii=False))
        print("wrote", outp)
