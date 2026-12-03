"""Kernel-constrained OPD (K-OPD): OPD restricted to items that preserve a fallback kernel.

All arms share the A4 selection rule and differ only in the kernel they preserve:
    rule 1  keep  = items whose every successor lies in the kernel (with one step less remaining for K_H / K_HG)
    rule 2  serve = items in keep with immediate utility >= beta; pool = serve or keep
    choose  argmax_{pool} OPD_UNI score (it[3] + E phi_UNI(successor)), ties by the frozen menu order
Kernels (J = protected task subset):
    KERN  infinite-horizon fallback kernel, fallback = deterministic degrade D (as in v15.py)
    KH    step-indexed kernel  K_0 = everything,
          K_k(J) = {pi : every task j in J has a D item whose successors are all in K_{k-1}(J)}
          (D never changes holdings, so K_k ignores H)
    KHG   step-indexed, generalised fallback: any menu item (LP / R / D) with immediate utility >= beta whose
          successors (pi', H') are all in K_{k-1}(J); depends on H because R changes holdings
Guarantee (same argument as A4): if (pi0, H0) in K_H(J), then on every sequence in J^H the rule serves >= beta per step
(the fallback item is always in keep) and never leaves K_{k-1}; X keeps the state and K_k is decreasing in k, so tasks
outside J can always be handled.  Hence OPT/ALG <= 1/beta on J^H.
J* (per arm) = largest task subset whose kernel contains the initial state (ties: lexicographically first), as in v15.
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
H = D.H
BASE = ("OPD_UNI", "OPT_MENU")
KARMS = ("KERN", "KH", "KHG")
EPS = 1e-9


class Run:
    def __init__(self, T, W, types, q, tau, held0):
        self.ctx = D.Ctx(T, W, types, q, tau)
        self.q, self.types, self.held0 = q, types, held0
        self.memo_opt, self.kc, self.choice, self.alg, self.offl = {}, {}, {}, {}, {}
        self.J = {a: () for a in KARMS}

    # ---------------------------------------------------------------- kernels
    def kern_inf(self, pi, J):
        k = ("KERN", J, D.pkey(pi))
        if k in self.kc:
            return self.kc[k]
        self.kc[k] = True                                       # co-inductive
        ok = all(any(it[0] == "D" and all(D.pkey(g) == k[2] or self.kern_inf(g, J)
                                          for _, g, _ in D.branches(pi, self.held0, it))
                     for it in D.menu(self.ctx, pi, self.held0, ti))
                 for ti in J)
        self.kc[k] = ok
        return ok

    def kern_step(self, arm, pi, held, J, k):
        if k <= 0 or not J:
            return True
        if arm == "KH":
            held = self.held0                                   # D-only kernel ignores holdings
        key = (arm, J, k, D.pkey(pi), held)
        if key in self.kc:
            return self.kc[key]
        ok = True
        for ti in J:
            fb = False
            for it in D.menu(self.ctx, pi, held, ti):
                if (it[0] == "D" if arm == "KH" else it[3] >= D.BETA - EPS) and \
                        all(self.kern_step(arm, g, h, J, k - 1) for _, g, h in D.branches(pi, held, it)):
                    fb = True
                    break
            if not fb:
                ok = False
                break
        self.kc[key] = ok
        return ok

    def in_kern(self, arm, pi, held, J, k):
        """Is the state in the arm's kernel with k steps remaining?"""
        return self.kern_inf(pi, J) if arm == "KERN" else self.kern_step(arm, pi, held, J, k)

    # ---------------------------------------------------------------- policies
    def choose(self, pol, pi, held, ti, steps):
        key = (pol, D.pkey(pi), held, ti, steps)
        if key in self.choice:
            return self.choice[key]
        if pol in BASE:
            it = D.choose(pol, self.ctx, pi, held, ti, steps, self.memo_opt)
        else:
            arm, J = pol if isinstance(pol, tuple) else (pol, self.J[pol])
            items = D.menu(self.ctx, pi, held, ti)
            keep = [it for it in items
                    if all(self.in_kern(arm, g, h, J, steps - 1) for _, g, h in D.branches(pi, held, it))]
            serve = [it for it in keep if it[3] >= D.BETA - EPS]
            pool = serve or keep or items

            def score(it):
                return it[3] + sum(p * D.phi(self.ctx, g, h, "UNI") for p, g, h in D.branches(pi, held, it))
            it = min(pool, key=lambda it: (-score(it), D.order_key(it)))
        self.choice[key] = it
        return it

    def value(self, pol, pi, held, sigma):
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

    def leaves(self, pol, arm, pi, held, sigma):
        """Does policy pol ever pick an item with a successor outside arm's kernel (any branch) along sigma?"""
        if not sigma:
            return False
        it = self.choose(pol, pi, held, sigma[0], len(sigma))
        br = D.branches(pi, held, it)
        J = self.J[arm]
        if any(not self.in_kern(arm, g, h, J, len(sigma) - 1) for _, g, h in br):
            return True
        return any(self.leaves(pol, arm, g, h, sigma[1:]) for _, g, h in br)


