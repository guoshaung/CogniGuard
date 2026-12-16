"""Exact U* vs frozen controllers on the frozen DS instances (experiments/cogniguard_dual_20261129/dual.py).

Selection rule (fixed before any LP was solved; size only, never results):
  units   = every valid (seed, tau) of the frozen main range 200000-200399 (same filter as dual.run);
  part A  = H = 5, the frozen episode sequences (dual/seq/{seed}/{e}, e < 12, de-duplicated); a unit is included
            iff EVERY one of its sequences has a merged/pruned tree with at most CAP_A variables;
  part B  = H = 2, non-anticipative (task types random with the frozen q); included iff the chance tree has at
            most CAP_B variables;
  part C  = the same at H = 3 with CAP_C (added after parts A/B to measure how the clairvoyance and
            controller gaps grow with H; the cap is again a size rule fixed before solving).
Per unit and sequence: U*_joint (exact [lb, ub]), U*_prob-only, U*_comb-only, non-refusal feasibility (joint /
prob-only, with and without degrade), the closed-form positive-service condition, and the exact Bayes and at-x
expected utility of every frozen controller (IMMEDIATE, MINLEAK, MPC2, OPD_UNI, OPD_COMB, OPD_PROB, OPT_MENU).
    python run_ds.py size        # sizes only -> results/ds_sizes.json
    python run_ds.py A | B       # results/ds_partA.json.gz, results/ds_partB.json.gz
"""

from __future__ import annotations

import gzip
import json
import random
import sys
import time
import traceback
from fractions import Fraction
from multiprocessing import Pool
from pathlib import Path

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_20261129 import dual as D
from experiments.v23_core_question.optimal import opt_core as O

HERE = Path(__file__).parent
RES = HERE / "results"
CAP_A = 20_000
CAP_B = 20_000
H_B = 2
SEEDS = range(200000, 200400)
SIZE_LIM = 2 * 10 ** 5


def units():
    out = []
    for seed in SEEDS:
        g = D.make(seed)
        if g is None:
            continue
        T, x, pi, types, q, W, held0 = g
        for tau in D.TAUS:
            if AB.vmax(T, pi) > tau - 1e-9:
                continue
            out.append((seed, tau))
    return out


def seqs_of(seed, q):
    s = []
    for e in range(12):
        srng = random.Random(f"dual/seq/{seed}/{e}")
        sq = tuple(srng.choices(range(len(q)), weights=q)[0] for _ in range(D.H))
        s.append(sq)
    return s


def count(M, seq=None, H=None):
    tot = 0
    st = [(0, frozenset(range(M.n)), M.held0)]
    Hh = len(seq) if seq is not None else H
    while st:
        t, cl, held = st.pop()
        if t == Hh:
            continue
        for ti in ([seq[t]] if seq is not None else range(len(M.q))):
            for kind, ut, add, L, tag in M.labels(ti, held):
                cc = cl & L
                if len({M.sec[c] for c in cc}) < M.need:
                    continue
                tot += len(cc)
                if tot > SIZE_LIM:
                    return SIZE_LIM + 1
                st.append((t + 1, cc, held | {add} if add is not None else held))
    return tot


def size_unit(u):
    seed, tau = u
    M = O.Model(seed, tau)
    sq = seqs_of(seed, M.q)
    return {"seed": seed, "tau": tau, "n_worlds": sum(len(m) for m in M.members), "n_classes": M.n,
            "A_sizes": [count(M, seq=s) for s in sorted(set(sq))], "B_size": count(M, H=H_B)}


def lp_value(seed, tau, seq=None, H=None, **kw):
    try:
        M = O.Model(seed, tau, **kw)
        tr = O.Tree(M, seq=list(seq) if seq is not None else None, H=H)
        res = tr.solve()
        return -res.fun
    except RuntimeError:
        return None


def pos_condition(M, seq):
    """Closed form: U* > 0 iff some step's task has a non-refuse output, legal at the root holdings, whose legal set
    covers at least ceil(1/tau) secrets (OPTIMAL.md Prop. 2.1)."""
    for ti in seq:
        for kind, ut, add, L, tag in M.labels(ti, M.held0):
            if ut > 0 and len({M.sec[c] for c in L}) >= M.need:
                return True
    return False


