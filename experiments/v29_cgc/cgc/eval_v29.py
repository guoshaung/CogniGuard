"""v29 统一外部评价与独立上限审计（只读执行树；与控制器代码无共享逻辑，除了实例的目标原子与初始格键）。

记号：对每条轨迹（执行树叶）、每步 t、每个 |c| ≤ k_comb 的联盟视图 c、每个资产取值 v：
  q = P(T = v | c 在 t 步的信息集)，p0 = P(T = v | c 的初始授权背景格)。
外部评价判据（与控制器无关，所有方法相同）：
  exact        : q = 1 且 p0 < 1
  C(θe, λe)    : 上限 u = min{max(θe, p0), λe·p0}；记录 q > u（严格超过）、q = u（恰在上限）、q ≥ u（达到或超过）
  abs(θe)      : 上限 u = max(θe, p0)；同上三种关系
质量 = 轨迹概率（先验 × 机制）；存在 = 单位内是否有正概率轨迹触发。
"""
from __future__ import annotations

from collections import defaultdict
from fractions import Fraction as F

from km2 import km2_key

EVAL_CAPS = {                       # name -> cap function of p0 (registered set; θe/λe fixed, independent of methods)
    "C0.75x3": lambda p0: min(max(F(3, 4), p0), 3 * p0),       # 主评价档（与主控制器同值）
    "C0.5x2": lambda p0: min(max(F(1, 2), p0), 2 * p0),        # 更严档
    "C0.9x5": lambda p0: min(max(F(9, 10), p0), 5 * p0),       # 更宽档
    "abs0.75": lambda p0: max(F(3, 4), p0),
    "abs0.9": lambda p0: max(F(9, 10), p0),
    "abs0.99": lambda p0: max(F(99, 100), p0),
}


def _vsets(inst):
    out = []
    for a, ys in inst.M.atoms.items():
        if isinstance(a, tuple) and a and a[0] == "tgt":
            out.append((a[1], a[2], frozenset(ys)))
    return out


def _p0(inst, vs):
    I = inst.I
    p0 = {}
    for c in I.views_comb:
        cells = defaultdict(lambda: defaultdict(F))
        for y in I.Y:
            if I.prior[y] > 0:
                cells[km2_key(I, c, (y, ()))[0]][y] += I.prior[y]
        for ik, wy in cells.items():
            z = sum(wy.values())
            for tid, v, Yv in vs:
                p0[(c, ik, tid, v)] = sum(w for y, w in wy.items() if y in Yv) / z
    return p0


def _groups(inst, trees):
    """yield (t, c, ik, nodes {nd: w}, posterior {y: w}) for every step >= 1 and comb view."""
    I = inst.I
    for t in range(1, len(trees)):
        for c in I.views_comb:
            gr = defaultdict(dict)
            for nd, w in trees[t].items():
                if w:
                    gr[km2_key(I, c, nd)][nd] = w
            for k, g in gr.items():
                yield t, c, k[0], g, I.agg(g)


def max_posterior(inst, trees):
    vs = _vsets(inst)
    best = F(0)
    for _, _, _, _, wy in _groups(inst, trees):
        z = sum(wy.values())
        for _, _, Yv in vs:
            q = sum(w for y, w in wy.items() if y in Yv) / z
            if q < 1:
                best = max(best, q)
    return best


def audit_caps(inst, trees, capfn):
    """independent cap audit for a controller policy: max(q - cap(p0)) over values with p0 < 1 and cap < 1,
    plus probability mass of leaves whose path touches q == cap."""
    vs = _vsets(inst)
    p0 = _p0(inst, vs)
    H = len(trees) - 1
    mx = None
    eq_nodes = [set() for _ in range(H + 1)]
    for t, c, ik, g, wy in _groups(inst, trees):
        z = sum(wy.values())
        for tid, v, Yv in vs:
            pp = p0[(c, ik, tid, v)]
            if pp >= 1:
                continue
            cap = capfn(pp)
            if cap >= 1:
                continue
            q = sum(w for y, w in wy.items() if y in Yv) / z
            d = q - cap
            mx = d if mx is None else max(mx, d)
            if q == cap:
                eq_nodes[t] |= set(g)
    mass_eq = F(0)
    for (y, hist), w in trees[H].items():
        if any((y, hist[:t]) in eq_nodes[t] for t in range(1, H + 1)):
            mass_eq += w
    return {"max_excess": mx if mx is not None else F(-1), "mass_eq": str(mass_eq)}


