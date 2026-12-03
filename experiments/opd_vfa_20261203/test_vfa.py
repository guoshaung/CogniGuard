"""Numerical checks of THEORY.md Lemma 1-3 / Prop 2 on dev instances (seeds outside the test range)."""

from __future__ import annotations

import random

import numpy as np

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_20261129 import dual as D
from experiments.opd_vfa_20261203 import vfa as V


def _safe_beliefs(T, worlds, tau, rng, n):
    out = []
    while len(out) < n:
        g = {y: rng.random() for y in worlds if rng.random() < 0.8}
        if g and AB.vmax(T, g) <= tau:
            out.append(g)
    return out


def _instance():
    for seed in range(300000, 300020):
        got = D.make(seed)
        if got and AB.vmax(got[0], got[2]) < 0.5 - 1e-9 and len(got[2]) >= 4:
            return got
    raise AssertionError


def test_cuts_valid_across_beliefs_and_holdings_and_value_concave() -> None:
    T, x, pi, types, q, W, held0 = _instance()
    worlds, tau, rng = sorted(pi), 0.5, random.Random(0)
    u = types[0][0]
    lp1, lp0 = V.OptionLP(T, worlds, u, 1, tau), V.OptionLP(T, worlds, u, 0, tau)
    gs = _safe_beliefs(T, worlds, tau, rng, 12)
    sol1 = [lp1.solve(lp1.vec(g)) for g in gs]
    sol0 = [lp0.solve(lp0.vec(g)) for g in gs]
    for i, g in enumerate(gs):
        for j, _ in enumerate(gs):
            assert sol1[j][1] @ lp1.vec(g) >= sol1[i][0] - 1e-7      # Lemma 3, across beliefs
            assert sol1[j][1] @ lp0.vec(g) >= sol0[i][0] - 1e-7      # Lemma 3, b = 1 cut valid for b = 0
            gg = {y: g.get(y, 0) + gs[j].get(y, 0) for y in worlds}
            assert lp1.solve(lp1.vec(gg))[0] >= sol1[i][0] + sol1[j][0] - 1e-7   # Prop 2: superadditive
        assert sol1[i][0] >= sol0[i][0] - 1e-9                       # deleting R columns cannot help
        assert abs(lp1.solve(3 * lp1.vec(g))[0] - 3 * sol1[i][0]) < 1e-6        # homogeneous


def test_sandwich_eps0_reproduces_exact_decisions() -> None:
    r = V.run(300001, arms=("VF_EXACT", "VF_SW0"), n_ep=4)
    for d in r["res"].values():
        assert d["arms"]["VF_SW0"]["trace"] == d["arms"]["VF_EXACT"]["trace"]
        assert d["arms"]["VF_SW0"]["vf_lp"] <= d["arms"]["VF_EXACT"]["vf_lp"]
