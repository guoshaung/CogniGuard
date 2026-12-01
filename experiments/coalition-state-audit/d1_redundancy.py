"""Direction-3 audit (no core change): how much cross-coalition probabilistic work does frozen D1 repeat, and does
the exact channel admit a shared product-form state?

Runs the frozen D1 builder (ma_d1.build, arm IMMEDIATE) on the D1 DRY seeds 300000-300019 (N=3, k=2), first valid
tau, 2 episodes each, then inspects the exact trees post hoc:
  R1 per decision: constraint states (view c containing the requester x hidden state of c), distinct normalised
     beliefs within the decision and across the run; LP/sim cache statistics from the frozen ctx.stats.
  R2 conditional independence: for every node (y, h) of every exact tree, P(h | y) == prod_m P(h_m | y)
     (h_m = entries of requester m) -- exact Fractions.
  R3 sizes: global nodes vs sum_m |{(y, h_m)}| vs pair views |{(y, h_a, h_b)}|.
  R4 thresholds: share of constraint states whose pre-belief V1 > tau (relaxed threshold thr = V1 > tau).
  R5 conic redundancy: for each pair view at a decision, hidden-state belief vectors (unnormalised, over the
     decision's worlds) lying in the conic hull of the others (exactly redundant LP rows when all thresholds = tau).
Output: results/coalition-state-audit/d1_redundancy.json
"""
import json
import random
import sys
import time
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy.optimize import linprog

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.cogniguard_cgc4 import ab_exp as AB                       # noqa: E402
from experiments.cogniguard_dual_followup_20261130 import md              # noqa: E402
from experiments.cogniguard_ma_dual_20261130 import ma, ma_d1              # noqa: E402

OUT = ROOT / "results" / "coalition-state-audit"
SEEDS = range(300000, 300020)
EPIS = 2


def members_hist(ctx, hist, m):
    return tuple((s, e) for s, e in enumerate(hist) if ctx.reqs[s] == m)


def ci_check(ctx, ex):
    T = ctx.T
    marg = defaultdict(Fraction)
    for (y, h), w in ex.items():
        p = w / Fraction(float(T.prior[y]))
        for m in range(ctx.N):
            marg[(m, y, members_hist(ctx, h, m))] += p
    bad = 0
    for (y, h), w in ex.items():
        lhs = w / Fraction(float(T.prior[y]))
        rhs = Fraction(1)
        for m in range(ctx.N):
            rhs *= marg[(m, y, members_hist(ctx, h, m))]
        bad += lhs != rhs
    per_member = sum(len({(y, members_hist(ctx, h, m)) for (y, h) in ex}) for m in range(ctx.N))
    pairs = {f"{a}{b}": len({(y, members_hist(ctx, h, a), members_hist(ctx, h, b)) for (y, h) in ex})
             for a in range(ctx.N) for b in range(a + 1, ctx.N)}
    return bad, len(ex), per_member, pairs


def in_cone(v, others):
    if not others:
        return False
    A = np.array(others).T
    res = linprog(np.zeros(len(others)), A_eq=A, b_eq=v, bounds=[(0, None)] * len(others), method="highs")
    return res.status == 0


def analyse_run(ctx, trees, exs, tau, glob):
    r = defaultdict(int)
    for t, tree in enumerate(trees[:-1]):
        i = ctx.reqs[t]
        ex = exs[t]
        for _, G in ctx.group(tree, (i,)).items():
            worlds = sorted({nd[0] for nd, _ in G})
            grp = ma_d1.groups_for(ctx, G, i)
            r["decisions"] += 1
            local = set()
            per_view = defaultdict(list)
            for c, g in grp:
                b = ma_d1.agg_ex(g, ex)
                z = sum(b.values())
                key = tuple(sorted((y, p / z) for y, p in b.items()))
                local.add(key)
                glob.add(key)
                r["constraint_states"] += 1
                r[f"states_view_size_{len(c)}"] += 1
                if ma_d1.vmax_ex(ctx.T, b) > Fraction(tau).limit_denominator(10 ** 6):
                    r["states_relaxed_thr"] += 1
                if len(c) > 1:
                    per_view[c].append((np.array([float(b.get(y, 0)) for y in worlds]),
                                        ma_d1.vmax_ex(ctx.T, b) <= Fraction(tau).limit_denominator(10 ** 6)))
            r["distinct_beliefs_within_decisions"] += len(local)
            for c, vs in per_view.items():
                for j, (v, fixed) in enumerate(vs):
                    others = [w for k, (w, _) in enumerate(vs) if k != j]
                    if len(vs) > 1:
                        r["pair_states_checked"] += 1
                        if fixed and in_cone(v, others):
                            r["pair_states_conic_redundant_fixed_tau"] += 1
    return r


def main():
    rows = []
    for seed in SEEDS:
        inst = md.make(seed, 3, 2)
        if inst is None:
            continue
        T = inst["T"]
        taus = [tau for tau in md.TAUS if not any(AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values())]
        if not taus:
            continue
        tau = taus[0]
        ctx = ma_d1.Ctx(inst, tau, [0] * md.H, ())
        agg_r, glob = defaultdict(int), set()
        ci_bad = ci_nodes = 0
        sizes = []
        t0 = time.perf_counter()
        for e in range(EPIS):
            srng = random.Random(f"dual/seq/{seed}/{e}")
            seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(md.H)]
            ctx.reset_seq(seq)
            trees, exs, _, _ = ma_d1.build(ctx, "IMMEDIATE", inst["x"])
            for k, v in analyse_run(ctx, trees, exs, tau, glob).items():
                agg_r[k] += v
            for ex in exs:
                b, n, pm, pr = ci_check(ctx, ex)
                ci_bad += b
                ci_nodes += n
            sizes.append({"global_nodes_final": len(exs[-1]), "sum_member_states_final": ci_check(ctx, exs[-1])[2],
                          "pair_view_states_final": ci_check(ctx, exs[-1])[3]})
        st = ctx.stats
        rows.append({"seed": seed, "name": T.st.name, "worlds": int((T.prior > 0).sum()), "tau": tau,
                     **agg_r, "distinct_beliefs_across_run": len(glob),
                     "lp_requests": st.get("lp_requests"), "lp_solves": st.get("lp_solves"),
                     "sim_evals": st.get("sim_evals"), "ci_violations": ci_bad, "ci_nodes_checked": ci_nodes,
                     "sizes": sizes, "secs": round(time.perf_counter() - t0, 1)})
        print(rows[-1], flush=True)
    tot = defaultdict(float)
    for r in rows:
        for k, v in r.items():
            if isinstance(v, (int, float)) and k not in ("seed", "worlds", "tau", "secs"):
                tot[k] += v
    res = {"seeds_used": len(rows), "totals": dict(tot), "rows": rows}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "d1_redundancy.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    print(json.dumps(res["totals"], indent=1))


if __name__ == "__main__":
    main()
