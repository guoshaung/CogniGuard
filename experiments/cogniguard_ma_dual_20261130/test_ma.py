"""Pre-freeze correctness checks for ma.py (see PREREG_MA.md §2)."""
import gzip
import json
import random
from pathlib import Path

import pytest

from experiments.cogniguard_ma_dual_20261130 import ma
from experiments.cogniguard_dual_followup_20261130 import md

FROZEN = Path(__file__).parents[1] / "cogniguard_dual_20261129" / "results" / "dual_raw.json.gz"
REG_SEEDS = [200000, 200002, 200003, 200004, 200005, 200006, 200007, 200008]


@pytest.fixture(scope="module")
def frozen():
    return {r["seed"]: r for r in json.load(gzip.open(FROZEN, "rt"))}


def test_C1_single_principal_reproduces_frozen(frozen):
    """N = 1, k = 1: realised per-episode utilities of all six arms equal the frozen dual experiment."""
    n = 0
    for seed in REG_SEEDS:
        out = ma.run(seed, N=1, k=1, arms=ma.ARMS)
        fr = frozen[seed]
        assert set(out["res"]) == set(fr["res"])
        for tau, r in out["res"].items():
            for arm in ma.ARMS:
                got = [p["u_sampled"] for p in r[arm]["per_episode"]]
                assert got == pytest.approx(fr["res"][tau]["arms"][arm]["per_episode"], abs=1e-12), (seed, tau, arm)
                n += 1
    assert n >= 40


DRY = [300000, 300003, 300005]


def _items_equal(a, b):
    return a[:4] == b[:4] and a[4] == b[4]


def test_C3_policy_does_not_depend_on_true_world():
    """The whole decision table (every information set, every step) is identical when the true world changes,
    including to a world in a different partner cell: decisions use only the requester's information."""
    for seed in DRY:
        inst = md.make(seed, 3, 2)
        tau = [t for t in ma.TAUS if not any(ma.AB.vmax(inst["T"], b) > t - 1e-9 for b in inst["beta0"].values())][0]
        T = inst["T"]
        Y = [y for y in range(len(T.prior)) if T.prior[y] > 0]
        others = [y for y in Y if y != inst["x"]][:3]
        srng = random.Random(f"dual/seq/{seed}/0")
        seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(ma.H)]
        for arm in ("IMMEDIATE", "OPD_UNI", "MINLEAK"):
            ref = None
            for xx in [inst["x"]] + others:
                ctx = ma.Ctx(inst, tau, seq)
                _, dec, _ = ma.build(ctx, arm, xx)
                if ref is None:
                    ref = dec
                else:
                    assert [sorted(d) for d in dec] == [sorted(d) for d in ref]
                    for d1, d0 in zip(dec, ref):
                        for kk in d1:
                            assert _items_equal(d1[kk], d0[kk]), (seed, arm, kk)


def test_C4_tree_posteriors_equal_sequential_bayes():
    """Along a sampled true trajectory, every view's belief obtained from the global tree equals the sequential
    Bayes update with the mechanisms actually used, restricted to the view's own initial cell and observations."""
    for seed in DRY:
        inst = md.make(seed, 3, 2)
        tau = [t for t in ma.TAUS if not any(ma.AB.vmax(inst["T"], b) > t - 1e-9 for b in inst["beta0"].values())][0]
        T, x = inst["T"], inst["x"]
        srng = random.Random(f"dual/seq/{seed}/1")
        seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(ma.H)]
        ctx = ma.Ctx(inst, tau, seq)
        trees, dec, _ = ma.build(ctx, "OPD_UNI", x)
        rng = random.Random(1)
        node = (x, ())
        seqb = {c: {y: float(T.prior[y]) for y in ctx.Y if ctx.cell[c][y] == ctx.cell[c][x]} for c in ctx.views}
        for t in range(ma.H):
            i = ctx.reqs[t]
            it = dec[t][ctx.key((i,), node)]
            M = it[4]
            outs = list(M[x])
            o = outs[rng.choices(range(len(outs)), weights=[M[x][k] for k in outs])[0]]
            # sequential update: views containing i multiply by the likelihood of o under the mechanism used at the
            # information set of i in world y (= the same info set for every y in a view containing i)
            for c in ctx.vin(i):
                seqb[c] = {y: p * M[y].get(o, 0.0) for y, p in seqb[c].items() if p * M[y].get(o, 0.0) > 1e-15}
            node = (x, node[1] + ((it[2], o),))
            for c in ctx.views:
                g = ctx.group(trees[t + 1], c)[ctx.key(c, node)]
                tb = ma.agg(g)
                assert set(tb) == set(seqb[c]), (seed, t, c)
                for y in tb:
                    assert tb[y] == pytest.approx(seqb[c][y], rel=1e-9, abs=1e-15)


def test_C5_every_menu_item_safe_for_all_hidden_states():
    """Each menu item at each information set satisfies the probabilistic constraint for every view containing the
    requester and every hidden state, for every output (checked directly, not through the LP)."""
    for seed in DRY:
        inst = md.make(seed, 3, 2)
        tau = [t for t in ma.TAUS if not any(ma.AB.vmax(inst["T"], b) > t - 1e-9 for b in inst["beta0"].values())][0]
        T = inst["T"]
        srng = random.Random(f"dual/seq/{seed}/2")
        seq = [srng.choices(range(len(inst["q"])), weights=inst["q"])[0] for _ in range(ma.H)]
        ctx = ma.Ctx(inst, tau, seq)
        trees, _, _ = ma.build(ctx, "IMMEDIATE", inst["x"])
        for t in range(ma.H):
            ti, i = seq[t], ctx.reqs[t]
            for G in ctx.group(trees[t], (i,)).values():
                cons = ctx.constraint_beliefs(G, i)
                for it in ma.menu(ctx, G, ti):
                    for c, b in cons:
                        thr = ctx.thr(b)
                        for o in {o for d in it[4].values() for o in d}:
                            g = {y: p * it[4][y].get(o, 0.0) for y, p in b.items() if p * it[4][y].get(o, 0.0) > 1e-15}
                            if g:
                                assert ma.AB.vmax(T, g) <= thr + 1e-7, (seed, t, it[0], c)
