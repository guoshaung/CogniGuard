"""Feasibility tests F1 (decision latency) and F3 (simulatability vs a host-style gate) for the minimal dual-semantic
deployment (FEASIBILITY_PLAN.md, PREREG_FEAS.md).  Uses the frozen controller at d9b47bb unchanged.

Run:  python3 feas_f1_f3.py <worktree at d9b47bb> <out.json> [n_instances]
F1  per-decision wall time of the frozen controller (choose = menu construction, LP, exact certification and
    selection for one requester information set), N in {2, 3}, all views protected (k = N), arms IMMEDIATE, OPD_UNI.
F3  for every decision (requester information set G): the controller issues one item for all hidden states in G by
    construction; we check this explicitly, and compare with a host-style gate that decides each candidate unit from
    the *actual* holdings of the hidden state (comb_ok on a single node, all coalitions).  A group "leaks" when the
    host-style decision vector differs between hidden states in G.  MD_IMM (frozen positive control: decisions depend
    on the joint hidden state) is reported alongside.
"""
import json
import random
import sys
import time
from pathlib import Path

import numpy as np


def main(wt, out, n_inst=60):
    sys.path.insert(0, wt)
    import importlib
    md = importlib.import_module("experiments.cogniguard_dual_followup_20261130.md")
    ma = importlib.import_module("experiments.cogniguard_ma_dual_20261130.ma")
    d1 = importlib.import_module("experiments.cogniguard_ma_dual_20261130.ma_d1")
    AB = importlib.import_module("experiments.cogniguard_cgc4.ab_exp")
    lat = []
    orig_choose = d1.choose

    def timed_choose(*a, **k):
        t0 = time.perf_counter()
        r = orig_choose(*a, **k)
        lat.append((time.perf_counter() - t0) * 1e3)
        return r

    d1.choose = timed_choose
    res = {}
    for N in (2, 3):
        F1 = {"IMMEDIATE": [], "OPD_UNI": []}
        F3 = {"groups": 0, "controller_items_per_group_gt1": 0, "hoststyle_varies": 0, "hoststyle_varies_true": 0,
              "md_groups": 0, "md_varies": 0}
        seed, used = 410000, 0
        while used < n_inst and seed < 410400:
            inst = md.make(seed, N, N)
            seed += 1
            if inst is None:
                continue
            T, x = inst["T"], inst["x"]
            ok_tau = [tau for tau in ma.TAUS if not any(AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values())]
            if not ok_tau:
                continue
            used += 1
            for tau in ok_tau:
                for arm in ("IMMEDIATE", "OPD_UNI", "MD_IMM"):
                    ctx = d1.Ctx(inst, tau, [0] * ma.H)
                    for e in range(ma.E):
                        srng = random.Random(f"dual/seq/{seed - 1}/{e}")
                        seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(ma.H)]
                        ctx.reset_seq(seq)
                        lat.clear()
                        trees, exs, decisions, hidden = d1.build(ctx, arm, x)
                        if arm != "MD_IMM":
                            F1[arm].extend(lat)
                        for t, (tree, dec) in enumerate(zip(trees[:-1], decisions)):
                            i, ti = ctx.reqs[t], seq[t]
                            for ki, G in ctx.group(tree, (i,)).items():
                                if arm == "MD_IMM":
                                    F3["md_groups"] += 1
                                    items = dec[ki]
                                    if len({(it[0], it[1]) for it in items.values()}) > 1:
                                        F3["md_varies"] += 1
                                    continue
                                if arm != "IMMEDIATE":
                                    continue
                                F3["groups"] += 1
                                if isinstance(dec[ki], dict):
                                    F3["controller_items_per_group_gt1"] += 1
                                vecs = {tuple(ctx.comb_ok([(nd, w)], i, u, kmax=N) for u in ctx.types[ti])
                                        for nd, w in G}
                                if len(vecs) > 1:
                                    F3["hoststyle_varies"] += 1
                                    if any(nd[0] == x for nd, _ in G):
                                        F3["hoststyle_varies_true"] += 1
        for arm, xs in F1.items():
            a = np.array(xs)
            F1[arm] = {"n": int(a.size), "p50_ms": float(np.percentile(a, 50)), "p95_ms": float(np.percentile(a, 95)),
                       "max_ms": float(a.max())}
        res[N] = {"instances": used, "F1": F1, "F3": F3}
        print(N, json.dumps(res[N]))
    Path(out).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 60)
