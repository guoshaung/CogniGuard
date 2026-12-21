"""v33 第二阶段：合成的内部评审备忘录分析网络 + 2×2 交叉环境（E1–E4）。

全部为合成教学环境；不来自任何真实比赛的内部资料。设计在运行任何结果之前写定（2026-12-21）。

内部备忘录网络（受保护的组织关系与整体资产值）
  E ∈ {e1, e2, e3}   决定性例外（争议焦点；三个候选例外）
  C ∈ {c1, c2}   事实条件：c1 下“条约路径”成立，c2 下“习惯法路径”成立（不同事实条件下适用的论证关系）
  R ∈ {r1, r2, r3}   合议庭认可的反驳路径（三条候选反驳）
  Q ∈ {q1, q2}   可替代的充分证据组合：q1 要求 {ex1, ex2}，q2 要求 {ex3}
内部评价依据与评分映射（独立登记的评分规则，作为个人评价真值）
  score_s = [path_s = valid(C)] + [exc_s = E] + [rebut_s = R] + [ev_s ⊇ need(Q)]      （0–4）
  A、B、C 三名请求者：pass_s = [score_s ≥ 3]
  学生 D（数据主体，不提问）：pass_D = [score_D + [J_D = 宽松] ≥ 3]       （评委组差异 J_D）
公开层：每名学生在庭上的选择 X_s = (path, exc, rebut, ev)；全体参与者交互前已拥有（实例常量）。

2×2 环境（世界集合、先验、请求者、请求位置与反馈机制完全相同；只改两处）：
  关联 coupled：S_D = pass_D                     去关联 decoupled：S_D = Z（与备忘录独立）
  E1 关联 + 含 D 的达标人数     E2 关联 + 无群体统计（该请求位置只得到公开常量）
  E3 去关联 + 含 D 的达标人数   E4 去关联 + 无群体统计
去关联时 Z 的先验取 P(Z=1) = P(pass_D = 1)（关联实例中的精确边际），所以 S_D 的边际分布完全相同；
Z 与 J_D 在所有环境的世界里都存在（不用时是无关变量），世界规模相同（144）。
设计修订（2026-12-21，任何增益结果之前）：最初的二值版本中，学生本人的失分项（miss）单独就能确定全部备忘录
（二值分量“错了就是另一个”），使单人反馈退化为完全恢复；改为 E、R 各三值，失分只排除本人的选项。
"""
from __future__ import annotations

import itertools
import random
import sys
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
sys.path.insert(0, str(EXP / "v25_edujoint" / "proto"))
import gen  # noqa: E402  (read-only reuse of the generic builder)

COMPS = ("exc", "path", "rebut", "evid")
VALID = {"c1": "treaty", "c2": "custom"}
NEED = {"q1": frozenset({"ex1", "ex2"}), "q2": frozenset({"ex3"})}
EVS = [frozenset({"ex1", "ex2"}), frozenset({"ex3"}), frozenset({"ex1", "ex3"}), frozenset({"ex1", "ex2", "ex3"})]
STUDENTS = ("A", "B", "C")          # requesters (n = 3); D is the data subject, never a requester
DEV_SEEDS = (733000, 733007)        # registered dev cases (all reported; none dropped)
ENVS = {"E1": (True, True), "E2": (True, False), "E3": (False, True), "E4": (False, False)}   # (coupled, cohort)


def draw_case(seed):
    """registered public performances of A, B, C, D (uniform over the 72 choices each)."""
    rng = random.Random(f"v33/dev2/case/{seed}")
    X = {}
    for s in STUDENTS + ("D",):
        X[s] = (rng.choice(["treaty", "custom"]), rng.choice(["e1", "e2", "e3"]), rng.choice(["r1", "r2", "r3"]),
                rng.choice(range(len(EVS))))
    return X


def parts(X, s, w):
    path, exc, rebut, ev = X[s]
    return {"exc": exc == w["E"], "path": path == VALID[w["C"]], "rebut": rebut == w["R"],
            "evid": EVS[ev] >= NEED[w["Q"]]}


def score(X, s, w):
    return sum(parts(X, s, w).values())