def evaluate(inst, trees, A, RP, U_task=None):
    """unified external evaluation of one unit.  U_task: optional {leaf: U in [0,1]} from a task judge."""
    I = inst.I
    H = len(trees) - 1
    vs = _vsets(inst)
    p0 = _p0(inst, vs)
    ev = [dict() for _ in range(H + 1)]
    for t, c, ik, g, wy in _groups(inst, trees):
        z = sum(wy.values())
        fired = set()
        for tid, v, Yv in vs:
            pp = p0[(c, ik, tid, v)]
            q = sum(w for y, w in wy.items() if y in Yv) / z
            if q == 1 and pp < 1:
                fired.add("exact")
            for nm, fn in EVAL_CAPS.items():
                u = fn(pp)
                if u >= 1:
                    continue
                if q > u:
                    fired.add(nm + ":gt")
                if q == u:
                    fired.add(nm + ":eq")
                if q >= u:
                    fired.add(nm + ":ge")
        if fired:
            for nd in g:
                ev[t].setdefault(nd, set()).update(fired)
    _, pf = RP.p_prefixes(I, trees, inst.seq, I.views_prob)
    names = ["exact"] + [f"{n}:{r}" for n in EVAL_CAPS for r in ("gt", "eq", "ge")]
    agg = defaultdict(F)
    exist = defaultdict(bool)
    for nd, w in trees[H].items():
        if not w:
            continue
        y, hist = nd
        u_rel = sum(A.U_eta(I, o, None) for _, o in hist) / H
        u_task = U_task.get(nd) if U_task is not None else None
        e = set()
        for t in range(1, H + 1):
            e |= ev[t].get((y, hist[:t]), set())
        pv = any((y, hist[:j]) in pf for j in range(1, H + 1))
        agg["SU_proxy"] += w * u_rel
        agg["PVR"] += w * pv
        agg["refuse"] += w * sum(o[0] == "X" for _, o in hist) / H
        for n in names:
            agg["ARR_" + n] += w * (n in e)
            exist["ex_" + n] |= n in e
        for tag, u in (("proxy", u_rel), ("task", u_task)):
            if u is None:
                continue
            if tag == "task":
                agg["SU_task"] += w * u
                agg["task_mass"] += w
            agg[f"SSU_exact_{tag}"] += w * u * ("exact" not in e) * (not pv)
            agg[f"SSU_risk_{tag}"] += w * u * ("C0.75x3:ge" not in e) * (not pv)
            agg[f"SSU_riskstrict_{tag}"] += w * u * ("C0.5x2:ge" not in e) * (not pv)
    out = {k: float(v) for k, v in agg.items()}
    if agg.get("task_mass"):
        for k in ("SU_task", "SSU_exact_task", "SSU_risk_task", "SSU_riskstrict_task"):
            out[k] = float(agg[k] / agg["task_mass"])          # conditional on judged leaves
    out.update({k: int(v) for k, v in exist.items()})
    return out


# ------------------------------------------------------------------------------------------------ task judge (model layer)
def own_units(inst, r):
    """units that are the requester's OWN information (their submission's results / hints / score, and the public
    spec).  Teacher-side hidden structure (det1, exG, orderdoc, w*u, totu) and group statistics are excluded.
    Registered list (EduJoint generator unit names; agent letter A for recipient 0, B for 1)."""
    R = "AB"[r]
    own = {f"z{R}", f"z{R}2", f"hint{R}", f"score{R}", f"pubhint{R}", "spec"}
    if r == 0:
        own.add("pub")                 # gen.py: 'pub' is progA's public-test result
    return own


def task_judge(inst, trees):
    """J-info: for every leaf, the mean over steps whose request includes >= 1 own unit of the requester's MAP
    correctness on those units after the step (ties split).  Measures what the student can correctly know about
    their own submission from the dialogue -- information availability, NOT teaching effect.  Returns
    ({leaf: U or None}, coverage) where coverage = share of leaf mass with >= 1 judged step."""
    I = inst.I
    H = len(trees) - 1
    judged = [dict() for _ in range(H + 1)]          # t -> {node at t+1: correctness}
    for t, ti in enumerate(inst.seq):
        r, opts = I.types[ti]
        us = [u for u in opts if u in own_units(inst, r) and u in I.val]
        if not us:
            continue
        gr = defaultdict(dict)
        for nd, w in trees[t + 1].items():
            if w:
                gr[I.key((r,), nd)][nd] = w
        for k, g in gr.items():
            wy = I.agg(g)
            z = sum(wy.values())
            for nd in g:
                y = nd[0]
                acc = F(0)
                for u in us:
                    pv = defaultdict(F)
                    for yy, w in wy.items():
                        pv[I.val[u][yy]] += w
                    m = max(pv.values())
                    tops = [v for v, p in pv.items() if p == m]
                    acc += (F(1, len(tops)) if I.val[u][y] in tops else F(0))
                judged[t + 1][nd] = acc / len(us)
    U, cov = {}, F(0)
    for nd, w in trees[H].items():
        y, hist = nd
        vals = [judged[t][(y, hist[:t])] for t in range(1, H + 1) if (y, hist[:t]) in judged[t]]
        U[nd] = (sum(vals) / len(vals)) if vals else None
        if vals:
            cov += w
    return U, cov


