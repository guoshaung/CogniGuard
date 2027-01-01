"""V54 data-driven candidate priors (pure functions; no engine import, no file access).

Candidate priors are drawn from the Dirichlet posterior of the target student's behaviour class on the support
classes of an instance: Dir(c_v + ALPHA) with c_v the number of TRAIN submissions of class v and the symmetric
prior parameter ALPHA = 1/2.  Only this factor is sampled; the hidden test pair is uniform by construction and has no
training counts.  Samples are quantised to exact rationals (denominator DEN, every class >= 1/DEN, exact sum 1) so
that the exact certification of the V41 / V43 engine can be used unchanged.

Nesting: one stream gives K_MAX draws; the K-candidate set is the first K draws (K = 5 is a subset of K = 10, ...).
Training-size curve: one seeded permutation of the question's train submissions; the N-subsample is its first N
entries (N = 10 is a subset of N = 20, ...).  The reference prior of the curve is the posterior mean
(c_v + ALPHA) / (n + m * ALPHA), which is defined and strictly positive for any counts, including all zero.
"""
from __future__ import annotations

import random
from fractions import Fraction as F

ALPHA = F(1, 2)
DEN = 10 ** 6
K_GRID = (5, 10, 20, 40)
K_MAX = 40
N_GRID = (10, 20, 40, 80)


def quantize(xs, den=DEN):
    """positive floats (any scale) -> Fractions n_j / den with n_j >= 1 and exact sum 1.
    The largest component absorbs the rounding remainder (ties: the first)."""
    s = float(sum(xs))
    if not s > 0:
        xs, s = [1.0] * len(xs), float(len(xs))
    n = [max(1, int(round(x / s * den))) for x in xs]
    j = max(range(len(n)), key=lambda i: (n[i], -i))
    n[j] += den - sum(n)
    assert n[j] >= 1 and sum(n) == den, n
    return [F(v, den) for v in n]


def dirichlet_candidates(counts, support, stream, k_max=K_MAX, alpha=ALPHA, den=DEN):
    """k_max draws from Dir(counts[v] + alpha), v in `support` (fixed order) -> [{class: Fraction}]."""
    rng = random.Random(stream)
    out = []
    for _ in range(k_max):
        g = [rng.gammavariate(counts[v] + float(alpha), 1.0) for v in support]
        out.append(dict(zip(support, quantize(g, den))))
    return out


def posterior_mean(counts, support, alpha=ALPHA):
    tot = sum(counts[v] for v in support) + alpha * len(support)
    return {v: (counts[v] + alpha) / tot for v in support}


def subsample_counts(train_vecs, support, stream, sizes=N_GRID):
    """{N: {class: count among the first N entries of one seeded permutation of train_vecs}} for the support."""
    if max(sizes) > len(train_vecs):
        raise ValueError(f"subsample size {max(sizes)} exceeds the train pool ({len(train_vecs)})")
    order = list(range(len(train_vecs)))
    random.Random(stream).shuffle(order)
    out = {}
    for n in sizes:
        take = [train_vecs[j] for j in order[:n]]
        out[n] = {v: sum(1 for x in take if x == v) for v in support}
    return out


def tv(p, q):
    return sum(abs(F(p[v]) - F(q[v])) for v in p) / 2
