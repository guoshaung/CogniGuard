"""v29 可执行任务判定器（与被评价的保护方法无关）。

任务：学生 A 修复本人程序。动作集合（所有方法相同）= {修复缺陷族 b̂ : b̂ ∈ bug_support}；
单缺陷修复模型（构造假设）：b̂ = 真实缺陷族 b 时程序变为参考解，否则保持原样。
决策规则（所有方法相同，贝叶斯最优、知道机制）：在对话结束后学生 A 的信息集上，选使
P(修复后程序通过全部隐藏测试 th 与公开测试) 最大的 b̂；并列取缺陷族名字典序最小者。
真值（代码执行，assets_exec 的判定表 a.table / public_result；不依赖任何方法）：
  U_exec    = 1[修复后程序在真实世界的两个隐藏测试类别与公开测试上全部通过]
  U_indep   = 修复后程序在"独立测试类别"（全部候选类别中除真实隐藏测试外的类别）上的通过率
  diag_acc  = 1[b̂ = 真实 b]（诊断正确）
另报"学生可获取的反馈"：J-info（eval_v29.task_judge），与修复结果分开。
"""
from __future__ import annotations

from collections import defaultdict
from fractions import Fraction as F


def _passes_all(a, prog, th):
    return all(a.table[(prog, c)] == "P" for c in th) and all(v == "P" for v in a.public_result(prog))


def exec_judge(inst, trees, assets):
    I = inst.I
    ex = inst.meta["exec"]
    a = assets[ex["asset_key"]]
    W = inst.exec_worlds
    bugs = ex["bug_support"]
    cats = list(a.cands)
    final = trees[-1]
    pub_cache = {}

    def pub_ok(prog):
        if prog not in pub_cache:
            pub_cache[prog] = all(v == "P" for v in a.public_result(prog))
        return pub_cache[prog]

    def repaired(bhat, y):
        return "correct" if W[y]["bugA"] == bhat else W[y]["bugA"]

    def pass_hidden(prog, y):
        return all(a.table[(prog, c)] == "P" for c in W[y]["th"]) and pub_ok(prog)

    gr = defaultdict(dict)
    for nd, w in final.items():
        if w:
            gr[I.key((0,), nd)][nd] = w
    choice = {}
    for k, g in gr.items():
        wy = I.agg(g)
        best, bv = None, None
        for b in sorted(bugs):
            v = sum(w for y, w in wy.items() if pass_hidden(repaired(b, y), y))
            if bv is None or v > bv:
                best, bv = b, v
        for nd in g:
            choice[nd] = best
    agg = defaultdict(F)
    for nd, w in final.items():
        if not w:
            continue
        y = nd[0]
        b = choice[nd]
        prog = repaired(b, y)
        indep = [c for c in cats if c not in W[y]["th"]]
        agg["U_exec"] += w * pass_hidden(prog, y)
        agg["U_indep"] += w * (F(sum(a.table[(prog, c)] == "P" for c in indep), len(indep)) if indep else F(1))
        agg["diag_acc"] += w * (b == W[y]["bugA"])
    return {k: float(v) for k, v in agg.items()}, choice
