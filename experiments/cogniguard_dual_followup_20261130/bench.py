"""P0-2: compute cost of IMMEDIATE, OPD_UNI and MPC2 on the frozen dual-semantics instances (code imported unchanged
from experiments/cogniguard_dual_20261129/dual.py; counters and timers are added by wrapping, not by editing).

Per decision we separate
  SHARED  : building the menu of the current state (every arm needs it: LP_u per option, sim_ok checks);
  DECISION: everything else the arm does to pick an item (OPD: opportunity value of successor states;
            MPC2: menus of every successor state for every task type, including their LPs).
Counted: wall time (perf_counter, single process, nothing else running from this script), LP requests and LP
solves (cache misses actually calling HiGHS), sim_ok evaluations (cache misses), successor states evaluated.
Each arm gets a fresh context per (instance, tau), as in the frozen run, so caches are warm only within an instance.
Peak memory: separate tracemalloc pass on the first 3 sequences (timing pass runs without tracemalloc).

  python -m experiments.cogniguard_dual_followup_20261130.bench [n_seeds]
"""

from __future__ import annotations

import json
import random
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_20261129 import dual as D

HERE = Path(__file__).parent
ARMS = ("IMMEDIATE", "OPD_UNI", "MPC2")
_menu, _phi = D.menu, D.phi
STATE = {"phase": None, "depth": 0}


class CCtx(D.Ctx):
    def __init__(self, *a):
        super().__init__(*a)
        self.c = {p: {"lp_req": 0, "lp_solve": 0, "sim_req": 0, "sim_eval": 0, "states": 0, "t": 0.0} for p in ("shared", "decision")}

    def lp(self, pi, k, u, allow_r):
        c = self.c[STATE["phase"]]
        c["lp_req"] += 1
        if (k, u, allow_r) not in self.lp_cache:
            c["lp_solve"] += 1
        return super().lp(pi, k, u, allow_r)

    def sim(self, pi, k, u, deg):
        c = self.c[STATE["phase"]]
        c["sim_req"] += 1
        if (k, u, deg) not in self.sim_cache:
            c["sim_eval"] += 1
        return super().sim(pi, k, u, deg)


def menu_wrapped(ctx, pi, held, ti, record=False):
    if STATE["depth"] == 0:                    # the root menu of the decision: shared cost
        STATE["phase"] = "shared"
        t = time.perf_counter()
        out = _menu(ctx, pi, held, ti, record)
        ctx.c["shared"]["t"] += time.perf_counter() - t
        STATE["phase"] = "decision"
        STATE["depth"] = 1
        return out
    ctx.c["decision"]["states"] += 1           # a successor-state menu (MPC2)
    return _menu(ctx, pi, held, ti, record)


def phi_wrapped(ctx, pi, held, mode):
    ctx.c["decision"]["states"] += 1           # a successor-state opportunity evaluation (OPD)
    return _phi(ctx, pi, held, mode)


D.menu, D.phi = menu_wrapped, phi_wrapped


def decide(arm, ctx, pi, held, ti, steps, memo):
    STATE["depth"] = 0
    t = time.perf_counter()
    it = D.choose(arm, ctx, pi, held, ti, steps, memo)
    total = time.perf_counter() - t
    STATE["depth"] = 0
    return it, total


