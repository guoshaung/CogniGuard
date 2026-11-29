"""P1 diagnosis: does the coalition-aware mechanism of md.py leak through its own dependence on partners' private
knowledge (v0.3 condition C2)?

At the first step of each (instance, tau, task type) with requester i, the md.py mechanism LP_u is computed from the
TRUE coalition views {i, j}, whose cells depend on partner j's private unit values. Principal i alone does not know
those values. Its true observation model is the MIXTURE mechanism
    M'(o | x) = M_{theta(x)}(o | x),   theta(x) = (cell of {i,j} containing x, cell of {i,l} containing x),
i.e. the mechanism the system would have used had the true world been x. We rebuild M' over i's whole support and
compute i's real posterior after each output with positive probability. A violation is max_s P_i(s | o) > thr_i.
Also reported: how often M' differs from the mechanism md.py assumes i knows (the true-world mechanism)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_followup_20261130 import md

HERE = Path(__file__).parent


def mechanism_for_world(inst, tau, i, u, allow_r, xw):
    """md.py's LP_u as the system would build it if the true world were xw (same K0 masks, initial step)."""
    T = inst["T"]
    beta = {}
    for c in inst["views"]:
        km = 0
        for j in c:
            km |= inst["K0"][j]
        beta[c] = {y: float(T.prior[y]) for y in md.cell(T, km, xw)}
    ctx = md.Ctx({**inst, "beta0": beta}, tau)
    got = ctx.lp(beta, i, u, allow_r)
    return (got[0] if got else None), beta


def main(n=200):
    stats = {"cases": 0, "mechanism_depends_on_partner": 0, "violations": 0, "max_excess": 0.0, "examples": []}
    for seed in range(200000, 200000 + n):
        inst = md.make(seed, 3, 2)
        if inst is None:
            continue
        T, x = inst["T"], inst["x"]
        for tau in md.TAUS:
            if any(AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values()):
                continue
            for ti, opts in enumerate(inst["types"]):
                i = inst["req"][ti]
                bi = inst["beta0"][(i,)]
                thr = max(tau, AB.vmax(T, bi))
                ctx = md.Ctx(inst, tau)
                for u in opts:
                    allow_r = ctx.comb_ok(inst["held0"], i, u)
                    Mx, _ = mechanism_for_world(inst, tau, i, u, allow_r, x)
                    if Mx is None:
                        continue
                    stats["cases"] += 1
                    mix, by_sig = {}, {}
                    pairs = [c for c in inst["views"] if i in c and len(c) > 1]
                    for y in bi:                          # i cannot tell which partner cells are true
                        sig = tuple(int(T.gid[inst["K0"][c[0]] | inst["K0"][c[1]], y]) for c in pairs)
                        if sig not in by_sig:             # the mechanism depends on y only through the partner cells
                            by_sig[sig] = mechanism_for_world(inst, tau, i, u, allow_r, y)[0]
                        My = by_sig[sig]
                        mix[y] = My[y] if My is not None else {("X",): 1.0}
                    differs = any(abs(mix[y].get(o, 0.0) - Mx[y].get(o, 0.0)) > 1e-6 for y in bi for o in set(mix[y]) | set(Mx[y]))
                    stats["mechanism_depends_on_partner"] += differs
                    outs = {o for d in mix.values() for o in d}
                    worst = 0.0
                    for o in outs:
                        g = {y: p * mix[y].get(o, 0.0) for y, p in bi.items() if p * mix[y].get(o, 0.0) > 1e-15}
                        if g:
                            worst = max(worst, AB.vmax(T, g) - thr)
                    if worst > 1e-7:
                        stats["violations"] += 1
                        stats["max_excess"] = max(stats["max_excess"], worst)
                        if len(stats["examples"]) < 5:
                            stats["examples"].append({"seed": seed, "tau": tau, "task": ti, "requester": i, "unit": u,
                                                      "excess": worst, "structure": T.st.name})
    stats["share_dependent"] = stats["mechanism_depends_on_partner"] / max(1, stats["cases"])
    stats["share_violating"] = stats["violations"] / max(1, stats["cases"])
    (HERE / "results" / "diag_c2.json").write_text(json.dumps(stats, indent=1) + "\n")
    print(json.dumps(stats, indent=1))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 200)
