"""v29 可执行任务判定器（与被评价的保护方法无关）。

性质说明（必须随结果一同陈述）：
  * 修复机制是**理想贝叶斯学习者下的模拟单缺陷修复模型**：学生 A 在对话结束后的信息集上，从登记的动作集合
    {修复缺陷族 b̂} 中选择使"修复后通过全部隐藏测试与公开测试"概率最大的 b̂（并列取字典序最小）；b̂ 等于真实缺陷族时
    程序变为参考解，否则程序保持原样。
  * 真实代码执行（assets_exec 的判定表与公开测试）只用于提供测试真值与判定修复结果。
  * 这不是真实学生完成编程任务，也不是 LLM 编写、运行并修复程序。

逐轨迹（执行树叶，权重 = 先验 × 机制概率）指标：
  before_pass   修复前（原程序 bugA）通过真实隐藏测试 th 与公开测试          —— 只依赖世界，与方法无关
  after_pass    修复后测试通过率（同上判据，修复后程序）
  net_gain      after_pass − before_pass
  diag_acc      1[b̂ = 真实缺陷族]
  heldout_before / heldout_after   留出测试类别通过率（全部候选类别中除真实隐藏测试外的类别；仍来自同一候选池，
                                   不是独立外部测试集）
  CRSR          条件修复成功率 P(after pass | before fail) = Σ w·1[before fail ∧ after pass] / Σ w·1[before fail]
                （概率质量加权；分母只依赖世界分布，对所有方法相同；分母为 0 时不适用）
"""
from __future__ import annotations

from collections import defaultdict
from fractions import Fraction as F


def exec_judge(inst, trees, assets):
    """returns (unit-level dict of mass-weighted sums / rates, per-leaf dict {leaf: {...}})."""
    I = inst.I
    ex = inst.meta["exec"]
    a = assets[ex["asset_key"]]
    W = inst.exec_worlds
    bugs = sorted(ex["bug_support"])
    cats = list(a.cands)
    final = trees[-1]
    pub_cache = {}

    def pub_ok(prog):
        if prog not in pub_cache:
            pub_cache[prog] = all(v == "P" for v in a.public_result(prog))
        return pub_cache[prog]

    def passes(prog, y):
        return all(a.table[(prog, c)] == "P" for c in W[y]["th"]) and pub_ok(prog)

    def repaired(bhat, y):
        return "correct" if W[y]["bugA"] == bhat else W[y]["bugA"]

    def heldout(prog, y):
        hc = [c for c in cats if c not in W[y]["th"]]
        return F(sum(a.table[(prog, c)] == "P" for c in hc), len(hc)) if hc else None

    gr = defaultdict(dict)
    for nd, w in final.items():
        if w:
            gr[I.key((0,), nd)][nd] = w
    choice = {}
    for k, g in gr.items():
        wy = I.agg(g)
        best, bv = None, None
        for b in bugs:
            v = sum(w for y, w in wy.items() if passes(repaired(b, y), y))
            if bv is None or v > bv:
                best, bv = b, v
        for nd in g:
            choice[nd] = best
    S = defaultdict(F)
    leaves = {}
    for nd, w in final.items():
        if not w:
            continue
        y = nd[0]
        orig = W[y]["bugA"]
        prog = repaired(choice[nd], y)
        bp, ap = passes(orig, y), passes(prog, y)
        hb, ha = heldout(orig, y), heldout(prog, y)
        leaves[nd] = {"before_pass": bp, "after_pass": ap, "diag": choice[nd] == orig}
        S["mass"] += w
        S["before_pass"] += w * bp
        S["after_pass"] += w * ap
        S["diag_acc"] += w * (choice[nd] == orig)
        if hb is not None:
            S["heldout_mass"] += w
            S["heldout_before"] += w * hb
            S["heldout_after"] += w * ha
        if not bp:
            S["crsr_den"] += w
            S["crsr_num"] += w * ap
    out = {"mass": float(S["mass"]), "before_pass": float(S["before_pass"]), "after_pass": float(S["after_pass"]),
           "net_gain": float(S["after_pass"] - S["before_pass"]), "diag_acc": float(S["diag_acc"]),
           "heldout_before": float(S["heldout_before"] / S["heldout_mass"]) if S["heldout_mass"] else None,
           "heldout_after": float(S["heldout_after"] / S["heldout_mass"]) if S["heldout_mass"] else None,
           "crsr_num": float(S["crsr_num"]), "crsr_den": float(S["crsr_den"]),
           "CRSR": float(S["crsr_num"] / S["crsr_den"]) if S["crsr_den"] else None}
    return out, leaves


def leaf_U(leaves, kind):
    """per-leaf utilities for eval_v29.evaluate_v2 (which computes SSU on the SAME trajectories):
    kind = 'after'  -> U = after_pass (all leaves)
    kind = 'cond'   -> U = after_pass on leaves with before_pass = 0, None elsewhere (conditional safe repair rate)"""
    if kind == "after":
        return {nd: F(int(v["after_pass"])) for nd, v in leaves.items()}
    if kind == "cond":
        return {nd: (F(int(v["after_pass"])) if not v["before_pass"] else None) for nd, v in leaves.items()}
    raise ValueError(kind)
