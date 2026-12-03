"""V1 + V5 (RESEARCH_DIRECTIONS section 4, A3_PROOF section 4) on the frozen dual instances.

Same instances, menu, safety rule and q as experiments/cogniguard_dual_20261129/dual.py (imported unchanged).
Evaluation is Bayesian over the public prior pi0 (expected utility over worlds in the cell and mechanism randomness),
for both the policy (ALG) and the offline benchmark OPT(sigma) (best public-adaptive menu policy knowing sigma).

V1  kern(pi0) for all tasks; J* = largest task subset whose kernel contains pi0 (guarantee scope); fallback kernel at the initial belief (every task has a degrade that is simulatable-safe and keeps
    every successor in the kernel; degrades do not change holdings, so the kernel ignores H).
V5  worst case over ALL task sequences sigma in T^H (H = 5, oblivious adversary):
        ratio(policy) = max_sigma OPT(sigma) / ALG(sigma)
    for IMMEDIATE, OPD_UNI, MPC2, OPT_MENU (frozen, expectation-optimal under q) and KERN (A4 rule: stay in the
    kernel and never serve below beta when a kernel-preserving item serves >= beta; ties by OPD_UNI score).
    Also: expected utility under q (i.i.d. tasks, horizon H) for each policy = the price of the reserve.
"""

from __future__ import annotations

import gzip
import itertools
import json
import sys
from multiprocessing import Pool
from pathlib import Path

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_20261129 import dual as D

OUT = Path(__file__).parent / "results"
POLICIES = ("IMMEDIATE", "OPD_UNI", "MPC2", "OPT_MENU", "KERN")
H = D.H


class Run:
    def __init__(self, T, W, types, q, tau, held0):
        self.ctx = D.Ctx(T, W, types, q, tau)
        self.T, self.types, self.q, self.held0 = T, types, q, held0
        self.memo_opt, self.kc, self.choice, self.alg, self.offl = {}, {}, {}, {}, {}
        self.J = tuple(range(len(types)))                  # task subset the kernel protects (set by run)

    def kern(self, pi, J=None):
        J = self.J if J is None else J
        k = (J, D.pkey(pi))
        if k in self.kc:
            return self.kc[k]
        self.kc[k] = True                                   # co-inductive: a cycle back to pi is fine
        ok = True
        for ti in J:
            if not any(it[0] == "D" and all(D.pkey(g) == k[1] or self.kern(g, J)
                                            for _, g, _ in D.branches(pi, self.held0, it))
                       for it in D.menu(self.ctx, pi, self.held0, ti)):
                ok = False
                break
        self.kc[k] = ok
        return ok

    def choose(self, pol, pi, held, ti, steps):
        key = (pol, D.pkey(pi), held, ti, steps)
        if key in self.choice:
            return self.choice[key]
        if pol != "KERN":
            it = D.choose(pol, self.ctx, pi, held, ti, steps, self.memo_opt)
        else:
            items = D.menu(self.ctx, pi, held, ti)
            keep = [it for it in items if all(self.kern(g) for _, g, _ in D.branches(pi, held, it))]
            serve = [it for it in keep if it[3] >= D.BETA - 1e-9]
            pool = serve or keep or items

            def score(it):
                return it[3] + sum(p * D.phi(self.ctx, g, h, "UNI") for p, g, h in D.branches(pi, held, it))
            it = min(pool, key=lambda it: (-score(it), D.order_key(it)))
        self.choice[key] = it
        return it

    def value(self, pol, pi, held, sigma):
        """Bayesian expected utility of the policy on the (remaining) sequence sigma."""
        if not sigma:
            return 0.0
        key = (pol, D.pkey(pi), held, sigma)
        if key in self.alg:
            return self.alg[key]
        it = self.choose(pol, pi, held, sigma[0], len(sigma))
        v = it[3] + sum(p * self.value(pol, g, h, sigma[1:]) for p, g, h in D.branches(pi, held, it))
        self.alg[key] = v
        return v

    def opt(self, pi, held, sigma):
        if not sigma:
            return 0.0
        key = (D.pkey(pi), held, sigma)
        if key in self.offl:
            return self.offl[key]
        v = max(it[3] + sum(p * self.opt(g, h, sigma[1:]) for p, g, h in D.branches(pi, held, it))
                for it in D.menu(self.ctx, pi, held, sigma[0]))
        self.offl[key] = v
        return v

    def leaves_kernel(self, pol, pi, held, sigma):  # within J*-sequences
        """Does the policy ever pick an item with a successor outside the kernel along sigma (any branch)?"""
        if not sigma:
            return False
        it = self.choose(pol, pi, held, sigma[0], len(sigma))
        br = D.branches(pi, held, it)
        if any(not self.kern(g) for _, g, _ in br):
            return True
        return any(self.leaves_kernel(pol, g, h, sigma[1:]) for _, g, h in br)


def run(seed):
    got = D.make(seed)
    if got is None:
        return None
    T, x, pi, types, q, W, held0 = got
    out = {"seed": seed, "name": T.st.name, "res": {}}
    for tau in D.TAUS:
        if AB.vmax(T, pi) > tau - 1e-9:
            continue
        R = Run(T, W, types, q, tau, held0)
        n = len(types)
        k0 = R.kern(pi)
        # largest protected task subset J* whose kernel contains pi0 (ties: lexicographically first)
        Jstar = ()
        for size in range(n, 0, -1):
            hit = [J for J in itertools.combinations(range(n), size) if R.kern(pi, J)]
            if hit:
                Jstar = hit[0]
                break
        R.J = Jstar
        seqs = list(itertools.product(range(n), repeat=H))
        jseqs = set(itertools.product(Jstar, repeat=H))
        res = {"kern0": k0, "Jstar": list(Jstar), "q_Jstar": float(sum(q[j] for j in Jstar)), "policies": {}}
        for pol in POLICIES:
            worst, wseq, worstJ, exp_q, exit_any = 0.0, None, 0.0, 0.0, False
            for s in seqs:
                o, a = R.opt(pi, held0, s), R.value(pol, pi, held0, s)
                r = float("inf") if a <= 1e-12 < o else (o / a if a > 1e-12 else 1.0)
                if r > worst:
                    worst, wseq = r, s
                if s in jseqs:
                    worstJ = max(worstJ, r)
                w = 1.0
                for ti in s:
                    w *= q[ti]
                exp_q += w * a / H
            if Jstar:
                exit_any = any(R.leaves_kernel(pol, pi, held0, s) for s in jseqs)
            res["policies"][pol] = {"worst_ratio": worst, "worst_seq": wseq, "worst_ratio_Jstar": worstJ,
                                    "exp_util_q": exp_q,
                                    "leaves_kernel_on_some_seq": exit_any}
        out["res"][str(tau)] = res
    return out


def main(stage):
    OUT.mkdir(parents=True, exist_ok=True)
    seeds = range(300000, 300020) if stage == "dry" else range(200000, 200400)
    with Pool(8) as pool:
        rows = [r for r in pool.imap_unordered(run, list(seeds), chunksize=1) if r and r["res"]]
    with gzip.open(OUT / f"v15_{stage}.json.gz", "wt") as h:
        json.dump(rows, h, default=str)
    print(stage, len(rows))


if __name__ == "__main__":
    main(sys.argv[1])
