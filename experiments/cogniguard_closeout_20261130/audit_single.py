"""Close-out task 1: exact all-branch audit of the FROZEN single-attacker dual-semantics policy.

Read-only with respect to the frozen experiment: the frozen code `dual.py` (make, Ctx, choose) is imported unchanged
and drives every decision exactly as in the frozen run (same seeds, sequences, arms incl. OPT_MENU, same pruned
belief bookkeeping). No new data, no new arm, no API.

The frozen H0 was checked only along the 12 sampled trajectories per instance. Here, for every (instance, tau, arm,
sequence) we enumerate EVERY output branch with positive probability under the executed mechanisms and check,
in exact rational arithmetic with zero tolerance, the attacker's posterior after every step:
    V1(post) <= max(tau, V1(pre))          (tau = 17/50 or 1/2 exactly)
and the combinatorial condition (held contains no witness). Weights are prior x prod M(o|y) with the binary64 values
of the executed mechanism taken exactly. A float view with the frozen 1e-7 tolerance is recorded too.
Worlds that the frozen bookkeeping pruned (weight <= 1e-15) have no mechanism row; they are counted, not invented."""
from __future__ import annotations

import gzip
import json
import random
import sys
import time
from fractions import Fraction
from multiprocessing import Pool
from pathlib import Path

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_20261129 import dual as D

HERE = Path(__file__).parent


def vmax_ex(T, b):
    ps = {}
    for y, p in b.items():
        s = int(T.sidx[y])
        ps[s] = ps.get(s, Fraction(0)) + p
    return max(ps.values()) / sum(ps.values())


def audit_episode(ctx, T, pi0, held0, seq, arm, memo, tau_q, W):
    total = sum(Fraction(float(p)) for p in pi0.values())
    branches = [(dict(pi0), held0, {y: Fraction(float(p)) for y, p in pi0.items()})]
    st = {"branches": 0, "viol_exact": 0, "viol_float": 0, "comb_viol": 0, "max_excess": -1.0,
          "viol_mass": 0.0, "min_branch_mass": 1.0, "pruned_world_events": 0, "degenerate": 0, "examples": []}
    for t, ti in enumerate(seq):
        nxt = []
        for pi, held, ex in branches:
            it = D.choose(arm, ctx, pi, held, ti, len(seq) - t, memo)
            M = it[4]
            thr = max(tau_q, vmax_ex(T, ex))
            outs = sorted({o for y in pi for o, p in M[y].items() if p > 0}, key=repr)
            for o in outs:
                nex = {y: w * Fraction(M[y].get(o, 0.0)) for y, w in ex.items() if y in M}
                nex = {y: w for y, w in nex.items() if w > 0}
                if not nex:
                    continue
                st["pruned_world_events"] += sum(1 for y in ex if y not in M)
                st["branches"] += 1
                v = vmax_ex(T, nex)
                mass = float(sum(nex.values()) / total)
                st["min_branch_mass"] = min(st["min_branch_mass"], mass)
                exc = v - thr
                st["max_excess"] = max(st["max_excess"], float(exc))
                if exc > 0:
                    st["viol_exact"] += 1
                    st["viol_mass"] += mass
                    if len(st["examples"]) < 3:
                        st["examples"].append({"step": t, "output": list(o), "excess": float(exc), "mass": mass,
                                               "item": it[0]})
                if float(exc) > 1e-7:
                    st["viol_float"] += 1
                nh = held | {it[2]} if o[0] == "R" else held
                if any(w <= nh for w in W):
                    st["comb_viol"] += 1
                npi = {y: p * M[y].get(o, 0.0) for y, p in pi.items() if p * M[y].get(o, 0.0) > 1e-15}
                if not npi:
                    st["degenerate"] += 1             # frozen bookkeeping would have an empty belief here
                    continue
                nxt.append((npi, nh, nex))
        branches = nxt
    return st


def run(seed):
    got = D.make(seed)
    if got is None:
        return None
    T, x, pi, types, q, W, held0 = got
    out = {"seed": seed, "name": T.st.name, "res": {}}
    for tau in D.TAUS:
        if AB.vmax(T, pi) > tau - 1e-9:
            continue
        tau_q = Fraction(str(tau))
        r = {}
        for arm in D.ARMS:
            ctx = D.Ctx(T, W, types, q, tau)
            memo = {}
            agg = None
            try:
                for e in range(D.E):
                    srng = random.Random(f"dual/seq/{seed}/{e}")
                    seq = [srng.choices(range(len(q)), weights=q)[0] for _ in range(D.H)]
                    s = audit_episode(ctx, T, pi, held0, seq, arm, memo, tau_q, W)
                    if agg is None:
                        agg = s
                    else:
                        for k in ("branches", "viol_exact", "viol_float", "comb_viol", "pruned_world_events", "degenerate"):
                            agg[k] += s[k]
                        agg["viol_mass"] += s["viol_mass"]
                        agg["max_excess"] = max(agg["max_excess"], s["max_excess"])
                        agg["min_branch_mass"] = min(agg["min_branch_mass"], s["min_branch_mass"])
                        agg["examples"] = (agg["examples"] + [dict(ex, episode=e) for ex in s["examples"]])[:3]
            except OverflowError:
                agg = {"skipped": "state cap"}
            r[arm] = agg
        out["res"][str(tau)] = r
    return out


def _run(seed):
    try:
        return run(seed)
    except Exception as e:
        import traceback
        return {"seed": seed, "error": repr(e), "tb": traceback.format_exc()}


def main():
    t0 = time.time()
    with Pool(8) as pool:
        rows = [r for r in pool.imap_unordered(_run, range(200000, 200400), chunksize=1) if r]
    with gzip.open(HERE / "results" / "audit_single_raw.json.gz", "wt") as h:
        json.dump(rows, h, default=str)
    summ = {"instances": len(rows), "errors": [r for r in rows if "error" in r], "wall_s": time.time() - t0, "arms": {}}
    for arm in D.ARMS:
        a = {"branches": 0, "viol_exact": 0, "viol_float": 0, "comb_viol": 0, "pruned_world_events": 0, "degenerate": 0,
             "skipped": 0, "max_excess": -1.0, "viol_mass_sum": 0.0, "min_branch_mass": 1.0, "violating_units": []}
        for r in rows:
            for tau, rr in r.get("res", {}).items():
                s = rr[arm]
                if "skipped" in s:
                    a["skipped"] += 1
                    continue
                for k in ("branches", "viol_exact", "viol_float", "comb_viol", "pruned_world_events", "degenerate"):
                    a[k] += s[k]
                a["max_excess"] = max(a["max_excess"], s["max_excess"])
                a["viol_mass_sum"] += s["viol_mass"]
                a["min_branch_mass"] = min(a["min_branch_mass"], s["min_branch_mass"])
                if s["viol_exact"]:
                    a["violating_units"].append({"seed": r["seed"], "tau": tau, "n": s["viol_exact"], "examples": s["examples"]})
        a["violating_units"] = a["violating_units"][:30]
        summ["arms"][arm] = a
    (HERE / "results" / "audit_single.json").write_text(json.dumps(summ, indent=1, default=str) + "\n")
    print(json.dumps({k: {kk: v[kk] for kk in ("branches", "viol_exact", "viol_float", "comb_viol", "max_excess",
                                               "viol_mass_sum", "pruned_world_events", "degenerate", "skipped")}
                      for k, v in summ["arms"].items()}, indent=1))


if __name__ == "__main__":
    main()
