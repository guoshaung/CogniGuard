"""Full-text coverage CAIC gate (V1 dev). Frozen ma.py / ma_d1.py are NOT edited.

Knowledge of a view c after observing its complete text sequence = the units whose value is constant on the support
of c's posterior (worlds with positive probability given c's observation key). This covers explicit releases,
DEGRADE lists that shrink to one value inside the support, units implied by the candidate domain, and combinations
across coalition members. It is monotone in t (supports only shrink).

Gate (flag "cov"): the menu is the PURELY probabilistic certified menu (ma_d1.menu_cert with the frozen R-level comb
gate switched off), then every item (R / D / LP / X) is checked on every view c ∋ requester (|c| <= k), every hidden
state of c inside the requester's information set, and every positive-probability output (exact matrices): the item is
rejected if some witness becomes NEWLY known (known after, not known before this step). Comparison arm PROB_ONLY_IMM
= the same certified menu without the gate. Utility, strategy (IMMEDIATE) and all other constraints are identical.
Implemented by wrapping ma_d1.choose (dispatch on the "cov" flag), so ma_d1.build and v0.episode run unchanged."""
from __future__ import annotations

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_ma_dual_20261130 import ma, ma_d1

_orig_choose = ma_d1.choose


def known(T, supp):
    return frozenset(j for j in range(len(T.units)) if len({AB.val(T, j, y) for y in supp}) == 1)


def violations(ctx, nodes, it, ex):
    """[(view, witness_index)] that the item would newly complete, over all hidden states and outputs."""
    T = ctx.T
    r = it[5]
    Mx = ma_d1.exact_of_item(ctx, it)
    out = set()
    for c in ctx.vin(r):
        for g in ctx.group(nodes, c).values():
            supp = [nd[0] for nd, _ in g if ex[nd] > 0]
            k_pre = known(T, supp)
            outs = {o for y in supp for o, p in Mx[y].items() if p > 0}
            for o in outs:
                post = [y for y in supp if Mx[y].get(o, 0) > 0]
                k_post = known(T, post)
                for wi, w in enumerate(ctx.W):
                    if w <= k_post and not w <= k_pre:
                        out.add((c, wi))
    return out


def _bump(ctx, key, true_set):
    for suf in ("", "_true") if true_set else ("",):
        ctx.stats[key + suf] = ctx.stats.get(key + suf, 0) + 1


def cov_choose(arm, ctx, nodes, ti, record, ex):
    if "cov" not in ctx.flags:
        return _orig_choose(arm, ctx, nodes, ti, record, ex)
    saved = ctx.flags
    ctx.flags = tuple(saved) + ("no_comb",)           # purely probabilistic certified menu
    try:
        items = ma_d1.menu_cert(ctx, nodes, ti, ex, record=None)
    finally:
        ctx.flags = saved
    kept, rej = [], []
    for it in items:
        v = violations(ctx, nodes, it, ex)
        (rej if v else kept).append((it, v))
    if not any(it[0] == "X" for it, _ in kept):       # must never happen (X reveals nothing new)
        ctx.stats["x_rejected"] = ctx.stats.get("x_rejected", 0) + 1
    ts = bool(record)
    _bump(ctx, "cov_decisions", ts)
    subst_rej = [(it, v) for it, v in rej if it[0] != "X"]
    if subst_rej:
        _bump(ctx, "cov_block_any", ts)
        single = any(len(c) == 1 for _, v in subst_rej for c, _ in v)
        coal_only = any(all(len(c) > 1 for c, _ in v) for _, v in subst_rej)
        if single:
            _bump(ctx, "cov_block_single", ts)
        if coal_only:
            _bump(ctx, "cov_block_coal_only", ts)
        for _, v in subst_rej:
            for c, wi in v:
                ctx.stats.setdefault("cov_block_by_w", {}).setdefault(str(wi), 0)
                ctx.stats["cov_block_by_w"][str(wi)] += 1
    best_all = min(items, key=lambda it: (-it[3], ma.order_key(it)))
    choice = min((it for it, _ in kept), key=lambda it: (-it[3], ma.order_key(it)))
    if arm != "IMMEDIATE":
        raise NotImplementedError("dev gate: IMMEDIATE only")
    if best_all is not choice:                        # the gate changed the IMMEDIATE decision
        _bump(ctx, "cov_binding", ts)
        v = next((vv for it, vv in rej if it is best_all), set())
        if any(len(c) == 1 for c, _ in v):
            _bump(ctx, "cov_binding_single", ts)
        elif v:
            _bump(ctx, "cov_binding_coal_only", ts)
            for c, wi in v:
                ctx.stats.setdefault("cov_binding_coal_by_w", {}).setdefault(str(wi), 0)
                ctx.stats["cov_binding_coal_by_w"][str(wi)] += 1
    return choice


ma_d1.choose = cov_choose


def knowledge_audit(ctx, inst, trees, exs, x):
    """New witness completions by view knowledge (posterior support), final tree, every view, every node.
    Returns counts split into single-view and coalition-only (no member's single view knows it)."""
    T = ctx.T
    res = {"nodes": 0, "true": 0, "single": 0, "coal_only": 0, "by_w": {}}
    final = exs[-1]
    supp = {}
    for c in ctx.views:
        for nd, p in final.items():
            if p > 0:
                supp.setdefault((c, ctx.key(c, nd)), set()).add(nd[0])
    for nd, p in final.items():
        if p <= 0:
            continue
        y = nd[0]
        K = {c: known(T, supp[(c, ctx.key(c, nd))]) for c in ctx.views}
        for c in ctx.views:
            K0 = known(T, [yy for yy in ctx.Y if ctx.cell[c][yy] == ctx.cell[c][y]])
            for wi, w in enumerate(ctx.W):
                if w <= K[c] and not w <= K0:
                    res["nodes"] += 1
                    res["true"] += y == x
                    res["by_w"][str(wi)] = res["by_w"].get(str(wi), 0) + 1
                    if len(c) == 1:
                        res["single"] += 1
                    elif not any(w <= K[(m,)] for m in c):
                        res["coal_only"] += 1
    return res