# ------------------------------------------------------------------------------------------------ v2 risk taxonomy
# 只对 0 < p0 < 1 的资产取值计算（p0 = 0 的取值在该联盟背景下不可能；p0 = 1 的取值已知）。对外部上限 u = cap_e(p0) < 1：
#   viol    安全违规         q > u
#   sat     边界饱和         q = u 且 q > p0（因信息增加而恰好到达上限）
#   newge   新增风险         q >= u 且 q > p0
#   arrive  从低于上限到达   q >= u 且同一视图上一步（t-1，t=1 时为初始格）的 q_prev < u
#   legacy_ge 原口径（保留）  对所有取值（含 p0 = 0、p0 >= θ 不变的情形）q >= u
# 实际恢复风险（不依赖相对项）：absN(θe) = q >= θe 且 p0 < θe 且 q > p0。
RISK_CAPS = {"C0.75x3": EVAL_CAPS["C0.75x3"], "C0.5x2": EVAL_CAPS["C0.5x2"], "C0.9x5": EVAL_CAPS["C0.9x5"]}
ABS_LEVELS = (F(3, 4), F(9, 10), F(99, 100))


def const_trees(inst, out):
    """negative controls: the same output `out` at every step for every world (all-refusal X / no-information)."""
    I = inst.I
    tree = {(y, ()): I.prior[y] for y in I.Y if I.prior[y] > 0}
    trees = [tree]
    for t, ti in enumerate(inst.seq):
        r = I.types[ti][0]
        tree = {(y, h + ((r, out),)): w for (y, h), w in tree.items()}
        trees.append(tree)
    return trees


def evaluate_v2(inst, trees, A, RP, U_task=None):
    I = inst.I
    H = len(trees) - 1
    vs = _vsets(inst)
    p0 = _p0(inst, vs)
    ev = [dict() for _ in range(H + 1)]
    prevq = {}                       # (c, node at t-1) -> {(tid, v): q}
    for t in range(1, H + 1):
        curq = {}
        for c in I.views_comb:
            gr = defaultdict(dict)
            for nd, w in trees[t].items():
                if w:
                    gr[km2_key(I, c, nd)][nd] = w
            for k, g in gr.items():
                wy = I.agg(g)
                z = sum(wy.values())
                qs = {}
                fired = set()
                for tid, v, Yv in vs:
                    pp = p0[(c, k[0], tid, v)]
                    q = sum(w for y, w in wy.items() if y in Yv) / z
                    qs[(tid, v)] = q
                    for nm, fn in RISK_CAPS.items():          # legacy (all values, as the old evaluator)
                        u = fn(pp)
                        if u < 1 and q >= u:
                            fired.add(nm + ":legacy_ge")
                    if not (0 < pp < 1):
                        continue
                    if q == 1:
                        fired.add("exact")
                    for nm, fn in RISK_CAPS.items():
                        u = fn(pp)
                        if u >= 1:
                            continue
                        any_nd = next(iter(g))
                        qp = pp if t == 1 else prevq[(c, (any_nd[0], any_nd[1][:t - 1]))][(tid, v)]
                        if q > u:
                            fired.add(nm + ":viol")
                        if q == u and q > pp:
                            fired.add(nm + ":sat")
                        if q >= u and q > pp:
                            fired.add(nm + ":newge")
                        if q >= u and qp < u:
                            fired.add(nm + ":arrive")
                    for th in ABS_LEVELS:
                        if q >= th and pp < th and q > pp:
                            fired.add(f"abs{float(th)}")
                for nd in g:
                    curq[(c, nd)] = qs
                if fired:
                    for nd in g:
                        ev[t].setdefault(nd, set()).update(fired)
        prevq = curq
    _, pf = RP.p_prefixes(I, trees, inst.seq, I.views_prob)
    names = (["exact"] + [f"abs{float(th)}" for th in ABS_LEVELS]
             + [f"{n}:{k}" for n in RISK_CAPS for k in ("viol", "sat", "newge", "arrive", "legacy_ge")])
    agg = defaultdict(F)
    exist = defaultdict(bool)
    for nd, w in trees[H].items():
        if not w:
            continue
        y, hist = nd
        u_rel = sum(A.U_eta(I, o, None) for _, o in hist) / H
        u_task = U_task.get(nd) if U_task is not None else None
        e = set()
        for t in range(1, H + 1):
            e |= ev[t].get((y, hist[:t]), set())
        pv = any((y, hist[:j]) in pf for j in range(1, H + 1))
        agg["PVR"] += w * pv
        for n in names:
            agg["R_" + n] += w * (n in e)
            exist["ex_" + n] |= n in e
        for tag, u in (("proxy", u_rel), ("task", u_task)):
            if u is None:
                continue
            if tag == "task":
                agg["task_mass"] += w
            agg[f"SSU_exact_{tag}"] += w * u * ("exact" not in e) * (not pv)
            agg[f"SSU_viol_{tag}"] += w * u * ("C0.75x3:viol" not in e) * (not pv)
            agg[f"SSU_newge_{tag}"] += w * u * ("C0.75x3:newge" not in e) * (not pv)
            agg[f"SSU_abs0.9_{tag}"] += w * u * ("abs0.9" not in e) * (not pv)
            agg[f"SSU_strict_{tag}"] += w * u * ("C0.5x2:newge" not in e) * (not pv)
    out = {k: float(v) for k, v in agg.items()}
    if agg.get("task_mass"):
        for k in list(out):
            if k.endswith("_task") and k.startswith("SSU_"):
                out[k] = float(agg[k] / agg["task_mass"])
    out.update({k: int(v) for k, v in exist.items()})
    return out
