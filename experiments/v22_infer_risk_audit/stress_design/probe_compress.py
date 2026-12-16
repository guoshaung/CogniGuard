"""Probe 3 (NOT a formal experiment; pure Python, no frozen code touched): exactness and cost of the
sufficient-statistic (count) compression for an intrinsically noisy channel, vs. the naive history tree.

Toy: |Y| worlds = secret s in {0,1} x nuisance z in {0..Z-1}; prior uniform or skewed (fixed values below).
Each round a requester asks one of R distinct request types (fixed round-robin order, i.e. not the same request).
Request type r returns a binary signal whose likelihood depends on (s, z): P(1 | s, z) = a_r if s == z % 2 ... see
lik(). The governor uses a FIXED policy that depends only on the requester's sufficient state (counts): it refuses
(output X, uninformative) when the current exact posterior max_s P(s | counts) exceeds thr, else releases.
This is a history-dependent policy, measurable w.r.t. counts, so compression must stay exact.
Checks: (i) the set of (max posterior, mass) pairs at every step is identical (exact Fractions) for naive and
compressed trees, up to T_naive; (ii) state counts and wall time up to T = 50 for the compressed tree.
"""
from __future__ import annotations

import json
import sys
import time
from fractions import Fraction as F
from math import comb
from pathlib import Path

HERE = Path(__file__).parent


def setup(Z, LR, R, skew):
    Y = [(s, z) for s in (0, 1) for z in range(Z)]
    ps1 = F(1, 2) if not skew else F(1, 5)
    prior = {y: (ps1 if y[0] == 1 else 1 - ps1) / Z for y in Y}
    # request type r: signal informative about s with likelihood ratio LR on a subset of nuisance values
    hi = LR / (1 + LR)                       # P(sig=1 | s=1) = hi, P(sig=1 | s=0) = 1 - hi  -> LR = hi / (1 - hi)
    def lik(r, y):
        s, z = y
        if (z + r) % 3 == 0:                 # this request is uninformative for these nuisance values
            return F(1, 2)
        return hi if s == 1 else 1 - hi
    return Y, prior, lik


def vmax(b):
    p1 = sum(w for (s, _), w in b.items() if s == 1)
    z = sum(b.values())
    return max(p1, z - p1) / z


def naive(Y, prior, lik, R, T, thr):
    nodes = [((y, ()), w) for y, w in prior.items()]
    log = []
    for t in range(T):
        r = t % R
        groups = {}
        for (y, h), w in nodes:
            groups.setdefault(h, []).append(((y, h), w))
        new = []
        for h, G in groups.items():
            b = {nd[0]: w for nd, w in G}
            refuse = vmax(b) > thr
            for (y, hh), w in G:
                if refuse:
                    new.append(((y, hh + ("X",)), w))
                else:
                    p = lik(r, y)
                    new.append(((y, hh + (1,)), w * p))
                    new.append(((y, hh + (0,)), w * (1 - p)))
        nodes = new
        groups = {}
        for (y, h), w in nodes:
            groups.setdefault(h, {})[y] = groups.setdefault(h, {}).get(y, 0) + w
        log.append(sorted((vmax(b), sum(b.values())) for b in groups.values()))
    return log, len(nodes)


def compressed(Y, prior, lik, R, T, thr, keep_log=True):
    # state key = (counts of (r, 1), counts of (r, 0)) per request type; X adds no likelihood factor
    nodes = {(y, ((0,) * R, (0,) * R)): w for y, w in prior.items()}
    log, t0 = [], time.perf_counter()
    sizes = []
    for t in range(T):
        r = t % R
        groups = {}
        for (y, k), w in nodes.items():
            groups.setdefault(k, {})[y] = w
        new = {}
        for k, b in groups.items():
            refuse = vmax(b) > thr
            for y, w in b.items():
                if refuse:
                    new[(y, k)] = new.get((y, k), 0) + w
                else:
                    p = lik(r, y)
                    c1, c0 = list(k[0]), list(k[1])
                    c1[r] += 1
                    k1 = (tuple(c1), k[1])
                    c0[r] += 1
                    k0 = (k[0], tuple(c0))
                    new[(y, k1)] = new.get((y, k1), 0) + w * p
                    new[(y, k0)] = new.get((y, k0), 0) + w * (1 - p)
        nodes = new
        groups = {}
        for (y, k), w in nodes.items():
            groups.setdefault(k, {})[y] = w
        sizes.append(len(groups))
        if keep_log:
            log.append(sorted((vmax(b), sum(b.values())) for b in groups.values()))
    return log, sizes, time.perf_counter() - t0


def merge(log):
    out = []
    for step in log:
        acc = {}
        for v, m in step:
            acc[v] = acc.get(v, 0) + m
        out.append(sorted(acc.items()))
    return out


if __name__ == "__main__":
    res = {}
    Z, R = 8, 3
    thr = F(9, 10)
    for LR in (F(3), F(739, 100)):           # e^1 ~ 2.72 is not rational; use 3 (Warner p=3/4) and e^2 ~ 7.39
        for skew in (False, True):
            Y, prior, lik = setup(Z, LR, R, skew)
            Tn = 12
            t0 = time.perf_counter()
            ln, nn = naive(Y, prior, lik, R, Tn, thr)
            tn = time.perf_counter() - t0
            lc, sz, tc = compressed(Y, prior, lik, R, Tn, thr)
            same = merge(ln) == merge(lc)
            row = {"naive_T": Tn, "naive_nodes": nn, "naive_s": tn, "compressed_s_same_T": tc, "exact_equal": same}
            for T in (20, 50):
                _, sz, tc = compressed(Y, prior, lik, R, T, thr, keep_log=False)
                row[f"T{T}_states_last"] = sz[-1]
                row[f"T{T}_s"] = tc
                row[f"T{T}_bound"] = comb(T // R + 1 + 1, 1) ** R
            res[f"LR={float(LR):.2f},skew={skew}"] = row
            print(res, flush=True)
    (HERE / "probe_compress.json").write_text(json.dumps(res, indent=1, default=str))