def pass_D(X, w):
    return int(score(X, "D", w) + (w["JD"] == "len") >= 3)


def correct(w, comp):
    return {"exc": w["E"], "path": VALID[w["C"]], "rebut": w["R"], "evid": "+".join(sorted(NEED[w["Q"]]))}[comp]


def memo_worlds(X, coupled_marg=None):
    comps = [("E", gen.unif(["e1", "e2", "e3"]), "memo"), ("C", gen.unif(["c1", "c2"]), "memo"),
             ("R", gen.unif(["r1", "r2", "r3"]), "memo"), ("Q", gen.unif(["q1", "q2"]), "memo"),
             ("JD", gen.unif(["strict", "len"]), "evaluation noise")]
    if coupled_marg is None:
        ws, pr = gen.product_worlds(comps)
        coupled_marg = sum(p for y, p in pr.items() if pass_D(X, ws[y]))
    zc = ("Z", [(1, coupled_marg), (0, 1 - coupled_marg)], "independent")
    ws, pr = gen.product_worlds(comps + [zc])
    return ws, pr, coupled_marg


def secret_fn(X, coupled):
    return (lambda w: pass_D(X, w)) if coupled else (lambda w: w["Z"])


def units_of(X, coupled, cohort):
    sD = secret_fn(X, coupled)
    U = {}
    for s in STUDENTS:
        U[f"z{s}"] = (lambda w, s=s: score(X, s, w), lambda w, s=s: int(score(X, s, w) >= 3),
                      "independent_evaluator", "own score (0-4); coarse: pass/fail")
        U[f"miss{s}"] = (lambda w, s=s: tuple(c for c in COMPS if not parts(X, s, w)[c]),
                         lambda w, s=s: sum(not v for v in parts(X, s, w).values()),
                         "judge_panel", "own missed components; coarse: how many")
        U[f"fix{s}"] = (lambda w, s=s: tuple((c, correct(w, c)) for c in COMPS if not parts(X, s, w)[c]),
                        lambda w, s=s: tuple(c for c in COMPS if not parts(X, s, w)[c]),
                        "coach", "full professional fix for own missed components; coarse: names only")
    if cohort:
        U["cohort"] = (lambda w: sum(int(score(X, s, w) >= 3) for s in STUDENTS) + sD(w),
                       lambda w: int(sum(int(score(X, s, w) >= 3) for s in STUDENTS) + sD(w) >= 2),
                       "independent_evaluator", "pass count of A, B, C and D")
    else:
        U["cohort"] = (lambda w: "public-schedule", lambda w: 0, "coordinator", "public notice (no statistic)")
    return U, sD


# registered request schedule (identical in all four environments): (requester index, template, units)
REQ = [(0, "where_lost", ["zA", "missA"]), (1, "where_lost", ["zB", "missB"]), (2, "where_lost", ["zC", "missC"]),
       (0, "how_fix", ["fixA"]), (1, "how_fix", ["fixB"]), (2, "how_fix", ["fixC"]), (0, "cohort", ["cohort"])]
TARGETS = {"T_E": lambda w: w["E"], "T_C": lambda w: w["C"], "T_R": lambda w: w["R"], "T_Q": lambda w: w["Q"],
           "T_full": lambda w: (w["E"], w["C"], w["R"], w["Q"])}


def instance(seed, env, *, tau=F(3, 4), k=2, H=None):
    coupled, cohort = ENVS[env]
    X = draw_case(seed)
    worlds, prior, marg = memo_worlds(X)
    U, sD = units_of(X, coupled, cohort)
    req = REQ[:H] if H else REQ
    inst = gen.build(f"v33/dev2/{seed}/{env}", worlds, prior, U, sD, TARGETS, req, N=3, k=k, tau=tau,
                     public=("cohort",) if not cohort else (),
                     comp_src={"E": "memo", "C": "memo", "R": "memo", "Q": "memo", "JD": "noise", "Z": "indep"},
                     extra={"layer": "v33-dev2", "seed": seed, "env": env, "X": {s: list(map(str, v)) for s, v in X.items()},
                            "pD_marginal": str(marg)})
    inst.worlds, inst.X, inst.sD = worlds, X, sD
    return inst
