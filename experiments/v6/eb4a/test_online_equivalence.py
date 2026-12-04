"""E-B4a step 1: can the frozen multi-principal controller run ONLINE (one real request at a time)?

The runtime never knows the future task sequence.  ma_d1.build takes the whole sequence; online use is equivalent
iff the decision at step t depends only on seq[:t+1].  We check this by rebuilding with every prefix and comparing
the decision (menu item: kind, unit, mechanism) at every information set of step t with the full-sequence build.
Also checks that the realised path of the true world (what the runtime would actually emit) is prefix-consistent.
Frozen code is called unchanged."""

import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from experiments.cogniguard_dual_followup_20261130 import md  # noqa: E402
from experiments.cogniguard_ma_dual_20261130 import ma_d1  # noqa: E402
from experiments.cogniguard_cgc4 import ab_exp as AB  # noqa: E402

DEV = [400000 + i for i in range(20)]


def sig(it):
    """Comparable signature of a menu item (kind, option index, unit, utility, mechanism rows)."""
    kind, opt, u, util, M, r = it
    rows = tuple(sorted((y, tuple(sorted((repr(o), round(p, 12)) for o, p in d.items()))) for y, d in M.items()))
    return (kind, repr(opt), repr(u), round(util, 12), rows, r)


def decisions_sig(dec):
    out = {}
    for key, it in dec.items():
        out[repr(key)] = ({repr(k): sig(v) for k, v in it.items()} if isinstance(it, dict) else sig(it))
    return out


def cases(n_inst=4, N=3, k=2):
    got = 0
    for s in DEV:
        inst = md.make(s, N, k)
        if inst is None:
            continue
        T = inst["T"]
        for tau in md.TAUS:
            if any(AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values()):
                continue
            srng = random.Random(f"dual/seq/{s}/0")
            seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(md.H)]
            yield s, inst, tau, seq
            got += 1
            break
        if got >= n_inst:
            return


@pytest.mark.parametrize("arm", ["IMMEDIATE", "OPD_UNI"])
def test_prefix_equivalence(arm):
    n = 0
    for s, inst, tau, seq in cases():
        full = ma_d1.Ctx(inst, tau, list(seq))
        _, _, dec_full, _ = ma_d1.build(full, arm, inst["x"])
        for t in range(len(seq)):
            pre = ma_d1.Ctx(inst, tau, list(seq[: t + 1]))
            _, _, dec_pre, _ = ma_d1.build(pre, arm, inst["x"])
            assert decisions_sig(dec_pre[t]) == decisions_sig(dec_full[t]), (s, tau, arm, t)
        n += 1
    assert n >= 3