def part_a(u):
    seed, tau = u
    t0 = time.perf_counter()
    try:
        M = O.Model(seed, tau)
        sq = seqs_of(seed, M.q)
        T, x, pi, types, q, W, held0 = D.make(seed)
        ctxs = {arm: D.Ctx(T, W, types, q, tau) for arm in D.ARMS}
        memos = {arm: {} for arm in D.ARMS}
        per_seq = {}
        for s in sorted(set(sq)):
            tr = O.Tree(M, seq=list(s))
            cert = tr.certify()
            r = {"nvar": tr.nvar, "U_float": cert["float_value"], "U_lb": str(cert["lb_exact"]) if cert["lb_exact"] is not None else None,
                 "U_lb_f": float(cert["lb_exact"]) if cert["lb_exact"] is not None else None,
                 "U_ub": str(cert["ub_exact"]), "U_ub_f": float(cert["ub_exact"]),
                 "cert_margin": str(cert["margin"]),
                 "U_prob_only": lp_value(seed, tau, seq=s, no_comb=True),
                 "U_comb_only": lp_value(seed, 1, seq=s),
                 "nonrefusal_joint": lp_value(seed, tau, seq=s, no_x=True) is not None,
                 "nonrefusal_prob_only": lp_value(seed, tau, seq=s, no_x=True, no_comb=True) is not None,
                 "nonrefusal_joint_noD": lp_value(seed, tau, seq=s, no_x=True, no_d=True) is not None,
                 "nonrefusal_prob_only_noD": lp_value(seed, tau, seq=s, no_x=True, no_d=True, no_comb=True) is not None,
                 "U_joint_noD": lp_value(seed, tau, seq=s, no_d=True),
                 "pos_condition": pos_condition(M, s), "ctrl": {}}
            for arm in D.ARMS:
                vb, vx = O.controller_values(seed, tau, arm, seq=list(s), ctx=ctxs[arm], memo=memos[arm])
                r["ctrl"][arm] = {"bayes": float(vb), "at_x": float(vx)}
            per_seq["".join(map(str, s))] = r
        return {"seed": seed, "tau": tau, "name": T.st.name, "n_classes": M.n, "n_worlds": len(pi),
                "episodes": ["".join(map(str, s)) for s in sq], "per_seq": per_seq,
                "sec": time.perf_counter() - t0}
    except Exception as e:
        return {"seed": seed, "tau": tau, "error": repr(e), "tb": traceback.format_exc()}


def part_b(u, H_B=H_B):
    seed, tau = u
    t0 = time.perf_counter()
    try:
        M = O.Model(seed, tau)
        T, x, pi, types, q, W, held0 = D.make(seed)
        tr = O.Tree(M, H=H_B)
        cert = tr.certify()
        out = {"seed": seed, "tau": tau, "name": T.st.name, "nvar": tr.nvar,
               "U_NA_lb": float(cert["lb_exact"]) if cert["lb_exact"] is not None else None,
               "U_NA_ub": float(cert["ub_exact"]), "U_NA_lb_exact": str(cert["lb_exact"]), "ctrl": {}}
        # clairvoyant: expectation over all |types|^H sequences of the fixed-sequence optimum
        import itertools
        cl = 0.0
        for s in itertools.product(range(len(q)), repeat=H_B):
            w = 1.0
            for ti in s:
                w *= float(M.qn[ti])
            cl += w * lp_value(seed, tau, seq=s)
        out["U_clairvoyant"] = cl
        out["U_NA_prob_only"] = lp_value(seed, tau, H=H_B, no_comb=True)
        out["U_NA_comb_only"] = lp_value(seed, 1, H=H_B)
        for arm in D.ARMS:
            vb, vx = O.controller_values(seed, tau, arm, seq=None, H=H_B)
            out["ctrl"][arm] = {"bayes": float(vb), "at_x": float(vx)}
        out["sec"] = time.perf_counter() - t0
        return out
    except Exception as e:
        return {"seed": seed, "tau": tau, "error": repr(e), "tb": traceback.format_exc()}


H_C = 3
CAP_C = 30_000


def size_c(u):
    seed, tau = u
    M = O.Model(seed, tau)
    return {"seed": seed, "tau": tau, "C_size": count(M, H=H_C)}


def part_c(u):
    return part_b(u, H_B=H_C)


def main(stage):
    RES.mkdir(exist_ok=True)
    if stage == "sizeC":
        with Pool(8) as pool:
            rows = list(pool.imap(size_c, units(), chunksize=2))
        (RES / "ds_sizes_C.json").write_text(json.dumps({"CAP_C": CAP_C, "H_C": H_C, "rows": rows}))
        print(sum(r["C_size"] <= CAP_C for r in rows), len(rows))
        return
    if stage == "C":
        sel = [(r["seed"], r["tau"]) for r in json.loads((RES / "ds_sizes_C.json").read_text())["rows"] if r["C_size"] <= CAP_C]
        t0 = time.time()
        with Pool(8) as pool:
            rows = list(pool.imap_unordered(part_c, sel, chunksize=1))
        with gzip.open(RES / "ds_partC.json.gz", "wt") as h:
            json.dump({"selected": len(sel), "H": H_C, "rows": rows}, h)
        print("C", len(sel), "errors", sum("error" in r for r in rows), "wall", time.time() - t0)
        return
    if stage == "size":
        with Pool(8) as pool:
            rows = list(pool.imap(size_unit, units(), chunksize=2))
        (RES / "ds_sizes.json").write_text(json.dumps({"CAP_A": CAP_A, "CAP_B": CAP_B, "H_B": H_B, "rows": rows}))
        for cap in (5_000, 10_000, 20_000, 50_000, 100_000):
            print(cap, sum(max(r["A_sizes"]) <= cap for r in rows), sum(r["B_size"] <= cap for r in rows), len(rows))
        return
    sizes = json.loads((RES / "ds_sizes.json").read_text())["rows"]
    if stage == "A":
        sel = [(r["seed"], r["tau"]) for r in sizes if max(r["A_sizes"]) <= CAP_A]
        fn = part_a
    else:
        sel = [(r["seed"], r["tau"]) for r in sizes if r["B_size"] <= CAP_B]
        fn = part_b
    t0 = time.time()
    with Pool(8) as pool:
        rows = list(pool.imap_unordered(fn, sel, chunksize=1))
    with gzip.open(RES / f"ds_part{stage}.json.gz", "wt") as h:
        json.dump({"selected": len(sel), "rows": rows}, h)
    print(stage, len(sel), "errors", sum("error" in r for r in rows), "wall", time.time() - t0)


if __name__ == "__main__":
    main(sys.argv[1])
