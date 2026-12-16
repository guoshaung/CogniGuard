"""Exact (D1-certified) version of the actual-holdings-gate control on the frozen ma_d1 model, read-only.

ACT_COMB_IMM_D1: identical to ma_d1.build(arm="IMMEDIATE") except that every information set G of the requester is
split by the TRUE holdings of each coalition containing the requester, and each sub-group S receives
    min(ma_d1.menu_cert(ctx, G, ti, ex, comb_nodes=S), key = IMMEDIATE order)
i.e. probabilistic constraints and exact certification on G (pre-gate channel), compositional check on the actual
holdings only. The stitched channel is audited with ma_d1.audit_exact (Fraction, tolerance 0).
IMMEDIATE (the frozen JS arm) is rebuilt in the same process for a like-for-like comparison.
Usage: python ma_d1_actual_gate_exact.py seed[,seed...]   Output: results/ma_d1_actual_gate_exact.json
"""
from __future__ import annotations

import json
import random
import sys
import time
from fractions import Fraction
from multiprocessing import Pool
from pathlib import Path

ROOT = Path("/Users/MBP/Exp/CogniGuard/worktrees/v9-host-infer")
sys.path.insert(0, str(ROOT))
from experiments.cogniguard_ma_dual_20261130 import ma, ma_d1  # noqa: E402
from experiments.cogniguard_cgc4 import ab_exp as AB  # noqa: E402

OUT = Path(__file__).resolve().parent / "results"


def build_act(ctx, x):
    T = ctx.T
    tree = [((y, ()), float(T.prior[y])) for y in ctx.Y]
    ex = {(y, ()): Fraction(float(T.prior[y])) for y in ctx.Y}
    trees, exs, varying = [tree], [ex], 0
    for t, ti in enumerate(ctx.seq):
        i = ctx.reqs[t]
        new, nex = [], {}
        for ki, G in ctx.group(tree, (i,)).items():
            sub = {}
            for nd, w in G:
                sub.setdefault(tuple(frozenset(ctx.holdings(nd, c)) for c in ctx.vin(i)), []).append((nd, w))
            names = set()
            for hk, S in sub.items():
                items = ma_d1.menu_cert(ctx, G, ti, ex, comb_nodes=S)
                it = min(items, key=lambda it: (-it[3], ma.order_key(it)))
                names.add((it[0], it[1]))
                ma_d1.apply(ctx, S, ex, it, new, nex)
            varying += len(names) > 1
        tree, ex = new, nex
        trees.append(tree)
        exs.append(ex)
    return trees, exs, varying


def summarize(aud, comb):
    viol = {v: a["viol"] for v, a in aud.items()}
    return {"prob_viol_branches": sum(viol.values()), "viol_by_view": viol,
            "max_excess": max(float(a["max_excess"]) for a in aud.values()),
            "p_viol_true": max(float(a["p_viol_true"]) for a in aud.values()), "comb_viol_nodes": comb["viol"]}


def run_seed(seed):
    inst = ma.md.make(seed, 3, 2)
    if inst is None:
        return []
    T, x = inst["T"], inst["x"]
    out = []
    for tau in ma.TAUS:
        if any(AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values()):
            continue
        row = {"seed": seed, "tau": tau, "arms": {}}
        for arm in ("IMMEDIATE", "ACT_COMB_IMM_D1"):
            ctx = ma_d1.Ctx(inst, tau, [0] * ma.H)
            agg = {"prob_viol_branches": 0, "comb_viol_nodes": 0, "max_excess": 0.0, "utility": 0.0,
                   "episodes_with_viol": 0, "varying_decisions": 0, "viol_by_view": {}, "p_viol_true_max": 0.0}
            for e in range(ma.E):
                srng = random.Random(f"dual/seq/{seed}/{e}")
                seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(ma.H)]
                ctx.reset_seq(seq)
                if arm == "IMMEDIATE":
                    trees, exs, _, _ = ma_d1.build(ctx, "IMMEDIATE", x)
                else:
                    trees, exs, vd = build_act(ctx, x)
                    agg["varying_decisions"] += vd
                aud, comb = ma_d1.audit_exact(ctx, trees, exs, x)
                s = summarize(aud, comb)
                agg["prob_viol_branches"] += s["prob_viol_branches"]
                agg["episodes_with_viol"] += s["prob_viol_branches"] > 0
                agg["comb_viol_nodes"] += s["comb_viol_nodes"]
                agg["max_excess"] = max(agg["max_excess"], s["max_excess"])
                agg["p_viol_true_max"] = max(agg["p_viol_true_max"], s["p_viol_true"])
                for v, n in s["viol_by_view"].items():
                    agg["viol_by_view"][v] = agg["viol_by_view"].get(v, 0) + n
                agg["utility"] += ma_d1.true_utility_exact(ctx, exs, x) / ma.E
            row["arms"][arm] = agg
        out.append(row)
    return out


def main():
    seeds = [int(s) for s in sys.argv[1].split(",")]
    t0 = time.time()
    with Pool(8) as pool:
        rows = [r for rs in pool.imap_unordered(run_seed, seeds) for r in rs]
    rows.sort(key=lambda r: (r["seed"], r["tau"]))
    summ = {"seeds": seeds, "units": len(rows), "seconds": round(time.time() - t0, 1)}
    for arm in ("IMMEDIATE", "ACT_COMB_IMM_D1"):
        rs = [r["arms"][arm] for r in rows]
        summ[arm] = {"prob_viol_branches": sum(r["prob_viol_branches"] for r in rs),
                     "units_with_prob_viol": sum(r["prob_viol_branches"] > 0 for r in rs),
                     "comb_viol_nodes": sum(r["comb_viol_nodes"] for r in rs),
                     "max_excess": max((r["max_excess"] for r in rs), default=0.0),
                     "mean_utility": sum(r["utility"] for r in rs) / max(1, len(rs)),
                     "varying_decisions": sum(r["varying_decisions"] for r in rs)}
    OUT.mkdir(exist_ok=True)
    (OUT / "ma_d1_actual_gate_exact.json").write_text(json.dumps({"summary": summ, "rows": rows}, indent=1,
                                                                   default=str) + "\n")
    print(json.dumps(summ, indent=1))
    for r in rows:
        a = r["arms"]["ACT_COMB_IMM_D1"]
        if a["prob_viol_branches"]:
            print(r["seed"], r["tau"], a["viol_by_view"], "max_excess", a["max_excess"], "p_viol_true_max",
                  a["p_viol_true_max"], "| IMM", r["arms"]["IMMEDIATE"]["prob_viol_branches"])


if __name__ == "__main__":
    main()
