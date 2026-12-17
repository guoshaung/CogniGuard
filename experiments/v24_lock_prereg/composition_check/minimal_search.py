"""Exhaustive minimality check for the (b) counterexample in the N=1, single-step, single-unit family of P2b.

Family (= TESTS.md T1 P2b / t3_inst_n1 structure): N=1, requester A holds b (held0), witness {b,u}, one type A:[u],
binary secret (non-constant), cls_u a function of val_u (coarsening), priors in {1,2,3}^n (normalised),
tau in {1/2, 2/3, 3/4} with V1(prior) <= tau, metering in {frozen, x1}, controller IMMEDIATE (fengine).
Question: smallest n with PREM_v2 (G_K KM-v2-safe, G_P prob-safe) and J KM-v2-unsafe.
Enumerates value patterns (set partitions of worlds), class maps (set partitions of the value set), secrets, priors.
Deterministic enumeration, no seeds, exact Fraction.  Writes results/minimal_search.json.
"""
from __future__ import annotations

import itertools
import json
import sys
import time
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "semantics"))
from km2 import Inst, Model, V1, km2_branches  # noqa: E402


def set_partitions(xs):
    if not xs:
        yield []
        return
    first, rest = xs[0], xs[1:]
    for p in set_partitions(rest):
        for i in range(len(p)):
            yield p[:i] + [[first] + p[i]] + p[i + 1:]
        yield [[first]] + p


def run(n):
    Y = list(range(n))
    stats = {"n": n, "configs": 0, "prem_v2": 0, "b": 0, "examples": []}
    for vp in set_partitions(Y):
        val = {y: i for i, blk in enumerate(vp) for y in blk}
        for cp in set_partitions(list(range(len(vp)))):
            cmap = {v: j for j, blk in enumerate(cp) for v in blk}
            cls = {y: cmap[val[y]] for y in Y}
            for sec_t in itertools.product((0, 1), repeat=n):
                if len(set(sec_t)) < 2:
                    continue
                sec = dict(zip(Y, sec_t))
                for pr_t in itertools.product((1, 2, 3), repeat=n):
                    z = sum(pr_t)
                    prior = {y: F(p, z) for y, p in zip(Y, pr_t)}
                    for tau in (F(1, 2), F(2, 3), F(3, 4)):
                        if V1(prior, sec) > tau:
                            continue
                        for met in ("frozen", "x1"):
                            stats["configs"] += 1
                            I = Inst(Y, prior, sec, 1, 1, tau, [{"b", "u"}], {"u": val, "b": {y: "z" for y in Y}},
                                     {"u": cls, "b": {y: "z" for y in Y}}, [(0, ["u"])],
                                     held0={0: frozenset({"b"})}, metering=met)
                            M = Model(I)
                            tc, _ = I.build([0], "IMMEDIATE", "comb")
                            if km2_branches(M, tc[-1]):
                                continue
                            tp, _ = I.build([0], "IMMEDIATE", "prob")
                            if I.audit_prob(tp, [0]):
                                continue
                            stats["prem_v2"] += 1
                            tj, _ = I.build([0], "IMMEDIATE", "joint")
                            br = km2_branches(M, tj[-1])
                            if br:
                                stats["b"] += 1
                                if len(stats["examples"]) < 3:
                                    stats["examples"].append({"prior": [str(prior[y]) for y in Y], "sec": sec_t,
                                                              "val": [val[y] for y in Y], "cls": [cls[y] for y in Y],
                                                              "tau": str(tau), "metering": met,
                                                              "J_tree": {repr(k): str(w) for k, w in tj[-1].items()},
                                                              "causes": [b["cause"] for b in br]})
    return stats


if __name__ == "__main__":
    t0 = time.time()
    out = {}
    for n in (3, 4):
        out[n] = run(n)
        print(n, {k: v for k, v in out[n].items() if k != "examples"}, round(time.time() - t0, 1), flush=True)
    (HERE / "results" / "minimal_search.json").write_text(json.dumps(out, indent=1))
