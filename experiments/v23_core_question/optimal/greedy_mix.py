"""IMMEDIATE_MIX: the myopic controller with the FULL one-step joint-safe channel space (one LP over all options of
the task at once, degrade family as in opt_core) instead of the frozen menu (one LP per option). It is the correct
"combinatorial gate then probabilistic gate" greedy without the one-option-per-step restriction.
Evaluated exactly (Bayes) at H = 2, non-anticipative, on the part-B units, to split
U*_NA - IMMEDIATE = (IMMEDIATE_MIX - IMMEDIATE) [menu restriction] + (U*_NA - IMMEDIATE_MIX) [myopia].
The LP vertex returned by HiGHS breaks ties (documented). Output: results/ds_greedy_mix.json"""
import gzip, json
from fractions import Fraction
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from experiments.v23_core_question.optimal import opt_core as O, run_ds as R

HERE = Path(__file__).parent


def step(seed, tau, belief, held, ti):
    M = O.Model(seed, tau)
    z = sum(belief.values())
    M.p = [Fraction(belief.get(c, 0.0) / z) for c in range(M.n)]
    M.held0 = held
    tr = O.Tree(M, seq=[ti])
    res = tr.solve()
    kids = []
    for k in tr.children[0]:
        b = {c: float(res.x[tr.var[(k, c)]]) for c in tr.nodes[k][3] if (k, c) in tr.var and res.x[tr.var[(k, c)]] > 1e-12}
        if b:
            kids.append((sum(b.values()), b, tr.nodes[k][4]))
    return -res.fun, kids


def value(seed, tau, H):
    M = O.Model(seed, tau)

    def rec(belief, held, t):
        if t == H:
            return 0.0
        v = 0.0
        for ti, qt in enumerate(M.qn):
            u, kids = step(seed, tau, belief, held, ti)
            v += float(qt) * (u + sum(p * rec(b, h, t + 1) for p, b, h in kids))
        return v
    return rec({c: float(M.p[c]) for c in range(M.n)}, M.held0, 0) / H


def job(r):
    try:
        return {"seed": r["seed"], "tau": r["tau"], "IMMEDIATE_MIX": value(r["seed"], r["tau"], R.H_B),
                "U_NA": r["U_NA_ub"], **{a: r["ctrl"][a]["bayes"] for a in ("IMMEDIATE", "OPD_UNI", "MPC2", "OPT_MENU")}}
    except Exception as e:
        return {"seed": r["seed"], "tau": r["tau"], "error": repr(e)}


if __name__ == "__main__":
    B = [r for r in json.load(gzip.open(HERE / "results/ds_partB.json.gz", "rt"))["rows"] if "error" not in r]
    with Pool(8) as p:
        rows = p.map(job, B)
    ok = [r for r in rows if "error" not in r]
    m = {k: float(np.mean([r[k] for r in ok])) for k in ("U_NA", "IMMEDIATE_MIX", "IMMEDIATE", "OPD_UNI", "MPC2", "OPT_MENU")}
    out = {"units": len(ok), "errors": len(rows) - len(ok), "means": m,
           "IMMEDIATE_MIX_minus_OPT_MENU": {"mean": float(np.mean([r["IMMEDIATE_MIX"] - r["OPT_MENU"] for r in ok])),
                                            "n_pos": int(sum(r["IMMEDIATE_MIX"] - r["OPT_MENU"] > 1e-6 for r in ok)),
                                            "n_neg": int(sum(r["IMMEDIATE_MIX"] - r["OPT_MENU"] < -1e-6 for r in ok))},
           "U_NA_minus_IMMEDIATE_MIX": {"mean": float(np.mean([r["U_NA"] - r["IMMEDIATE_MIX"] for r in ok])),
                                        "n_pos": int(sum(r["U_NA"] - r["IMMEDIATE_MIX"] > 1e-6 for r in ok)),
                                        "min": float(min(r["U_NA"] - r["IMMEDIATE_MIX"] for r in ok))},
           "rows": rows}
    (HERE / "results/ds_greedy_mix.json").write_text(json.dumps(out))
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))
