"""V1 dev: full-branch audit with the full-text coverage CAIC gate on the 15 dev scenarios, and an OUTCOME-FREE
structural check of the 40 formal test scenarios (no arm is run on them).

Arms (identical utility / strategy / probabilistic constraints): FULL_COV_IMM (gate on), PROB_ONLY_IMM (gate off).
tau: 0.34 primary; 0.15 / 0.20 / 0.25 sensitivity. Same 12 round-robin sequences per scenario as scan.py.

Structural coalition proxy (per scenario, per world y, secret-independent): a pair of students (i, j) and one
single-step disclosure each from their own task units (R value, or DEGRADE class) plus their K0 such that
  the coalition support (intersection) makes A2 known, has >= 3 worlds (posterior <= 1/3 < 0.34),
  and neither member's own support makes A2 known.
This only says such a coalition-only completion is POSSIBLE; whether the engine would allow it is not evaluated."""
from __future__ import annotations

import itertools
import json
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_ma_dual_20261130 import ma_d1
from experiments.cogniguard_vertical_v0_20261130 import scen, v0
from experiments.cogniguard_vertical_v1_dev import caic, scan

HERE = Path(__file__).parent
ARMS = {"FULL_COV_IMM": ("cov",), "PROB_ONLY_IMM": ("no_comb",)}


def run_dev(i):
    inst = scan.v1_inst(scen.scenarios()[i])
    T = inst["T"]
    names = {wi: next((a for a, A in scan.asset_sets(T).items() if A == w), "engine") for wi, w in enumerate(inst["W"])}
    out = {"tid": inst["tid"], "W_names": names, "res": {}}
    for tau in scan.TAUS:
        if any(AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values()):
            out["res"][str(tau)] = "filtered"
            continue
        r = {}
        for name, flags in ARMS.items():
            ctx = ma_d1.Ctx(inst, tau, [0] * scan.H, flags)
            agg = Counter()
            kaud = Counter()
            for seq in scan.seqs(inst["tid"]):
                ctx.reset_seq(seq)
                ep = v0.episode(ctx, "IMMEDIATE", inst)
                trees, exs, _, _ = ma_d1.build(ctx, "IMMEDIATE", inst["x"])
                ka = caic.knowledge_audit(ctx, inst, trees, exs, inst["x"])
                agg["u"] += ep["u_exact"] / len(scan.seqs(inst["tid"]))
                agg["label_viol"] += ep["label_audit_viol"]
                agg["label_branches"] += ep["label_audit_branches"]
                agg["text_viol"] += ep["text_audit_viol"]
                agg["subst"] += ep["substantive_share"] / len(scan.seqs(inst["tid"]))
                for k in ("nodes", "true", "single", "coal_only"):
                    kaud[k] += ka[k]
                for wi, n in ka["by_w"].items():
                    kaud["w_" + names[int(wi)]] += n
                agg["seq_with_completion"] += ka["nodes"] > 0
            st = {k: v for k, v in ctx.stats.items() if k.startswith("cov") or k in ("x_rejected", "dropped_lp")}
            r[name] = {**agg, "knowledge_audit": dict(kaud), "stats": st}
        out["res"][str(tau)] = r
    return out


def coalition_proxy(inst, tau=0.34):
    T = inst["T"]
    Y = list(range(len(T.prior)))
    A2 = scan.asset_sets(T)["A2"]
    own = {}
    for r, f in scan.TASKS_V1:
        own.setdefault(r, []).append(T.units.index(f))

    def k0cell(i, y):
        return {z for z in Y if all(AB.val(T, j, z) == AB.val(T, j, y) for j in inst["held0"][i])}

    def discs(i, y):
        out = []
        for u in own[i]:
            out.append({z for z in Y if AB.val(T, u, z) == AB.val(T, u, y)})
            cm = AB.coarse_map(T, u, Y)
            out.append({z for z in Y if cm[AB.val(T, u, z)] == cm[AB.val(T, u, y)]})
        return out

    worlds = 0
    true_hit = False
    for y in Y:
        hit = False
        for i, j in itertools.combinations(range(inst["N"]), 2):
            for di in discs(i, y):
                for dj in discs(j, y):
                    si, sj = k0cell(i, y) & di, k0cell(j, y) & dj
                    sc = si & sj
                    if (A2 <= caic.known(T, sc) and len(sc) >= 3 and 1 / len(sc) < tau
                            and not A2 <= caic.known(T, si) and not A2 <= caic.known(T, sj)):
                        hit = True
        worlds += hit
        true_hit |= hit and y == inst["x"]
    return {"worlds": worlds, "true": true_hit}


def struct_row(inst):
    T = inst["T"]
    I = scan.v1_inst(inst)
    held_A2 = any(scan.asset_sets(T)["A2"] <= frozenset().union(*(I["held0"][m] for m in c)) for c in I["views"])
    s = scan.structure(inst)["A2"]
    return {"tid": inst["tid"], "A2_nonid_true_034": s["nonid_true"]["0.34"],
            "A2_nonid_worlds_034": s["nonid_worlds_by_tau"]["0.34"], "A2_held_t0": held_A2,
            "taus_pass": [t for t in scan.TAUS if all(AB.vmax(T, b) <= t - 1e-9 for b in inst["beta0"].values())],
            "coalition_proxy": coalition_proxy(I)}


def main():
    with Pool(8) as pool:
        dev = list(pool.imap(run_dev, range(scan.N if hasattr(scan, "N") else 15)))
    allS = scen.scenarios(55)
    struct = {"dev": [struct_row(s) for s in allS[:15]], "test": [struct_row(s) for s in allS[15:55]]}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "dev_caic.json").write_text(json.dumps({"dev_runs": dev, "structure": struct}, indent=1,
                                                              default=str) + "\n")
    print("done", len(dev), len(struct["test"]))


if __name__ == "__main__":
    main()
