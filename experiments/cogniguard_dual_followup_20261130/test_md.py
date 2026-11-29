import itertools

import pytest

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_20261129 import dual as D
from experiments.cogniguard_dual_followup_20261130 import md


def test_single_principal_reduces_to_frozen_experiment():
    """N = 1, k = 1 must reproduce the frozen dual-semantics episodes exactly, for every arm."""
    checked = 0
    for seed in range(300000, 300012):
        a, b = md.run(seed, N=1, k=1), D.run(seed)
        assert (a is None) == (b is None)
        if a is None:
            continue
        for tau in b["res"]:
            for arm in D.ARMS:
                assert a["res"][tau]["arms"][arm]["per_episode"] == b["res"][tau]["arms"][arm]["per_episode"], (seed, tau, arm)
                checked += 1
    assert checked > 20


def instances(n=8):
    out = []
    for s in range(300100, 300200):
        inst = md.make(s, 3, 2)
        if inst:
            out.append(inst)
        if len(out) == n:
            break
    return out


@pytest.mark.xfail(strict=True, reason="P1 obstacle (DIAG_P1.md): planning branches are enumerated under the requester's "
                   "view; a coalition view with a narrower cell gets an empty posterior on branches that are impossible for it, "
                   "i.e. the per-view model is not closed under the requester's own planning. Kept as evidence.")
def test_views_are_nested_and_menu_safe_for_every_coalition_view():
    for inst in instances():
        T = inst["T"]
        for c in inst["views"]:
            for i in c:
                assert set(inst["beta0"][c]) <= set(inst["beta0"][(i,)])
        for tau in md.TAUS:
            if any(AB.vmax(T, b) > tau - 1e-9 for b in inst["beta0"].values()):
                continue
            ctx = md.Ctx(inst, tau)
            beta, held = inst["beta0"], inst["held0"]
            for ti in range(len(inst["types"])):
                i = inst["req"][ti]
                for it in md.menu(ctx, beta, held, ti):
                    br = md.branches(ctx, beta, held, it)
                    assert abs(sum(p for p, _, _ in br) - 1) < 1e-6
                    for p, nb, nh in br:
                        for c in inst["views"]:
                            if i in c:
                                assert AB.vmax(T, nb[c]) <= ctx.thr(beta[c]) + 1e-7
                            else:
                                assert nb[c] == beta[c]                   # views without the requester do not move
                        for c in inst["views"]:
                            pool = frozenset().union(*(nh[j] for j in c))
                            assert not any(w <= pool for w in inst["W"])  # every coalition of size <= k stays clean
