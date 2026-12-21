"""v32 round-2 development instances: registered strata (ROUND2_REGISTRATION.md), built only from the frozen v25
generator functions (no frozen file is modified; the generator seed window and, for stratum NU, the component weight
function are swapped temporarily inside this module and restored).

Stratum j, replicate i  ->  seed 832100 + 10*j + i   (i = 0, 1, 2).  Run order: all strata for i = 0, then i = 1, ...
The stratum list and the run order are fixed before any method is run; no instance is dropped for any outcome.
"""
from __future__ import annotations

import contextlib
from fractions import Fraction as F

from common import CG  # noqa: F401  (sets sys.path for gen)
import gen

SEEDS = (832100, 832399)

# name: (builder kind, kwargs, tau, mechanism the stratum is meant to cover)
# tau "mid" = (1 + V1_prior)/2: the privacy constraint has slack (gain allowed up to half the headroom); the generator
# priors put V1_prior at 1/2 .. 9/10, so a fixed tau = 3/4 would leave no privacy slack on most instances.
STRATA = [
    ("L1", "layer1", {}, "mid", "standard layer-1 mix (assets A1/A2/A3), privacy with slack"),
    ("L1s", "layer1", {}, "1/2", "standard mix, strict privacy (tau = prior: no privacy gain allowed)"),
    ("NU", "tests2", {"asset": "A1", "nonuniform": True}, "mid", "non-uniform prior (weights 1..n), abs cap on top values"),
    ("P3", "tests2", {"asset": "A3", "pool_size": 3}, "mid", "3 asset values, p0 = 1/3: absolute cap dominates"),
    ("P5", "tests2", {"asset": "A1", "pool_size": 5}, "mid", "5 asset values, relative cap dominates, 40 worlds"),
    ("P5L", "tests2", {"asset": "A1", "pool_size": 5, "late": True}, "mid", "large: 80 worlds"),
    ("W", "tests2", {"asset": "A1", "weights": True}, "mid", "weights asset TW, 48 worlds, 4 assets"),
    ("CTRL", "control", {}, "mid", "negative control: private attribute independent of the assets"),
    ("K1", "tests2", {"asset": "A1", "k_comb": 1, "k_prob": 1}, "mid", "coalition size 1 (single recipients)"),
    ("REV", "layer1", {"reverse": True}, "mid", "request order reversed (paired with stratum L1 seeds)"),
    ("O3", "order3", {}, "mid", "order asset (6 values), 12 worlds"),
    ("LATE", "tests2", {"asset": "A3", "late": True}, "mid", "48 worlds, late private unit"),
]


def seed_of(j, i):
    if STRATA[j][0] == "REV":
        return 832100 + 10 * 0 + i          # paired with L1 (same draw, reversed order)
    return 832100 + 10 * j + i


def run_order(n_rep=3):
    return [(j, i) for i in range(n_rep) for j in range(len(STRATA))]


def _nonuniform(vals):
    n = len(vals)
    z = n * (n + 1) // 2
    return [(v, F(k + 1, z)) for k, v in enumerate(vals)]


@contextlib.contextmanager
def _patched(nonuniform):
    olo, ohi, ou = gen.SEED_LO, gen.SEED_HI, gen.unif
    gen.SEED_LO, gen.SEED_HI = SEEDS
    if nonuniform:
        gen.unif = _nonuniform
    try:
        yield
    finally:
        gen.SEED_LO, gen.SEED_HI, gen.unif = olo, ohi, ou


def make(j, i):
    name, kind, kw, tau, _ = STRATA[j]
    seed = seed_of(j, i)
    kw = dict(kw)
    seqT2 = lambda r: gen.sample_seq(r, gen.L1_WEIGHTS_T2)                       # noqa: E731
    with _patched(kw.pop("nonuniform", False)):
        if kind == "layer1":
            rev = kw.pop("reverse", False)
            inst = gen.layer1(seed)
            if rev:
                inst.seq = list(reversed(inst.seq))
        elif kind == "tests2":
            a = kw.pop("asset")
            inst = gen.tests2_instance(a, name, seed, layer="V32R2", seqspec=seqT2, **kw)
        elif kind == "control":
            inst = gen.control(seed)
        elif kind == "order3":
            inst = gen.order3_instance(name, seed, layer="V32R2",
                                       seqspec=lambda r: gen.sample_seq(r, gen.L1_WEIGHTS_O3))
        else:
            raise ValueError(kind)
    if tau == "mid":                     # registered rule: halfway between the private attribute's prior V1 and 1
        tau = (1 + F(inst.meta["V1_prior"])) / 2
    inst.I.tau = F(tau)
    inst.meta.update({"tau": str(F(tau)), "v32_stratum": name, "v32_rep": i, "v32_seed": seed})
    return inst
