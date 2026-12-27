"""One-case V47 worker (separate process for old-dataset imports)."""
from __future__ import annotations

import json
import sys
import time
from collections import defaultdict
from dataclasses import replace
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiments.v41_core_engine.engine.adapters import snapshot_from_old
from experiments.v41_core_engine.engine.engine import Policy, Config, Engine
from experiments.v42_joint_enhancement.engine_v42 import run_method
from experiments.v42_joint_enhancement.metrics import evaluate_result, serialize
from experiments.v44_local_coordination.v44_worker import load_old
from experiments.v47_unified_algo.algorithms_v47 import (
    make_v47_engine, perturb_priors,
)

WBASE = Path("/Users/MBP/Exp/CogniGuard/worktrees")


def reweight(trees, ref, tgt):
    return [{(y, h): w * tgt[y] / ref[y] for (y, h), w in t.items() if ref[y]}
            for t in trees]


def audit_prior(inst, trees, prior, policy, cfg):
    ref = inst.prior
    ip = replace(inst, prior=tuple(prior))
    eng = Engine(ip, policy, cfg)
    tr = reweight(trees, ref, prior)
    out = eng.audit_safety(tr)
    return {
        "cap_max_excess": str(out.get("cap_max_excess", 0)),
        "cap_viol_mass": str(out.get("cap_viol_mass", 0)),
        "km2_mass": str(out.get("km2_mass", 0)),
        "p_viol": str(out.get("p_viol", 0)),
        "p_viol_mass": str(out.get("p_viol_mass", 0)),
    }


def run_case(dataset, seed, tau="3/4"):
    old = load_old(dataset, seed, tau)
    snap = snapshot_from_old(old, name=f"{dataset}/{seed}/{tau}")
    units = old.meta["units"]
    unit_to_role = {u: info["agent"] for u, info in units.items()}
    roles = defaultdict(list)
    for u, role in unit_to_role.items():
        roles[role].append(u)
    roles_units = {"roles": {k: sorted(v) for k, v in roles.items()}, "unit_to_role": unit_to_role}
    cg_pol = Policy("C", F(3, 4), F(3), True, None, True)
    gp_pol = Policy("C", F(3, 4), F(3), False, None, True)
    cfg = Config(mode="joint", sel="IMMEDIATE", kappa=F(999, 1000), solver_mode="certified")
    priors, outer = perturb_priors(snap.prior)
    out = {"dataset": dataset, "seed": seed, "tau": tau, "worlds": snap.W, "H": len(snap.types),
           "roles": roles_units["roles"], "robust_candidate_priors": [[str(x) for x in p] for p in priors],
           "out_of_set_prior": [str(x) for x in outer], "runs": {}}

    def rec(name, fn, policy):
        t0, c0 = time.time(), time.process_time()
        try:
            res = fn()
            wall, cpu = time.time() - t0, time.process_time() - c0
            met = evaluate_result(snap, res)
            met["wall_s"] = round(wall, 4)
            met["cpu_s"] = round(cpu, 4)
            # finite-prior audit
            aud = [audit_prior(snap, res["trees"], p, policy, cfg) for p in priors]
            outer_aud = audit_prior(snap, res["trees"], outer, policy, cfg)
            def max_frac(key):
                return max(F(a[key]) for a in aud)
            met["robust_audit"] = {
                "candidate_cap_max_excess": str(max_frac("cap_max_excess")),
                "candidate_cap_viol_mass": str(max_frac("cap_viol_mass")),
                "candidate_km2_mass": str(max_frac("km2_mass")),
                "candidate_p_viol_mass": str(max_frac("p_viol_mass")),
                "out_of_set_cap_max_excess": outer_aud["cap_max_excess"],
                "out_of_set_p_viol_mass": outer_aud["p_viol_mass"],
                "per_prior": aud,
            }
            out["runs"][name] = serialize(met)
            print(dataset, seed, name, met["U_mean_immediate"], met["nodes_final"],
                  "cap/pvr/km2/outcap", met["robust_audit"]["candidate_cap_max_excess"],
                  met["robust_audit"]["candidate_p_viol_mass"],
                  met["robust_audit"]["candidate_km2_mass"],
                  met["robust_audit"]["out_of_set_cap_max_excess"],
                  "lp", met["n_lp"], "cols", met["lp_max_cols"], "cpu", met["cpu_s"], flush=True)
        except Exception as e:
            import traceback
            out["runs"][name] = {"error": f"{type(e).__name__}: {e}",
                                 "trace": traceback.format_exc(limit=3)}
            print(dataset, seed, name, "ERROR", e, flush=True)

    rec("Centralized GP-C", lambda: run_method(snap, "GP-C"), gp_pol)
    rec("Centralized CG-C", lambda: run_method(snap, "CG-C"), cg_pol)
    rec("Independent Local",
        lambda: make_v47_engine(snap, cg_pol, cfg, roles_units, "independent_local").run(), cg_pol)
    rec("Sequential Local Greedy",
        lambda: make_v47_engine(snap, cg_pol, cfg, roles_units, "sequential_greedy").run(), cg_pol)
    rec("Sequential Joint Planning",
        lambda: make_v47_engine(snap, cg_pol, cfg, roles_units, "sequential_joint").run(), cg_pol)
    rec("CogniGuard-Unified Nominal",
        lambda: make_v47_engine(snap, cg_pol, cfg, roles_units, "cg_unified").run(), cg_pol)
    rec("CogniGuard-Unified Robust",
        lambda: make_v47_engine(snap, cg_pol, cfg, roles_units, "cg_unified_robust").run(), cg_pol)
    rec("GP-Full (same info/plan/robust)",
        lambda: make_v47_engine(snap, gp_pol, cfg, roles_units, "gp_full").run(), gp_pol)
    return out


if __name__ == "__main__":
    ds, seed = sys.argv[1], int(sys.argv[2])
    outp = Path(sys.argv[3]) if len(sys.argv) > 3 else None
    res = run_case(ds, seed)
    if outp:
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text(json.dumps(serialize(res), indent=1, ensure_ascii=False))
        print("wrote", outp)
