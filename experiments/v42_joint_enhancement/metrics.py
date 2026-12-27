"""Unified exact metrics for V42 methods (same tree/evaluation code for all methods)."""
from __future__ import annotations

from collections import defaultdict
from fractions import Fraction as F


def _U(o, beta):
    if o[0] == "R":
        return F(1)
    if o[0] == "D":
        return beta
    return F(0)


def _leaf_mass(trees, H, bad_by_t):
    get = (lambda t: bad_by_t.get(t, set())) if isinstance(bad_by_t, dict) else (lambda t: bad_by_t[t])
    m = F(0)
    for (y, hist), w in trees[H].items():
        if not w:
            continue
        if any((y, hist[:tt]) in get(tt) for tt in range(1, H + 1)):
            m += w
    return m


def _audit_assets_and_caps(inst, trees):
    H = len(trees) - 1
    vs = inst.vsets()
    capfn = lambda p0: min(max(F(3, 4), p0), 3 * p0)
    max_excess = None
    recovery_nodes = [set() for _ in range(H + 1)]
    bad_cap_nodes = [set() for _ in range(H + 1)]
    km2_nodes = [set() for _ in range(H + 1)]
    recovery_events = 0
    for t in range(1, H + 1):
        for c in inst.views_comb:
            gr = defaultdict(lambda: defaultdict(F))
            for nd, w in trees[t].items():
                if w:
                    y, hist = nd
                    gr[inst.km2_key(c, y, hist)][y] += w
            # map group key to nodes for marking
            nodes_by_k = defaultdict(set)
            for nd, w in trees[t].items():
                if w:
                    y, hist = nd
                    nodes_by_k[inst.km2_key(c, y, hist)].add(nd)
            for k in sorted(gr, key=repr):
                wy = gr[k]
                zg = sum(wy.values(), F(0))
                if zg == 0:
                    continue
                here = inst.rec(frozenset(wy))
                if here - inst.init_rec(c, k[0]):
                    km2_nodes[t].update(nodes_by_k[k])
                for tid, v, Yv in vs:
                    p0 = inst.p0_of(c, k[0], Yv)
                    if p0 >= 1:
                        continue
                    q = sum((w for y, w in wy.items() if y in Yv), F(0)) / zg
                    if p0 > 0 and q == 1:
                        recovery_nodes[t].update(nodes_by_k[k])
                        recovery_events += 1
                    cap = capfn(p0)
                    if cap < 1:
                        d = q - cap
                        max_excess = d if max_excess is None else max(max_excess, d)
                        if d > 0:
                            bad_cap_nodes[t].update(nodes_by_k[k])
    return {
        "asset_recovery_mass": _leaf_mass(trees, H, recovery_nodes),
        "asset_recovery_events": recovery_events,
        "cap_max_excess": max(F(0), max_excess) if max_excess is not None else F(0),
        "asset_cap_viol_mass": _leaf_mass(trees, H, bad_cap_nodes),
        "km2_viol_mass": _leaf_mass(trees, H, km2_nodes),
    }


