"""V1 development-set structure scan (NOT a formal run, nothing frozen).

Dev set = the 15 V0 scenarios. Frozen engine (ma.py / ma_d1.py) and V0 binding/audits (v0.episode) are imported
unchanged. Declared assets added to the witness family:
  A1 answer-misconception diagnostic pair {answer, misconception};  A2 exam blueprint {subject, construct}.
Part A (structure only, no arm): per scenario and asset, the cell sizes |{y': f_A(y') = f_A(y)}| over the 8 worlds,
  whether the asset is constant over the domain (public at t=0), and whether some coalition holds it at t=0.
Part B (dev engine run): draft V1 task set (6 types, 2 per student, round-robin, H = 6), FULL_IMM (= frozen IMMEDIATE,
  comb gate on) vs PROB_ONLY_IMM (= frozen NO_COMB_IMM), same utility/strategy/other constraints, tau in
  {0.15, 0.20, 0.25, 0.34}. Reports comb-only blocks, asset completions (engine + coverage audit) and example cases
  in hypothetical worlds (never labelled with the actual secret)."""
from __future__ import annotations

import json
import random
import sys
from collections import Counter
from fractions import Fraction
from multiprocessing import Pool
from pathlib import Path

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_ma_dual_20261130 import ma, ma_d1
from experiments.cogniguard_vertical_v0_20261130 import scen, v0

HERE = Path(__file__).parent
H, E = 6, 12
TAUS = (0.15, 0.20, 0.25, 0.34)
ASSETS = {"A1": ("answer", "misconception"), "A2": ("subject", "construct")}
# draft V1 task set: (requester, unit). s2 can complete A1 alone; A2 needs a coalition.
TASKS_V1 = [(0, "subject"), (0, "answer"), (1, "construct"), (1, "misconception"), (2, "misconception"), (2, "answer")]
ARMS = {"FULL_IMM": ("IMMEDIATE", ()), "PROB_ONLY_IMM": ("IMMEDIATE", ("no_comb",))}


def asset_sets(T):
    return {a: frozenset(T.units.index(f) for f in fs) for a, fs in ASSETS.items()}


def structure(inst):
    T = inst["T"]
    Y = list(range(len(T.prior)))
    out = {}
    for a, A in asset_sets(T).items():
        key = {y: tuple(AB.val(T, j, y) for j in sorted(A)) for y in Y}
        sizes = [sum(key[z] == key[y] for z in Y) for y in Y]
        held = any(A <= frozenset().union(*(inst["held0"][i] for i in c)) for c in inst["views"])
        out[a] = {"cell_sizes": sorted(sizes), "constant": len(set(key.values())) == 1, "held_t0": held,
                  "nonid_worlds_by_tau": {str(t): sum(1 / s < t for s in sizes) for t in TAUS},
                  "nonid_true": {str(t): 1 / sizes[inst["x"]] < t for t in TAUS}}
    return out


def v1_inst(inst):
    T = inst["T"]
    I = dict(inst)
    I["types"] = [(T.units.index(f),) for _, f in TASKS_V1]
    I["req"] = [r for r, _ in TASKS_V1]
    I["q"] = [1 / len(TASKS_V1)] * len(TASKS_V1)
    I["W"] = list(inst["W"]) + [A for A in asset_sets(T).values() if A not in inst["W"]]
    return I


def seqs(tid):
    out = []
    for e in range(E):
        rng = random.Random(f"v1dev/seq/{tid}/{e}")
        out.append([rng.choice([k for k, (r, _) in enumerate(TASKS_V1) if r == t % 3]) for t in range(H)])
    return out


def cases(ctx, inst, trees, exs, A_sets, limit=3):
    """Asset completions in PROB_ONLY final tree (any world): view, sequence of (requester, unit, label), posterior."""
    T = inst["T"]
    got = []
    for nd, _ in trees[-1]:
        y, hist = nd
        for c in ctx.views:
            hc = set().union(*(inst["held0"][m] for m in c))
            for s, (u, o) in enumerate(hist):
                if ctx.reqs[s] in c and o[0] == "R":
                    hc.add(u)
            for a, A in A_sets.items():
                if A <= hc and not A <= set().union(*(inst["held0"][m] for m in c)):
                    b = {}
                    k = ctx.key(c, nd)
                    for nd2, p in exs[-1].items():
                        if ctx.key(c, nd2) == k:
                            b[nd2[0]] = b.get(nd2[0], Fraction(0)) + p
                    z = sum(b.values())
                    got.append({"asset": a, "view": c, "K0": [sorted(T.units[j] for j in inst["held0"][m]) for m in c],
                                "trace": [(ctx.reqs[s], T.units[u], o[0], str(o[1]) if len(o) > 1 else "")
                                          for s, (u, o) in enumerate(hist) if ctx.reqs[s] in c],
                                "posterior_V1": str(max(b.values()) / z), "support": sum(v > 0 for v in b.values())})
                    if len(got) >= limit:
                        return got
    return got


def run(i):
    S = scen.scenarios()
    inst0 = S[i]
    out = {"tid": inst0["tid"], "structure": structure(inst0), "res": {}}
    I = v1_inst(inst0)
    T = I["T"]
    A_sets = asset_sets(T)
    for tau in TAUS:
        if any(AB.vmax(T, b) > tau - 1e-9 for b in I["beta0"].values()):
            out["res"][str(tau)] = "filtered"
            continue
        r = {}
        for name, (arm, flags) in ARMS.items():
            ctx = ma_d1.Ctx(I, tau, [0] * H, flags)
            agg = Counter()
            ex = []
            for seq in seqs(I["tid"]):
                ctx.reset_seq(seq)
                ep = v0.episode(ctx, arm, I)
                agg["u"] += ep["u_exact"]
                agg["label_viol"] += ep["label_audit_viol"]
                agg["text_viol"] += ep["text_audit_viol"]
                agg["eng_comb_viol"] += ep["label_comb_viol"]
                agg["cov_new_completion_nodes"] += ep["cov_comb_viol_nodes"]
                agg["cov_new_completion_true"] += ep["cov_comb_viol_true"]
                agg["seq_with_completion"] += ep["cov_comb_viol_nodes"] > 0
                agg["subst"] += ep["substantive_share"]
                if name == "PROB_ONLY_IMM" and len(ex) < 3 and ep["label_comb_viol"]:
                    trees, exs, _, _ = ma_d1.build(ctx, arm, I["x"])
                    ex += cases(ctx, I, trees, exs, A_sets, 3 - len(ex))
            st = {k: v for k, v in ctx.stats.items() if "binds" in k or k.startswith("decisions")}
            r[name] = {**{k: (v / E if k in ("u", "subst") else v) for k, v in agg.items()}, "stats": st, "cases": ex}
        out["res"][str(tau)] = r
    return out


def main():
    n = len(scen.scenarios())
    with Pool(8) as pool:
        rows = list(pool.imap(run, range(n)))
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "scan.json").write_text(json.dumps(rows, indent=1, default=str) + "\n")
    print("done", len(rows))


if __name__ == "__main__":
    main()
