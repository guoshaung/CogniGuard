"""ACTUAL_GATE arm (fifth-class scenario control) for the frozen ma_d1 model.  Frozen together with PREREG_D1_FIFTH.md.

Provenance: `build_act` below is copied VERBATIM (function body unchanged) from
    experiments/v20_feasibility_20261216/joint_seq/ma_d1_actual_gate_exact.py
    sha256 27aba9d878dd7817293ca46f3de5296b195f841ef1526a3d35875368add4355b
where it was written during the v20 feasibility review (exploration phase) and named ACT_COMB_IMM_D1.

Semantics: identical to ma_d1.build(arm="IMMEDIATE") except that every information set G of the requester i is split
by the TRUE holdings of each coalition containing i, and each sub-group S receives
    min(ma_d1.menu_cert(ctx, G, ti, ex, comb_nodes=S), key = IMMEDIATE order),
i.e. the probabilistic constraints and the exact certificate are built on G (the requester's information set, i.e. the
pre-gate channel), while the compositional check reads only the actual holdings (the gate of the host / ReleaseGate).

`build_act_traced` is the same computation (same calls, same order) that additionally records, for every pre-step
node, a canonical identifier of the mechanism applied to it; it is used only to classify violations against Lemma G.
`test_d1_fifth.py` checks that both functions produce identical trees and exact weights.
"""
from __future__ import annotations

from fractions import Fraction

from experiments.cogniguard_ma_dual_20261130 import ma, ma_d1  # noqa: F401  (frozen, imported unchanged)


# ---------------------------------------------------------------- verbatim copy (do not edit)
def build_act(ctx, x):
    T = ctx.T
    tree = [((y, ()), float(T.prior[y])) for y in ctx.Y]
    ex = {(y, ()): Fraction(float(T.prior[y])) for y in ctx.Y}
    trees, exs, varying = [tree], [ex], 0
    for t, ti in enumerate(ctx.seq):
        i = ctx.reqs[t]
        new, nex = [], {}
        for ki, G in ctx.group(tree, (i,)).items():
            sub = {}
            for nd, w in G:
                sub.setdefault(tuple(frozenset(ctx.holdings(nd, c)) for c in ctx.vin(i)), []).append((nd, w))
            names = set()
            for hk, S in sub.items():
                items = ma_d1.menu_cert(ctx, G, ti, ex, comb_nodes=S)
                it = min(items, key=lambda it: (-it[3], ma.order_key(it)))
                names.add((it[0], it[1]))
                ma_d1.apply(ctx, S, ex, it, new, nex)
            varying += len(names) > 1
        tree, ex = new, nex
        trees.append(tree)
        exs.append(ex)
    return trees, exs, varying
# ---------------------------------------------------------------- end of verbatim copy


def mech_id(ctx, it):
    """Canonical identifier of a menu item as a mechanism (name, unit, exact channel matrix)."""
    Mx = ma_d1.exact_of_item(ctx, it)
    return (it[0], it[1], tuple(sorted((y, tuple(sorted(((repr(o), p) for o, p in row.items()))))
                                       for y, row in Mx.items())))


def build_act_traced(ctx, x):
    """Same computation as build_act; additionally returns dec[t] = {pre-step node: mechanism id} and, per step,
    the number of information sets at which the gate selected more than one distinct mechanism."""
    T = ctx.T
    tree = [((y, ()), float(T.prior[y])) for y in ctx.Y]
    ex = {(y, ()): Fraction(float(T.prior[y])) for y in ctx.Y}
    trees, exs, varying = [tree], [ex], 0
    decs, n_infosets, n_varying_mech = [], 0, 0
    for t, ti in enumerate(ctx.seq):
        i = ctx.reqs[t]
        new, nex = [], {}
        dec = {}
        for ki, G in ctx.group(tree, (i,)).items():
            sub = {}
            for nd, w in G:
                sub.setdefault(tuple(frozenset(ctx.holdings(nd, c)) for c in ctx.vin(i)), []).append((nd, w))
            names, mids = set(), set()
            for hk, S in sub.items():
                items = ma_d1.menu_cert(ctx, G, ti, ex, comb_nodes=S)
                it = min(items, key=lambda it: (-it[3], ma.order_key(it)))
                names.add((it[0], it[1]))
                mid = mech_id(ctx, it)
                mids.add(mid)
                for nd, _ in S:
                    dec[nd] = mid
                ma_d1.apply(ctx, S, ex, it, new, nex)
            varying += len(names) > 1
            n_infosets += 1
            n_varying_mech += len(mids) > 1
        tree, ex = new, nex
        trees.append(tree)
        exs.append(ex)
        decs.append(dec)
    return trees, exs, varying, decs, {"infosets": n_infosets, "infosets_varying_mechanism": n_varying_mech}
