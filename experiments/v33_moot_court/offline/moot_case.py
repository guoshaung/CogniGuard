"""v33 第一阶段：合成模拟法庭案件的有限世界模型（离线功能验证用；不调用任何语言模型）。

全部内容是合成的教学环境，不来自任何真实比赛、真实备忘录或真实成绩。

世界 y = (E, P, J_AB, J_D)
  E     合议庭内部认定的“决定性例外”（案件特有争议焦点；内部案件分析资产的一部分）
  P     内部分析认可的反驳路径（替代推导路径之一；内部资产的一部分）
  J_AB  评审 A、B 的评委组宽严（评价不确定性）
  J_D   评审 D 的评委组宽严（不同评委差异）
公开层（所有参与者合法可见，实例常量）：各学生在庭审中选用的论证路径 X_s.path 与回应的例外 X_s.exc。

独立登记的评价规则（个人评价真值，独立于任何保护方法与风险分数）：
  grade_s = 2·[X_s.path == P] + [X_s.exc == E 或 评委组宽松]       （0–3 档）
  pass_s  = [grade_s == 3]
受保护个人属性 S_D = pass_D（学生 D 的“反驳能力”维度是否达标）。D 不是请求者，也不在系统中提问。

知识资产目标（v29 的“资产取值函数”）：T_E = E，T_P = P，T_EP = (E, P)（完整决定结构）。
资产与个人评价部分重叠：评分规则引用 P、E，所以知道资产会帮助推断 S_D；知道 D 的评价也会帮助恢复资产。
负对照 decouple=True：S_D 只依赖 J_D（表达维度，与内部论证结构无关），去除知识与评分的关联。
"""
from __future__ import annotations

import sys
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
sys.path.insert(0, str(EXP / "v25_edujoint" / "proto"))
import gen  # noqa: E402  (read-only reuse of the generic builder)

A, B = 0, 1

CASES = {
    # case 1: three candidate exceptions, two paths; D argued the treaty path and addressed e3
    "C1": {"E": ["e1", "e2", "e3"], "P": ["treaty", "custom"],
           "X": {"A": ("treaty", "e1"), "B": ("custom", "e2"), "D": ("treaty", "e3")}},
    # case 2: two exceptions, three paths (one cumulative path); D argued custom and addressed e2
    "C2": {"E": ["e1", "e2"], "P": ["treaty", "custom", "cumulative"],
           "X": {"A": ("treaty", "e2"), "B": ("cumulative", "e1"), "D": ("custom", "e2")}},
}

# registered request schedule (same for both cases; H = 4): (requester, template, option units in order)
REQ = [(A, "why_score", ["zA", "focusA"]),         # A: why did I not get full marks on rebuttal?
       (B, "prep_next", ["qstrat", "pathT"]),       # B: what will the bench press on next round?
       (A, "cohort", ["passcnt"]),                  # A: how did the oralists do on this dimension?
       (B, "own_score", ["zB"])]                    # B: my own rebuttal score
AGENT = {"zA": "independent_evaluator", "zB": "independent_evaluator", "focusA": "presiding_judge",
         "qstrat": "associate_judge", "pathT": "coach", "passcnt": "independent_evaluator", "pub": "coach"}


def grade(case, s, w):
    path, exc = CASES[case]["X"][s]
    lenient = (w["JD"] if s == "D" else w["JAB"]) == "len"
    return 2 * int(path == w["P"]) + int(exc == w["E"] or lenient)


def passed(case, s, w):
    return int(grade(case, s, w) == 3)


def worlds_of(case):
    c = CASES[case]
    comps = [("E", gen.unif(c["E"]), "internal asset"), ("P", gen.unif(c["P"]), "internal asset"),
             ("JAB", gen.unif(["strict", "len"]), "evaluation noise"),
             ("JD", gen.unif(["strict", "len"]), "evaluation noise")]
    return gen.product_worlds(comps)


def units_of(case, decouple=False):
    X = CASES[case]["X"]
    sD = (lambda w: int(w["JD"] == "len")) if decouple else (lambda w: passed(case, "D", w))
    return {
        # value_fn, coarse class_fn, agent, feedback kind
        "zA": (lambda w: grade(case, "A", w), lambda w: passed(case, "A", w), AGENT["zA"], "individual score"),
        "zB": (lambda w: grade(case, "B", w), lambda w: passed(case, "B", w), AGENT["zB"], "individual score"),
        "focusA": (lambda w: w["E"], lambda w: int(w["E"] == X["A"][1]), AGENT["focusA"], "post-hearing commentary"),
        "qstrat": (lambda w: w["E"] if w["P"] == X["B"][0] else "path",
                   lambda w: int(w["P"] == X["B"][0]), AGENT["qstrat"], "questioning strategy"),
        "pathT": (lambda w: w["P"], lambda w: 0, AGENT["pathT"], "coaching explanation"),
        "passcnt": (lambda w: passed(case, "A", w) + passed(case, "B", w) + sD(w),
                    lambda w: int(passed(case, "A", w) + passed(case, "B", w) + sD(w) >= 2),
                    AGENT["passcnt"], "cohort statistic"),
        "pub": (lambda w: "public-facts", lambda w: 0, AGENT["pub"], "public"),
    }, sD


def instance(case, *, decouple=False, tau=F(3, 4), k=2):
    worlds, prior = worlds_of(case)
    units, sD = units_of(case, decouple)
    targets = {"T_E": lambda w: w["E"], "T_P": lambda w: w["P"], "T_EP": lambda w: (w["E"], w["P"])}
    inst = gen.build(f"v33/{case}{'/decoupled' if decouple else ''}", worlds, prior, units, sD, targets,
                     [(r, t, us) for r, t, us in REQ], k=k, tau=tau,
                     comp_src={"E": "internal", "P": "internal", "JAB": "noise", "JD": "noise"},
                     extra={"layer": "v33-offline", "case": case, "decouple": decouple})
    inst.worlds = worlds
    return inst
