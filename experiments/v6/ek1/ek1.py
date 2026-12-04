"""E-K1: offline k-sensitivity of the frozen multi-principal dual-semantics controller (PREREG_EK1.md).

Reuses the frozen code unchanged: md.make (instances), ma_d1.Ctx / build / audit_exact / true_utility_exact.
The only new logic is bookkeeping:
  * common instance set: an instance is used only if md.make(seed, N, k=N) is valid; the k-policy instance is the
    same instance with the view family restricted to |c| <= k (restrict()).  tests check restrict() == md.make(seed,N,k)
    whenever the latter exists, so no instance is altered;
  * cross-audit: a policy built with views <= k is audited by audit_exact on the full context (all views <= N);
    results are split by view size j, so "protected" (j <= k) and "beyond k" (j > k) violations are reported apart.
"""

from __future__ import annotations

import copy
import gzip
import json
import random
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from experiments.cogniguard_dual_followup_20261130 import md  # noqa: E402
from experiments.cogniguard_ma_dual_20261130 import ma_d1  # noqa: E402
from experiments.cogniguard_cgc4 import ab_exp as AB  # noqa: E402

HERE = Path(__file__).parent
ARMS = ("IMMEDIATE", "OPD_UNI")
SEEDS = {"dev": range(400000, 400020), "main": range(410000, 410400)}


def restrict(inst_n: dict, k: int) -> dict:
    """Same instance, view family restricted to coalitions of size <= k (what md.make(seed, N, k) builds)."""
    inst = copy.copy(inst_n)
    inst["k"] = k
    inst["views"] = [c for c in inst_n["views"] if len(c) <= k]
    inst["beta0"] = {c: b for c, b in inst_n["beta0"].items() if len(c) <= k}
    return inst


def comb_by_size(ctx_n, trees, exs, x):
    """Combinatorial audit of the final tree split by coalition size (same predicate as ma_d1.audit_exact)."""
    final, fex = trees[-1], exs[-1]
    ztrue = sum(p for (y, _), p in fex.items() if y == x)
    out = {}
    for j in range(1, ctx_n.N + 1):
        views = [c for c in ctx_n.views if len(c) == j]
        viol, pv = 0, 0.0
        for nd, _ in final:
            if any(any(w <= ctx_n.holdings(nd, c) for w in ctx_n.W) for c in views):
                viol += 1
                if nd[0] == x:
                    pv += float(fex[nd] / ztrue)
        out[j] = {"nodes": len(final), "viol": viol, "p_viol_true": pv}
    return out


def prob_by_size(aud):
    out = {}
    for view, r in aud.items():
        j = view.count("/") + 1
        o = out.setdefault(j, {"branches": 0, "viol": 0, "p_viol_true_max": 0.0, "max_excess": -1.0})
        o["branches"] += r["branches"]
        o["viol"] += r["viol"]
        o["p_viol_true_max"] = max(o["p_viol_true_max"], r["p_viol_true"])
        o["max_excess"] = max(o["max_excess"], r["max_excess"])
    return out


def run(seed: int, N: int, ks=None, arms=ARMS):
    inst_n = md.make(seed, N, N)
    if inst_n is None:
        return None
    T, x = inst_n["T"], inst_n["x"]
    ks = ks or list(range(1, N + 1))
    out = {"seed": seed, "N": N, "name": T.st.name, "n_worlds": int((T.prior > 0).sum()), "req": inst_n["req"],
           "res": {}}
    for tau in md.TAUS:
        if any(AB.vmax(T, b) > tau - 1e-9 for b in inst_n["beta0"].values()):
            continue                                       # same eligibility rule as ma_d1.run, on the k = N views
        rt = {}
        for k in ks:
            inst_k = restrict(inst_n, k)
            for arm in arms:
                ctx_k = ma_d1.Ctx(inst_k, tau, [0] * md.H)
                ctx_n = ma_d1.Ctx(inst_n, tau, [0] * md.H)
                per = []
                t0 = time.perf_counter()
                for e in range(md.E):
                    srng = random.Random(f"dual/seq/{seed}/{e}")
                    seq = [srng.choices(range(len(inst_n["q"])), weights=inst_n["q"])[0] for _ in range(md.H)]
                    ctx_k.reset_seq(seq)
                    ctx_n.reset_seq(seq)
                    trees, exs, _, _ = ma_d1.build(ctx_k, arm, x)
                    aud, comb_all = ma_d1.audit_exact(ctx_n, trees, exs, x)
                    per.append({"u": ma_d1.true_utility_exact(ctx_k, exs, x),
                                "prob": prob_by_size(aud),
                                "comb": comb_by_size(ctx_n, trees, exs, x),
                                "comb_all_viol": comb_all["viol"],
                                "tree_nodes": [len(t) for t in trees]})
                st = {kk: v for kk, v in ctx_k.stats.items() if kk != "hidden"}
                st["wall_ms"] = (time.perf_counter() - t0) * 1e3
                st["n_views"] = len(inst_k["views"])
                rt[f"k{k}/{arm}"] = {"utility": float(np.mean([p["u"] for p in per])), "per_episode": per,
                                     "stats": st}
        out["res"][str(tau)] = rt
    return out if out["res"] else None


def _run(args):
    seed, N = args
    try:
        return run(seed, N)
    except Exception as e:  # recorded, never silently dropped
        import traceback
        return {"seed": seed, "N": N, "error": repr(e), "tb": traceback.format_exc()}


def main(stage: str, N: int, procs: int):
    seeds = SEEDS[stage]
    t0 = time.time()
    with Pool(procs) as pool:
        rows = [r for r in pool.imap_unordered(_run, [(s, N) for s in seeds], chunksize=1) if r]
    path = HERE / "results" / f"ek1_{stage}_N{N}_raw.json.gz"
    path.parent.mkdir(exist_ok=True)
    with gzip.open(path, "wt") as h:
        json.dump(rows, h, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print(json.dumps({"stage": stage, "N": N, "instances": len(rows), "errors": sum("error" in r for r in rows),
                      "wall_s": round(time.time() - t0, 1), "out": str(path.relative_to(ROOT))}))


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 4)