def jstar(R, arm, pi, n):
    for size in range(n, 0, -1):
        for J in itertools.combinations(range(n), size):
            if R.in_kern(arm, pi, R.held0, J, H):
                return J
    return ()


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
        full = tuple(range(n))
        res = {"kern0": {a: R.in_kern(a, pi, held0, full, H) for a in KARMS}, "Jstar": {}, "q_Jstar": {},
               "policies": {}}
        for a in KARMS:
            R.J[a] = jstar(R, a, pi, n)
            res["Jstar"][a] = list(R.J[a])
            res["q_Jstar"][a] = float(sum(q[j] for j in R.J[a]))
        seqs = list(itertools.product(range(n), repeat=H))
        jseqs = {a: set(itertools.product(R.J[a], repeat=H)) for a in KARMS}
        for pol in BASE + KARMS:
            worst, worstJ, exp_q = 0.0, {a: 0.0 for a in KARMS}, 0.0
            for s in seqs:
                o, v = R.opt(pi, held0, s), R.value(pol, pi, held0, s)
                r = float("inf") if v <= 1e-12 < o else (o / v if v > 1e-12 else 1.0)
                worst = max(worst, r)
                for a in KARMS:
                    if s in jseqs[a]:
                        worstJ[a] = max(worstJ[a], r)
                w = 1.0
                for ti in s:
                    w *= q[ti]
                exp_q += w * v / H
            rec = {"worst_ratio": worst, "worst_ratio_Jstar": worstJ, "exp_util_q": exp_q}
            if pol in KARMS and R.J[pol]:
                rec["leaves_own_kernel"] = any(R.leaves(pol, pol, pi, held0, s) for s in jseqs[pol])
            res["policies"][pol] = rec
        # frontier (descriptive): KH with every kernel-feasible protected subset J (the scope knob)
        front = []
        for size in range(1, n + 1):
            for J in itertools.combinations(range(n), size):
                if not R.in_kern("KH", pi, held0, J, H):
                    continue
                pol = ("KH", J)
                eu = wj = 0.0
                for s in seqs:
                    v = R.value(pol, pi, held0, s)
                    w = 1.0
                    for ti in s:
                        w *= q[ti]
                    eu += w * v / H
                for s in itertools.product(J, repeat=H):
                    o, v = R.opt(pi, held0, s), R.value(pol, pi, held0, s)
                    wj = max(wj, float("inf") if v <= 1e-12 < o else (o / v if v > 1e-12 else 1.0))
                front.append({"J": list(J), "q_J": float(sum(q[j] for j in J)), "exp_util_q": eu, "worst_ratio_J": wj})
        res["frontier_KH"] = front
        out["res"][str(tau)] = res
    return out


def main(stage):
    OUT.mkdir(parents=True, exist_ok=True)
    seeds = range(300000, 300020) if stage == "dry" else range(200000, 200400)
    with Pool(8) as pool:
        rows = [r for r in pool.imap_unordered(run, list(seeds), chunksize=1) if r and r["res"]]
    with gzip.open(OUT / f"kopd_{stage}.json.gz", "wt") as h:
        json.dump(rows, h, default=str)
    print(stage, len(rows))


if __name__ == "__main__":
    main(sys.argv[1])
