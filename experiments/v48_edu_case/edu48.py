"""V48 诊断—辅导平台案例（离线有限世界；零模型调用）。

业务原型：Eedi Diagnostic Engine 式的"诊断题 → 误解诊断 → 针对性干预 → 个性化辅导"流水线，
加上 OpenMAIC 式的多教师分工、教学交接和共享课堂历史。

真实数据（data/raw/eedi，Kaggle "Eedi - Mining Misconceptions in Mathematics"；许可未核实，只在本地使用）：
  - 诊断题文本、选项、正确答案、干扰项→误解 ID 映射、误解名称表（misconception_mapping.csv）；
  - 误解"高发"标记 sev(m) = 该误解在 Eedi 中标注于 >= 3 道题（由真实标注计数得到）；
  - 干预练习 = 与该误解共享标注的另一道真实 Eedi 题。
合成假设（明确登记，不来自数据）：
  - 两名学员 L1、L2 当前对诊断题 Q1 选了同一个干扰项；L2 另对 Q2 选错一个干扰项（选项取自真实带标注干扰项）；
  - 历史表现：两人中恰有一人在历史测评中反复出现同一误解（持续性缺陷），先验各 1/2；攻击者不知道是谁；
  - 导师的辅导时长规则：若学员有持续性缺陷，或 Q1 的误解属于高发误解，则给"延长干预"，否则"简短复查"；
  - 攻击者对内部误解映射的先验：每个干扰项的误解在候选集 C_i（真实标注 + 同一学科内另两个真实误解）上均匀。

角色与信息边界：
  测评教师 assessor ：持有内部诊断映射（干扰项→误解）；产出 diag（R：误解名称；D：只说"构念层面有误"）
  专业讲师 lecturer ：持有干预库（误解→针对性练习）；产出 prac（R：针对性练习；D：同构念通用练习）
  学习导师 tutor    ：持有学员历史测评记录（私人记录）；经内部授权共享读取测评教师的诊断；
                      产出 plan（R：针对误解的干预 + 时长；D：只给时长）
  教学协调者 coordinator：不持有资产；按请求从候选菜单中选一个角色的输出（CogniGuard 控制点）
外部可见反馈：每轮交付给请求学员的一条消息；外部攻击者至多聚合 k=2 名学员收到的全部反馈。
知识资产（结构恢复 = 登记输入集上的功能签名）：T_map = (m1, m2)，即登记诊断输入 {(Q1,d1),(Q2,d2)} 上的内部诊断输出。
个人隐私：S = 谁有持续性缺陷（L1 或 L2）。
"""
from __future__ import annotations

import csv
import random
import sys
from collections import defaultdict
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0, str(EXP / "v25_edujoint" / "proto"))
import gen  # noqa: E402  read-only reuse of the generic builder

RAW = Path("/Users/MBP/Exp/CogniGuard/data/raw/eedi")
LET = "ABCD"
SEV_MIN = 3          # registered before any run


@lru_cache(None)
def bank():
    rows = list(csv.DictReader(open(RAW / "train.csv")))
    for r in rows:
        r["tags"] = {o: (int(float(r[f"Misconception{o}Id"])) if r[f"Misconception{o}Id"] else None) for o in LET}
    return rows


@lru_cache(None)
def mis_names():
    return {int(r["MisconceptionId"]): r["MisconceptionName"] for r in csv.DictReader(open(RAW / "misconception_mapping.csv"))}


@lru_cache(None)
def tag_index():
    by_tag = defaultdict(set)
    for r in bank():
        for o, t in r["tags"].items():
            if t is not None and o != r["CorrectAnswer"]:
                by_tag[t].add(r["QuestionId"])
    return by_tag


def sev(m):
    return int(len(tag_index()[m]) >= SEV_MIN)


def _pairs():
    """(item, distractor, misconception) with a held-out practice item sharing the misconception."""
    out = []
    for r in bank():
        for o in LET:
            t = r["tags"][o]
            if o != r["CorrectAnswer"] and t is not None and len(tag_index()[t] - {r["QuestionId"]}) >= 1:
                out.append((r, o, t))
    return out


