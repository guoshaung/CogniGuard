"""In-family probe of the '5th scenario' on the frozen multi-principal model (ma.py, D1 family), read-only.

Arms (same instances, same task sequences, same menu function, same audit as ma.run):
  IMMEDIATE      frozen ma arm: comb check worst case over the requester's information set G (joint screening).
  ACT_COMB_IMM   sequential control with an ACTUAL-holdings composition gate: G is split by the true holdings of
                 every coalition containing the requester (what ReleaseGate / the host gate read from the ledger);
                 the probabilistic constraints are still built on G as if one item applied to all of G (pre-gate
                 channel, ma.menu(..., comb_nodes=sub-group)); IMMEDIATE on that menu; the stitched decisions form the
                 actual channel, audited exactly like every frozen arm (ma.audit, float, tolerance 1e-7).
Nothing in the worktree is modified: ma / md / ab_exp are imported unchanged (PYTHONDONTWRITEBYTECODE=1).
Usage: python ma_actual_gate_probe.py <first_seed> <n_seeds> [E]
Output: results/ma_actual_gate_probe_<first>_<n>.json
"""
from __future__ import annotations

import json
import random
import sys
import time
from pathlib import Path

ROOT = Path("/Users/MBP/Exp/CogniGuard/worktrees/v9-host-infer")
sys.path.insert(0, str(ROOT))
from experiments.cogniguard_ma_dual_20261130 import ma  # noqa: E402
from experiments.cogniguard_cgc4 import ab_exp as AB  # noqa: E402

OUT = Path(__file__).resolve().parent / "results"


def build_act(ctx, x):
    tree = [((y, ()), float(ctx.T.prior[y])) for y in ctx.Y]
    trees, split_decisions, varying = [tree], 0, 0
    for t, ti in enumerate(ctx.seq):
        i = ctx.reqs[t]
        new = []
        for ki, G in ctx.group(tree, (i,)).items():
            sub = {}
            for nd, w in G:
                hk = tuple(frozenset(ctx.holdings(nd, c)) for c in ctx.vin(i) if len(c) <= ctx.k)
                sub.setdefault(hk, []).append((nd, w))
            names = set()
            for hk, S in sub.items():
                items = ma.menu(ctx, G, ti, comb_nodes=S)
                it = min(items, key=lambda it: (-it[3], ma.order_key(it)))
                names.add((it[0], it[1]))
                for p, nn in ma.extend(S, it):
                    new.extend(nn)
            split_decisions += len(sub) > 1
            varying += len(names) > 1
        tree = new
        trees.append(tree)
    return trees, split_decisions, varying


def build_imm(ctx, x):
    trees, _, _ = ma.build(ctx, "IMMEDIATE", x)
    return trees


def main():
    first, n = int(sys.argv[1]), int(sys.argv[2])
    E = int(sys.argv[3]) if len(sys.argv) > 3 else ma.E
    rows, t0 = [], time.time()
    for seed in range(first, first + n):
        inst = ma.md.make(seed, 3, 2)
        if inst is None:
            continue
        T, x = inst["T"], inst["x"]
        for tau in ma.TAUS:
            if any(AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values()):
                continue
            row = {"seed": seed, "tau": tau, "episodes": E, "arms": {}}
            for arm in ("IMMEDIATE", "ACT_COMB_IMM"):
                ctx = ma.Ctx(inst, tau, [0] * ma.H)
                agg = {"prob_viol_branches": 0, "comb_viol_nodes": 0, "max_excess": 0.0, "p_viol_true": 0.0,
                       "utility": 0.0, "episodes_with_prob_viol": 0, "split_decisions": 0, "varying_decisions": 0,
                       "viol_by_view": {}}
                for e in range(E):
                    srng = random.Random(f"dual/seq/{seed}/{e}")
                    seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(ma.H)]
                    ctx.reset_seq(seq)
                    if arm == "IMMEDIATE":
                        trees = build_imm(ctx, x)
                    else:
                        trees, sd, vd = build_act(ctx, x)
                        agg["split_decisions"] += sd
                        agg["varying_decisions"] += vd
                    aud, comb = ma.audit(ctx, trees, x)
                    pv = sum(v["viol"] for v in aud.values())
                    agg["prob_viol_branches"] += pv
                    agg["episodes_with_prob_viol"] += pv > 0
                    agg["comb_viol_nodes"] += comb["viol"]
                    agg["max_excess"] = max(agg["max_excess"], max(v["max_excess"] for v in aud.values()))
                    agg["p_viol_true"] += max(v["p_viol_true"] for v in aud.values()) / E
                    agg["utility"] += ma.true_utility(ctx, trees, x) / E
                    for vname, v in aud.items():
                        agg["viol_by_view"][vname] = agg["viol_by_view"].get(vname, 0) + v["viol"]
                row["arms"][arm] = agg
            rows.append(row)
            print(seed, tau, {a: (r["prob_viol_branches"], r["comb_viol_nodes"], round(r["utility"], 4),
                                  r["varying_decisions"]) for a, r in row["arms"].items()}, flush=True)
    OUT.mkdir(exist_ok=True)
    summ = {"units": len(rows), "seconds": round(time.time() - t0, 1)}
    for arm in ("IMMEDIATE", "ACT_COMB_IMM"):
        rs = [r["arms"][arm] for r in rows]
        summ[arm] = {"prob_viol_branches": sum(r["prob_viol_branches"] for r in rs),
                     "units_with_prob_viol": sum(r["prob_viol_branches"] > 0 for r in rs),
                     "comb_viol_nodes": sum(r["comb_viol_nodes"] for r in rs),
                     "max_excess": max((r["max_excess"] for r in rs), default=0.0),
                     "mean_utility": sum(r["utility"] for r in rs) / max(1, len(rs)),
                     "varying_decisions": sum(r["varying_decisions"] for r in rs),
                     "split_decisions": sum(r["split_decisions"] for r in rs)}
    path = OUT / f"ma_actual_gate_probe_{first}_{n}.json"
    path.write_text(json.dumps({"summary": summ, "rows": rows}, indent=1) + "\n")
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
