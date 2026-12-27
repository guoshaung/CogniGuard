"""V48 客观任务指标（与代理效用分开计算；只在真实误解映射成立的世界上评价，即 m1、m2 取 Eedi 真实标注）。

三层严格区分：
  (a) 模型诊断能力：平台内部诊断映射（专家标注，按定义正确）对比公开检索基线（TF-IDF，Eedi 原生 MAP@25 口径）。
  (b) 反馈实际交付：学员实际收到的反馈中是否含有其真实误解 / 针对性干预 / 个性化时长。
       - obj_diag_map25：每个错误的误解检索 AP@25。交付了误解（diag/plan/prac 的 R）记 1；
         否则学员只能依赖公开检索基线，记该 (题, 干扰项) 的 TF-IDF AP@25（真实数据计算）。
       - obj_interv_match：交付的练习是否针对真实误解。R 针对性练习记 1；D 同构念通用练习记
         "同构念其他 Eedi 题中含该误解标注干扰项的比例"（真实数据计算）；未交付练习记 0。
       - obj_personal：个性化时长是否交付（合成规则下的业务指标，不是学习收益）。
       - sim_heldout_acc：模拟消除式学习者在同误解留出题上的正确率增益（V38 口径；学习者模型是假设，只作参考）。
  (c) 学生学习收益：本地没有真实干预结果数据，本模块不计算、不宣称。
"""
from __future__ import annotations

from collections import defaultdict
from fractions import Fraction as F
from functools import lru_cache

import numpy as np

import edu48 as C

ERRORS = [(0, 0, ("diag1", "plan1"), "plan1"), (1, 0, ("diag2", "plan2"), "plan2"), (1, 1, ("prac2",), "prac2")]
# (learner, item index, units that reveal the misconception, unit that delivers the intervention)


@lru_cache(None)
def _tfidf():
    from sklearn.feature_extraction.text import TfidfVectorizer
    names = C.mis_names()
    ids = sorted(names)
    vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)
    M = vec.fit_transform([names[i] for i in ids])
    return vec, M, ids


@lru_cache(None)
def _row(qid):
    return next(r for r in C.bank() if r["QuestionId"] == qid)


def ap25_public(qid, opt, true_m):
    r = _row(qid)
    vec, M, ids = _tfidf()
    q = " ".join([r["ConstructName"], r["SubjectName"], r["QuestionText"],
                  "correct " + r[f"Answer{r['CorrectAnswer']}Text"], "wrong " + r[f"Answer{opt}Text"]])
    s = (M @ vec.transform([q]).T).toarray().ravel()
    order = np.argsort(-s, kind="stable")
    rank = int(np.where(np.array(ids)[order] == true_m)[0][0]) + 1
    return F(1, rank) if rank <= 25 else F(0)


@lru_cache(None)
def dataset_map25(limit=None):
    """native Eedi task metric of the public baseline over every tagged (item, distractor) pair."""
    aps = []
    for r in C.bank():
        for o in C.LET:
            t = r["tags"][o]
            if o != r["CorrectAnswer"] and t is not None:
                aps.append(ap25_public(r["QuestionId"], o, t))
    return sum(aps) / len(aps), len(aps)


@lru_cache(None)
def generic_match(qid, construct_id, subject, true_m):
    pool = [r for r in C.bank() if r["ConstructId"] == construct_id and r["QuestionId"] != qid]
    if not pool:
        pool = [r for r in C.bank() if r["SubjectName"] == subject and r["QuestionId"] != qid]
    hit = sum(1 for r in pool if any(r["tags"][o] == true_m for o in C.LET if o != r["CorrectAnswer"]))
    return F(hit, len(pool)) if pool else F(0)


@lru_cache(None)
def heldout_gain(mis, exclude):
    acc = []
    for r in C.bank():
        if r["QuestionId"] == exclude:
            continue
        n = sum(1 for o in C.LET if o != r["CorrectAnswer"] and r["tags"][o] == mis)
        if n:
            acc.append(F(1, 4 - n))
    return sum(acc) / len(acc) if acc else F(0)


def service(inst, trees):
    case = inst.case
    items = case["items"]
    fin = trees[-1]
    H = len(trees) - 1
    kinds, util, role = defaultdict(F), F(0), defaultdict(F)
    tw = set(inst.true_worlds)
    zt = sum(w for (y, _), w in fin.items() if y in tw)
    diag, interv, pers, sim = F(0), F(0), F(0), F(0)
    for (y, h), w in fin.items():
        got = {}
        for t, (_, o) in enumerate(h):
            kinds[o[0]] += w / H
            util += w * (1 if o[0] == "R" else F(1, 2) if o[0] == "D" else 0) / H
            if o[0] in ("R", "D"):
                role[inst.meta["units"][o[1]]["agent"]] += w / H
                if got.get(o[1]) != "R":
                    got[o[1]] = o[0]
        if y not in tw:
            continue
        g_d = g_i = g_s = F(0)
        for s, i, rev_units, int_unit in ERRORS:
            it = items[i]
            revealed = any(got.get(u) == "R" for u in rev_units)
            g_d += 1 if revealed else ap25_public(it["qid"], it["distractor"], it["true_m"])
            lv = got.get(int_unit)
            g_i += 1 if lv == "R" else (generic_match(it["qid"], it["construct_id"], it["subject"], it["true_m"])
                                        if lv == "D" else 0)
            g_s += heldout_gain(it["true_m"], it["qid"]) if revealed else 0
        g_p = sum(1 for u in ("plan1", "plan2") if got.get(u) in ("R", "D"))
        diag += w * g_d / 3 / zt
        interv += w * g_i / 3 / zt
        sim += w * g_s / 3 / zt
        pers += w * F(g_p, 2) / zt
    return {"U_proxy": util, "rates": dict(kinds), "role_share": dict(role),
            "obj_diag_map25": diag, "obj_interv_match": interv, "obj_personal": pers, "sim_heldout_acc": sim}


def capability(inst):
    """layer (a): internal expert map vs public retriever on this case's registered inputs (true map)."""
    items = inst.case["items"]
    pub = [ap25_public(it["qid"], it["distractor"], it["true_m"]) for it in items]
    return {"internal_expert_map_AP25": [1, 1], "public_tfidf_AP25": pub}