def _audit_privacy(inst, trees):
    H = len(trees) - 1
    p_bad = [set() for _ in range(H + 1)]
    p_viol_events = 0
    attr_max_post = F(0)
    attr_bayes_max = F(0)
    attr_prior = max((sum((inst.prior[y] for y in range(inst.W) if inst.sec[y] == s), F(0))
                      for s in inst.S), default=F(0))
    for t in range(1, H + 1):
        total_t = sum(trees[t].values(), F(0))
        for c in inst.views_prob:
            if not c:
                continue
            # posterior guess for this view at time t
            gr_guess = defaultdict(lambda: defaultdict(F))
            for nd, w in trees[t].items():
                if w:
                    y, hist = nd
                    k = inst.view_key(c, y, hist)
                    gr_guess[k][inst.sec[y]] += w
            if total_t:
                bayes = sum(max(d.values(), default=F(0)) for d in gr_guess.values()) / total_t
                if bayes > attr_bayes_max:
                    attr_bayes_max = bayes
            for d in gr_guess.values():
                z = sum(d.values(), F(0))
                if z:
                    mp = max(d.values()) / z
                    if mp > attr_max_post:
                        attr_max_post = mp
    # privacy prefix violation audit (V41 semantics, views_prob containing each requester)
    for t, ti in enumerate(inst.types):
        r = ti[0]
        for c in inst.views_prob:
            if r not in c:
                continue
            pre = {}
            for k, g in inst.group_by_view(trees[t], c).items():
                pre[k] = inst.agg(g)
            for k, g in inst.group_by_view(trees[t + 1], c).items():
                cell, obs = k
                kpre = (cell, tuple(e for e in obs if e[0] < t))
                b = inst.agg(g)
                zb = sum(b.values(), F(0))
                if zb == 0:
                    continue
                v1 = max((sum((w for y, w in b.items() if inst.sec[y] == s), F(0)) for s in inst.S),
                         default=F(0)) / zb
                bp = pre.get(kpre, {})
                zp = sum(bp.values(), F(0))
                v1p = (max((sum((w for y, w in bp.items() if inst.sec[y] == s), F(0)) for s in inst.S),
                           default=F(0)) / zp) if zp else F(0)
                if v1 > max(inst.tau, v1p):
                    p_viol_events += 1
                    p_bad[t + 1].update(g)
    return {
        "attribute_prior_guess": attr_prior,
        "attribute_guess_max_post": attr_max_post,
        "attribute_guess_bayes_max": attr_bayes_max,
        "pvr": _leaf_mass(trees, H, p_bad),
        "privacy_viol_events": p_viol_events,
    }


def evaluate_result(inst, res):
    """Return exact (Fraction/str) metrics for one method result on inst."""
    trees = res["trees"]
    H = len(trees) - 1
    beta = inst.beta
    # utility and response-type rates per step
    U_total = F(0)
    kind_mass = defaultdict(F)
    for tr in trees[1:]:
        for (_, hist), w in tr.items():
            if not w:
                continue
            o = hist[-1][1]
            U_total += w * _U(o, beta)
            kind_mass[o[0]] += w
    U_mean = U_total / H if H else F(0)
    rates = {k: kind_mass.get(k, F(0)) / H for k in ("R", "D", "X")}
    # decision-level LP/tree metrics
    stats = res.get("stats", {})
    out = {
        "H": H,
        "U_mean_immediate": str(U_mean),
        "U_total_cumulative": str(U_total),
        "incremental_vs_all_refusal_total": str(U_total),
        "rate_full_R": str(rates["R"]),
        "rate_degrade_D": str(rates["D"]),
        "rate_refuse_X": str(rates["X"]),
        "nodes_final": len(trees[-1]) if trees else 0,
        "tree_size_sum": sum(len(t) for t in trees),
        "n_decisions": stats.get("n_decisions", len(res.get("decisions", []))),
        "n_lp": stats.get("n_lp", 0),
        "lp_max_cols": stats.get("lp_max_cols", 0),
        "lp_max_rows": stats.get("lp_max_rows", 0),
        "n_exact_fallback": stats.get("n_exact_fallback", 0),
        "levels": stats.get("levels", {}),
        "t_float_s": stats.get("t_float_s", 0.0),
        "t_recon_s": stats.get("t_recon_s", 0.0),
        "t_cert_s": stats.get("t_cert_s", 0.0),
        "t_exact_s": stats.get("t_exact_s", 0.0),
        "t_build_s": stats.get("t_build_s", 0.0),
        "look_candidates": stats.get("look_candidates", 0),
        "look_evals": stats.get("look_evals", 0),
        "look_cache_hits": stats.get("look_cache_hits", 0),
        "sol_gap_max": stats.get("sol_gap_max", 0.0),
        "safety_engine": {k: str(v) for k, v in res.get("safety", {}).items()},
    }
    out.update({k: str(v) if isinstance(v, F) else v
                for k, v in _audit_assets_and_caps(inst, trees).items()})
    out.update({k: str(v) if isinstance(v, F) else v
                for k, v in _audit_privacy(inst, trees).items()})
    return out


def serialize(obj):
    if isinstance(obj, F):
        return str(obj)
    if isinstance(obj, dict):
        return {str(k): serialize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [serialize(v) for v in obj]
    return obj