def run_instance(seed, n_seq=D.E, mem=False):
    got = D.make(seed)
    if got is None:
        return []
    T, x, pi0, types, q, W, held0 = got
    out = []
    for tau in D.TAUS:
        if AB.vmax(T, pi0) > tau - 1e-9:
            continue
        for arm in ARMS:
            ctx = CCtx(T, W, types, q, tau)
            dec_times, totals, n_dec = [], [], 0
            if mem:
                tracemalloc.start()
            for e in range(n_seq):
                srng = random.Random(f"dual/seq/{seed}/{e}")
                seq = [srng.choices(range(len(q)), weights=q)[0] for _ in range(D.H)]
                rng = random.Random(f"dual/out/{seed}/{e}")
                pi, held = dict(pi0), held0
                for t_, ti in enumerate(seq):
                    before = ctx.c["shared"]["t"]
                    it, total = decide(arm, ctx, pi, held, ti, len(seq) - t_, {})
                    shared = ctx.c["shared"]["t"] - before
                    totals.append(total)
                    dec_times.append(total - shared)
                    n_dec += 1
                    M = it[4]
                    outs = list(M[x])
                    o = outs[rng.choices(range(len(outs)), weights=[M[x][k] for k in outs])[0]]
                    pi = {y: p * M[y].get(o, 0.0) for y, p in pi.items() if p * M[y].get(o, 0.0) > 1e-15}
                    if o[0] == "R":
                        held = held | {it[2]}
            peak = None
            if mem:
                peak = tracemalloc.get_traced_memory()[1]
                tracemalloc.stop()
            out.append({"seed": seed, "tau": tau, "arm": arm, "n_worlds": len(pi0), "decisions": n_dec,
                        "time_total_s": sum(totals), "time_shared_s": ctx.c["shared"]["t"],
                        "time_decision_s": sum(dec_times), "counters": ctx.c, "peak_mem_bytes": peak})
    return out


def summarize(rows):
    S = {}
    for arm in ARMS:
        rs = [r for r in rows if r["arm"] == arm]
        n = sum(r["decisions"] for r in rs)
        per = lambda f: sum(f(r) for r in rs) / n
        S[arm] = {
            "instances": len(rs), "decisions": n,
            "ms_per_decision_total": 1000 * per(lambda r: r["time_total_s"]),
            "ms_per_decision_shared_menu": 1000 * per(lambda r: r["time_shared_s"]),
            "ms_per_decision_decision_only": 1000 * per(lambda r: r["time_decision_s"]),
            "lp_solves_per_decision_shared": per(lambda r: r["counters"]["shared"]["lp_solve"]),
            "lp_solves_per_decision_decision": per(lambda r: r["counters"]["decision"]["lp_solve"]),
            "lp_requests_per_decision_decision": per(lambda r: r["counters"]["decision"]["lp_req"]),
            "sim_evals_per_decision_shared": per(lambda r: r["counters"]["shared"]["sim_eval"]),
            "sim_evals_per_decision_decision": per(lambda r: r["counters"]["decision"]["sim_eval"]),
            "successor_states_per_decision": per(lambda r: r["counters"]["decision"]["states"]),
            "median_instance_ms_per_decision": statistics.median(1000 * r["time_total_s"] / r["decisions"] for r in rs),
            "p95_instance_ms_per_decision": sorted(1000 * r["time_total_s"] / r["decisions"] for r in rs)[int(0.95 * (len(rs) - 1))],
        }
        mem = [r["peak_mem_bytes"] for r in rs if r["peak_mem_bytes"] is not None]
        if mem:
            S[arm]["peak_mem_kib_median"] = statistics.median(mem) / 1024
            S[arm]["peak_mem_kib_max"] = max(mem) / 1024
    return S


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    seeds = list(range(200000, 200000 + n))
    timing = [r for s in seeds for r in run_instance(s)]
    memory = [r for s in seeds for r in run_instance(s, n_seq=3, mem=True)]
    tsum = summarize(timing)
    msum = summarize(memory)
    for arm in ARMS:
        tsum[arm]["peak_mem_kib_median_3seq"] = msum[arm].get("peak_mem_kib_median")
        tsum[arm]["peak_mem_kib_max_3seq"] = msum[arm].get("peak_mem_kib_max")
    import platform
    out = {"seeds": [seeds[0], seeds[-1]], "python": platform.python_version(), "machine": platform.machine(),
           "summary": tsum, "rows_timing": timing}
    (HERE / "results" / "bench.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(tsum, indent=1))


if __name__ == "__main__":
    main()