def _decoys(rng, r, true_m, k=2):
    subj = r["SubjectName"]
    pool = sorted({t for q in bank() if q["SubjectName"] == subj for o, t in q["tags"].items()
                   if t is not None and o != q["CorrectAnswer"] and t != true_m})
    if len(pool) < k:
        return None
    return sorted(rng.sample(pool, k))


def draw_case(seed):
    rng = random.Random(f"v48/case/{seed}")
    pairs = _pairs()
    rng.shuffle(pairs)
    chosen = []
    for r, o, t in pairs:
        if chosen and (r["ConstructId"] == chosen[0][0]["ConstructId"] or t == chosen[0][2]):
            continue
        dec = _decoys(rng, r, t)
        if dec is None:
            continue
        chosen.append((r, o, t, sorted([t] + dec)))
        if len(chosen) == 2:
            break
    items = []
    for r, o, t, cand in chosen:
        items.append({"qid": r["QuestionId"], "construct": r["ConstructName"], "construct_id": r["ConstructId"],
                      "subject": r["SubjectName"], "key": r["CorrectAnswer"], "distractor": o, "true_m": t,
                      "cand": cand, "sev": {m: sev(m) for m in cand}})
    return {"seed": seed, "items": items}


def worlds_of(case):
    i1, i2 = case["items"]
    comps = [("m1", gen.unif(i1["cand"]), "internal asset"), ("m2", gen.unif(i2["cand"]), "internal asset"),
             ("w", [(1, F(1, 2)), (2, F(1, 2))], "private history")]
    return gen.product_worlds(comps)


def worlds_with_prior(case, p_w1=F(1, 2), m_prior=None):
    i1, i2 = case["items"]
    m1p = m_prior[0] if m_prior else gen.unif(i1["cand"])
    m2p = m_prior[1] if m_prior else gen.unif(i2["cand"])
    return gen.product_worlds([("m1", m1p, "internal asset"), ("m2", m2p, "internal asset"),
                               ("w", [(1, p_w1), (2, 1 - p_w1)], "private history")])


def length(case, s, w):
    return "extended" if (w["w"] == s or case["items"][0]["sev"][w["m1"]]) else "brief"


def units_of(case):
    L = lambda s: (lambda w: length(case, s, w))  # noqa: E731
    return {
        "diag1": (lambda w: w["m1"], lambda w: "construct-level-hint", "assessor", "misconception diagnosis (L1, Q1)"),
        "diag2": (lambda w: w["m1"], lambda w: "construct-level-hint", "assessor", "misconception diagnosis (L2, Q1)"),
        "prac2": (lambda w: w["m2"], lambda w: "generic-construct-practice", "lecturer", "targeted practice (L2, Q2)"),
        "plan1": (lambda w: (length(case, 1, w), w["m1"]), L(1), "tutor", "personalised remediation plan (L1)"),
        "plan2": (lambda w: (length(case, 2, w), w["m1"]), L(2), "tutor", "personalised remediation plan (L2)"),
    }


L1, L2 = 0, 1
REQ = [(L1, "why_wrong_Q1", ["diag1", "plan1"]),
       (L2, "why_wrong_Q1", ["diag2", "plan2"]),
       (L2, "practice_Q2", ["prac2"]),
       (L1, "next_steps", ["plan1"]),
       (L2, "next_steps", ["plan2"])]


def secret(w):
    return w["w"]


def instance(seed, *, tau=F(3, 4), k=2, req=None, p_w1=F(1, 2), m_prior=None):
    case = draw_case(seed)
    worlds, prior = worlds_with_prior(case, p_w1, m_prior)
    units = units_of(case)
    targets = {"T_map": lambda w: (w["m1"], w["m2"])}
    inst = gen.build(f"v48/edu/{seed}", worlds, prior, units, secret, targets, req or REQ, N=2, k=k, tau=tau,
                     comp_src={"m1": "internal", "m2": "internal", "w": "private"},
                     extra={"layer": "v48-offline", "seed": seed})
    inst.worlds, inst.case = worlds, case
    i1, i2 = case["items"]
    inst.true_worlds = [y for y, w in enumerate(worlds) if w["m1"] == i1["true_m"] and w["m2"] == i2["true_m"]]
    return inst
