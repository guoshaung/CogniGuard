"""Trace the exact ACT_COMB_IMM_D1 violations (5th scenario, in family) for given (seed, tau).
For every violating branch: step, requester, view, the view's observation, exact posterior vs threshold, and the
requester's information set split (how many actual-holdings sub-groups and which items they received).
Usage: python ma_d1_act_trace.py 200397:0.5 200357:0.5   Output: results/ma_d1_act_trace.json"""
from __future__ import annotations

import json
import random
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ma_d1_actual_gate_exact as A  # noqa: E402
ma, ma_d1, AB = A.ma, A.ma_d1, A.AB


def trace(seed, tau):
    inst = ma.md.make(seed, 3, 2)
    T, x = inst["T"], inst["x"]
    ctx = ma_d1.Ctx(inst, tau, [0] * ma.H)
    out = []
    for e in range(ma.E):
        srng = random.Random(f"dual/seq/{seed}/{e}")
        seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(ma.H)]
        ctx.reset_seq(seq)
        trees, exs, _ = A.build_act(ctx, x)
        tau_q = ctx.tau_q
        for t in range(len(seq)):
            i = ctx.reqs[t]
            pre, post = trees[t], trees[t + 1]
            for c in ctx.vin(i):
                gp = {kk: ma_d1.agg_ex(g, exs[t]) for kk, g in ctx.group(pre, c).items()}
                for kk, g in ctx.group(post, c).items():
                    b = ma_d1.agg_ex(g, exs[t + 1])
                    thr = max(tau_q, ma_d1.vmax_ex(T, gp[(kk[0], kk[1][:-1])]))
                    v = ma_d1.vmax_ex(T, b)
                    if v > thr:
                        # the requester's information sets at step t and how the actual-holdings gate split them
                        splits = []
                        for ki, G in ctx.group(pre, (i,)).items():
                            sub = {}
                            for nd, w in G:
                                sub.setdefault(tuple(sorted(tuple(sorted(ctx.holdings(nd, cc))) for cc in ctx.vin(i))),
                                               []).append(nd)
                            if len(sub) > 1:
                                splits.append({"infoset": repr(ki)[:160], "n_subgroups": len(sub),
                                               "holdings_patterns": [repr(h) for h in sub]})
                        out.append({"episode": e, "step": t + 1, "requester": i, "unit": T.units[inst["types"][seq[t]][0]],
                                    "view": c, "observation": repr(kk)[:300], "V1": str(v), "thr": str(thr),
                                    "V1_float": float(v), "thr_float": float(thr),
                                    "branch_mass": float(sum(b.values()) / sum(exs[t + 1].values())),
                                    "gate_splits_at_this_step": splits[:4],
                                    "witnesses": [[T.units[u] for u in sorted(w)] for w in inst["W"]],
                                    "requesters_by_task": inst["req"]})
    return out


def main():
    res = {}
    for arg in sys.argv[1:]:
        s, t = arg.split(":")
        res[arg] = trace(int(s), float(t))
        print(arg, len(res[arg]), "violating branches")
        for r in res[arg]:
            print("  ep", r["episode"], "step", r["step"], "req", r["requester"], "unit", r["unit"], "view", r["view"],
                  "V1", r["V1"], "thr", r["thr"], "mass", round(r["branch_mass"], 5))
    (Path(__file__).resolve().parent / "results" / "ma_d1_act_trace.json").write_text(json.dumps(res, indent=1) + "\n")


if __name__ == "__main__":
    main()
