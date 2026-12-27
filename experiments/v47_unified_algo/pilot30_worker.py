"""One V38 seed for V47 pre-registered 30-seed H=2 pilot."""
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
from experiments.v42_joint_enhancement.engine_v42 import make_engine as make_v42_engine
from experiments.v42_joint_enhancement.metrics import evaluate_result, serialize
from experiments.v44_local_coordination.v44_worker import load_old
from experiments.v47_unified_algo.algorithms_v47 import make_v47_engine, perturb_priors
from experiments.v47_unified_algo.worker_v47 import audit_prior

HERE = Path(__file__).resolve().parent


def run_one(seed, tau="3/4"):
    old = load_old("v38", seed, tau)
    snap = snapshot_from_old(old, name=f"v38/{seed}/{tau}")
    units = old.meta["units"]
    u2r = {u: info["agent"] for u, info in units.items()}
    roles = defaultdict(list)
    for u, role in u2r.items():
        roles[role].append(u)
    ru = {"roles": {k: sorted(v) for k, v in roles.items()}, "unit_to_role": u2r}
    cg = Policy("C", F(3, 4), F(3), True, None, True)
    gp = Policy("C", F(3, 4), F(3), False, None, True)
    cfg = Config(mode="joint", sel="IMMEDIATE", kappa=F(999, 1000), solver_mode="certified")
    priors, outer = perturb_priors(snap.prior)
    reqs = old.meta.get("requests", [])
    multi_opt = sum(1 for q in reqs if len(q.get("options", [])) > 1)
    multi_role = sum(1 for q in reqs if len({u2r[u] for u in q.get("options", []) if u in u2r}) > 1)
    out = {"seed": seed, "tau": tau, "worlds": snap.W, "H": len(snap.types),
           "n_roles": len(roles), "n_multi_option_requests": multi_opt,
           "n_multi_role_requests": multi_role, "runs": {}}

    def rec(name, fn, policy):
        t0, c0 = time.time(), time.process_time()
        try:
            eng_or_res = fn()
            if hasattr(eng_or_res, "run"):
                eng = eng_or_res
                res = eng.run()
                planner_evals = getattr(eng, "planner_evals", 0)
            else:
                eng, res = eng_or_res
                planner_evals = res.get("stats", {}).get("look_evals", 0)
            wall, cpu = time.time() - t0, time.process_time() - c0
            met = evaluate_result(snap, res)
            met["wall_s"] = round(wall, 4)
            met["cpu_s"] = round(cpu, 4)
            met["planner_evals"] = planner_evals
            aud = [audit_prior(snap, res["trees"], p, policy, cfg) for p in priors]
            out_aud = audit_prior(snap, res["trees"], outer, policy, cfg)
            def mx(key):
                return str(max(F(a[key]) for a in aud))
            met["candidate_audit"] = {
                "cap_max_excess": mx("cap_max_excess"),
                "cap_viol_mass": mx("cap_viol_mass"),
                "km2_mass": mx("km2_mass"),
                "p_viol_mass": mx("p_viol_mass"),
                "out_of_set_cap_max_excess": out_aud["cap_max_excess"],
                "out_of_set_p_viol_mass": out_aud["p_viol_mass"],
            }
            out["runs"][name] = serialize(met)
            print(seed, name, met["U_mean_immediate"], "ans", met["rate_full_R"],
                  "capCand", met["candidate_audit"]["cap_max_excess"],
                  "pvrCand", met["candidate_audit"]["p_viol_mass"],
                  "lp", met["n_lp"], "cols", met["lp_max_cols"], "cpu", met["cpu_s"], flush=True)
        except Exception as e:
            import traceback
            out["runs"][name] = {"error": f"{type(e).__name__}: {e}",
                                 "trace": traceback.format_exc(limit=3)}
            print(seed, name, "ERROR", e, flush=True)

    rec("Local Greedy", lambda: make_v47_engine(snap, cg, cfg, ru, "independent_local"), cg)
    rec("Local H2", lambda: make_v47_engine(snap, cg, cfg, ru, "sequential_joint"), cg)
    rec("Robust Local H2", lambda: make_v47_engine(snap, cg, cfg, ru, "cg_unified_robust"), cg)
    rec("Matched GP-Full", lambda: make_v47_engine(snap, gp, cfg, ru, "gp_full"), gp)

    def central_h2():
        eng = make_v42_engine(snap, "CG-L2", solver_mode="certified")
        return eng, eng.run()
    rec("Centralized H2", central_h2, cg)
    return out


if __name__ == "__main__":
    seed = int(sys.argv[1])
    outp = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    res = run_one(seed)
    if outp:
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text(json.dumps(serialize(res), indent=1, ensure_ascii=False))
        print("wrote", outp)
