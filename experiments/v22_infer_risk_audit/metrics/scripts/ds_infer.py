"""DS (cogniguard_dual_20261129, k = 1) + G5 subset: inference metrics by exact tree enumeration (read-only).

Frozen code imported unchanged from worktrees/v9-host-infer (dual.py, ab_exp.py) through the v18 export helpers
(ds_export.make_chooser / seqs_of / branches_o, the same chooser that reproduced the frozen run 690/690 x 7).
Float64 joint weights over worlds (no Fractions); the same 1e-15 branch floor as the frozen dual.branches.
Usage: python ds_infer.py <lo> <hi> <procs>   -> ../raw/ds_slots.csv.gz, ../raw/ds_amp.json
"""
from __future__ import annotations

import csv
import gzip
import json
import os
import sys
import time
from collections import defaultdict
from multiprocessing import Pool

FIN = "/Users/MBP/Exp/CogniGuard/worktrees/v9-host-infer/experiments/v18_prob_dist_20261214/finite"
sys.path.insert(0, FIN)
sys.dont_write_bytecode = True
import _common as C  # noqa: E402,F401  (puts v9-host-infer on sys.path, stubs pymysql)
import ds_export as X  # noqa: E402
from experiments.cogniguard_cgc4 import ab_exp as AB  # noqa: E402
from experiments.cogniguard_dual_20261129 import dual as D  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infer_core as IC  # noqa: E402

OUT = os.path.join(HERE, "..", "raw")
ARMS = D.ARMS + ("UNPROTECTED", "COMB_ONLY_RUNTIME", "PROB_ONLY")
G5_ROWS = "/Users/MBP/Exp/CogniGuard/worktrees/system-integration/results/system_validation/g5_finite_event/rows.json"


def yenc(T, u, o, pi):
    if o[0] == "X" and u is None:
        return (None, "BOT")
    vals = sorted({AB.val(T, u, y) for y in pi}, key=repr)
    if o[0] == "R":
        return (u, frozenset([o[1]]))
    if o[0] == "D":
        return (u, frozenset(v for i, v in enumerate(vals) if i % 2 == o[1]))
    return (u, frozenset(vals))


def sdist(T, g, Z0):
    sd = defaultdict(float)
    for y, p in g.items():
        sd[int(T.sidx[y])] += p / Z0
    return dict(sd)


def slot_levels(inst, tau, arm, seq, chooser):
    T, x, pi0, types, q, W, held0 = inst
    Z0 = sum(pi0.values())
    level = [((), dict(pi0), held0, (), ())]
    levels = [{(0, ()): ((), (), sdist(T, pi0, Z0))}]
    for t, ti in enumerate(seq):
        nxt, L = [], {}
        for hist, pi, held, dseq, yseq in level:
            it = chooser(pi, held, ti, len(seq) - t)
            for o, p, g, h2 in X.branches_o(pi, held, it):
                e = (it[2], o)
                h = hist + (e,)
                d2, y2 = dseq + (o[0],), yseq + (yenc(T, it[2], o, pi),)
                nxt.append((h, g, h2, d2, y2))
                L[(0, h)] = (d2, y2, sdist(T, g, Z0))
        level = nxt
        levels.append(L)
    return levels


def work(seed):
    t0 = time.time()
    inst = D.make(seed)
    if inst is None:
        return None
    T, x, pi0, types, q, W, held0 = inst
    s_true = int(T.sidx[x])
    seqs = X.seqs_of(seed, q)
    rows, amps = [], {}
    for tau in D.TAUS:
        if AB.vmax(T, pi0) > tau - 1e-9:
            continue
        for arm in ARMS:
            chooser, _ = X.make_chooser(arm, T, W, types, q, tau)
            for e, seq in enumerate(seqs):
                if arm == "PROB_ONLY":
                    chooser, _ = X.make_chooser(arm, T, W, types, q, tau)
                levels = slot_levels(inst, tau, arm, seq, chooser)
                Lm = levels[-1]

                def literal(nk, Lm=Lm):
                    dseq, yseq, _ = Lm[nk]
                    out = defaultdict(float)
                    for y, p in pi0.items():
                        if all(d == "X" or AB.val(T, ye[0], y) in ye[1] for d, ye in zip(dseq, yseq)):
                            out[int(T.sidx[y])] += p
                    return out
                r, amp = IC.analyze_slot(levels, tau, s_true, literal)
                r.update({"source": "DS", "arm": arm, "seed": seed, "tau": tau, "episode": e, "view": "0",
                          "coalition_size": 1, "structure": T.st.name, "n_worlds": len(pi0)})
                rows.append(r)
                a = amps.setdefault(arm, ({}, {}))
                IC.merge_hist(a[0], amp["o"])
                IC.merge_hist(a[1], amp["s"])
    return seed, rows, amps, time.time() - t0


def main(lo, hi, procs):
    os.makedirs(OUT, exist_ok=True)
    g5 = {(r["seed"], float(r["tau"])) for r in json.load(open(G5_ROWS))}
    out = gzip.open(os.path.join(OUT, f"ds_slots_{lo}_{hi}.csv.gz"), "wt", newline="")
    w = None
    amp_all = {}
    t0 = time.time()
    n = 0
    with Pool(procs) as pool:
        for got in pool.imap_unordered(work, range(lo, hi), chunksize=1):
            if got is None:
                continue
            seed, rows, amps, sec = got
            if not rows:
                continue
            for r in rows:
                r["g5"] = (seed, float(r["tau"])) in g5
            if w is None:
                w = csv.DictWriter(out, fieldnames=list(rows[0].keys()))
                w.writeheader()
            w.writerows(rows)
            for arm, (ao, as_) in amps.items():
                a = amp_all.setdefault(arm, [{}, {}])
                IC.merge_hist(a[0], {str(k): v for k, v in ao.items()})
                IC.merge_hist(a[1], {str(k): v for k, v in as_.items()})
            n += 1
            print(seed, round(sec, 1), len(rows), round(time.time() - t0), flush=True)
    out.close()
    json.dump(amp_all, open(os.path.join(OUT, f"ds_amp_{lo}_{hi}.json"), "w"))
    print("done", n, round(time.time() - t0))


if __name__ == "__main__":
    main(*(int(a) for a in sys.argv[1:4]))
