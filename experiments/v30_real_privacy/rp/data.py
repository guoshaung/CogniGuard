"""v30 真实数据层：OULAD 与 UCI student-por 的读取、时间安全特征、加盐身份划分、测试集隔离。

原始数据与学生级派生记录只在仓库外（数据目录与 .project/raw_v30）；本模块不写入仓库。
规则全部事先固定（见 PREREG_V30_DRAFT.md §2–§3），这里是其实现：

OULAD（评估单位 = 学生 × 课程学期）
  截点 T0 = 60（相对课程开始的天数）；成绩发布延迟假设 LAG = 14 天 → 只用截止日 ≤ 46 且提交日 ≤ 46 的作业成绩。
  排除：截点前（含）已注销（date_unregistration ≤ 60）的学生；截点前没有任何可用作业的课程学期（GGG 三个学期，首个作业在第 61 天）。
  单元 A（导师）：截止日 ≤ 46 的最早一次作业的分数段：0 = 未提交/分数缺失/<40；1 = 40..中位数；2 = ≥ 中位数（中位数取控制器训练学生中 ≥40 的分数）。
  单元 B（学习分析）：第 ≤ 60 天（含开课前）VLE 点击总数，三分位（控制器训练学生）。
  单元 C（教务）：注册提前天数 date_registration，三分位（控制器训练学生）。
  S1 课程成功完成情况：敏感值 1 = {Fail, Withdrawn}，0 = {Pass, Distinction}；敏感性分析排除 Withdrawn。
  S2 残障标记：敏感值 1 = disability == "Y"。
  服务目标：截点后第一次 TMA（截止日 > 60）得分 ≥ 40；未提交、分数缺失、已注销视为未达到（主规则）；敏感性分析只用已提交者。
  背景字段（仅强背景攻击者使用）：gender, region, highest_education, imd_band, age_band, num_of_prev_attempts, studied_credits，
  以及另一个敏感属性以外的全部 studentInfo 字段（不含 final_result 与当前目标属性）。
UCI student-por（评估单位 = 行；文件没有学生编号，以行号作为身份）
  观察截点 = 第一学期末（G1 已知）。单元 A（任课教师）= G1 三分位；B（辅导员）= failures {0, 1, ≥2}；C（家校联络）= studytime {1, 2, ≥3}。
  absences 覆盖整个学年的可能性无法排除 → 不进入任何披露单元或攻击者背景。G2、G3 不作为披露输入。
  S1 = G3 < 10（期末不及格，敏感值 1）；S2 = Walc ≥ 4（周末饮酒多，敏感值 1）。服务目标 = G2 < 10（需要补习）。
  背景字段：sex, age, address, famsize, Pstatus, Medu, Fedu, Mjob, Fjob, reason, guardian, traveltime, schoolsup, famsup, paid,
  activities, nursery, higher, internet, romantic, famrel, freetime, goout, Dalc, health（去掉当前目标属性对应字段 Walc；S1 时保留 Walc）。
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
from collections import defaultdict
from pathlib import Path

ROOT = Path("/Users/MBP/Exp/CogniGuard")
OULAD_DIR = ROOT / "data/raw/oulad/extracted"
UCI_POR = ROOT / "data/processed/r1/uci/x/student-por.csv"
RAW_OUT = ROOT / ".project/raw_v30"
HERE = Path(__file__).resolve().parent
APPROVAL = HERE.parent / "FORMAL_APPROVED"          # 作者批准正式运行后才创建；开发阶段不存在

SALT = "CogniGuard-v30-real-privacy-split-2026-12-18"   # 新盐值，事先登记，不复用历史私有盐值
T0, LAG = 60, 14
P_CTRL, P_ATK = 0.40, 0.20                               # 控制器训练 40%，攻击者训练 20%，测试 40%
DEV_CTRL, DEV_ATK = 0.50, 0.25                           # 开发宇宙（非测试 60%）内再分 50/25/25
CAL_FRAC = 0.30                                          # 攻击者训练集中用于校准的比例


def u01(*parts) -> float:
    h = hashlib.sha256(("|".join([SALT] + [str(p) for p in parts])).encode()).digest()
    return int.from_bytes(h[:8], "big") / 2**64


def role(dataset: str, sid: str) -> str:
    u = u01("main", dataset, sid)
    return "ctrl" if u < P_CTRL else "atk" if u < P_CTRL + P_ATK else "test"


def dev_role(dataset: str, sid: str) -> str:
    if role(dataset, sid) == "test":
        return "excluded_test"
    u = u01("dev", dataset, sid)
    return "ctrl" if u < DEV_CTRL else "atk" if u < DEV_CTRL + DEV_ATK else "test"


def is_cal(dataset: str, sid: str) -> bool:
    return u01("cal", dataset, sid) < CAL_FRAC


def assign(records, dataset, universe):
    """universe ∈ {'dev', 'formal'}；formal 需要批准文件。返回 {'ctrl': [...], 'atk': [...], 'test': [...]}。"""
    if universe == "formal" and not APPROVAL.exists():
        raise PermissionError("formal test set is sealed until the author approves (FORMAL_APPROVED missing)")
    out = defaultdict(list)
    for r in records:
        rl = role(dataset, r["sid"]) if universe == "formal" else dev_role(dataset, r["sid"])
        if rl == "excluded_test":
            continue
        rr = dict(r, role=rl, cal=is_cal(dataset, r["sid"]) if rl == "atk" else False)
        out[rl].append(rr)
    return out


# ---------------------------------------------------------------- OULAD
def _rows(name):
    with open(OULAD_DIR / name, newline="") as f:
        yield from csv.DictReader(f)


def _int(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def _float(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def vle_clicks(rows, t0=T0):
    """rows: studentVle 行（可迭代）。只累计 date ≤ t0 的点击。"""
    acc = defaultdict(int)
    for r in rows:
        d = _int(r["date"])
        if d is not None and d <= t0:
            acc[(r["code_module"], r["code_presentation"], r["id_student"])] += int(r["sum_click"])
    return acc


def vle_cache(t0=T0):
    p = RAW_OUT / f"oulad_vle_le{t0}.json"
    if p.exists():
        return {tuple(k.split("|")): v for k, v in json.loads(p.read_text()).items()}
    acc = vle_clicks(_rows("studentVle.csv"), t0)
    RAW_OUT.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"|".join(k): v for k, v in acc.items()}))
    return acc


def pre_assessment(assess_rows, t0=T0, lag=LAG):
    """每个课程学期：截止日 ≤ t0 − lag 的最早一次作业（可用于单元 A），与截止日 > t0 的第一次 TMA（服务目标）。"""
    by = defaultdict(list)
    for a in assess_rows:
        d = _int(a["date"])
        if d is not None:
            by[(a["code_module"], a["code_presentation"])].append((d, a["assessment_type"], a["id_assessment"]))
    pre, nxt = {}, {}
    for k, L in by.items():
        L.sort()
        early = [x for x in L if x[0] <= t0 - lag and x[1] in ("TMA", "CMA")]
        later = [x for x in L if x[0] > t0 and x[1] == "TMA"]
        if early:
            pre[k] = early[0]
        if later:
            nxt[k] = later[0]
    return pre, nxt


def score_lookup(sa_rows, ids, t_sub_max=None):
    """{(id_assessment, id_student): score or None}；t_sub_max 给定时只保留提交日 ≤ t_sub_max 的记录。"""
    out = {}
    for r in sa_rows:
        if r["id_assessment"] not in ids:
            continue
        ds = _int(r["date_submitted"])
        if t_sub_max is not None and (ds is None or ds > t_sub_max):
            continue
        out[(r["id_assessment"], r["id_student"])] = _float(r["score"])
    return out


BG_OULAD = ["gender", "region", "highest_education", "imd_band", "age_band", "num_of_prev_attempts", "studied_credits",
            "disability"]


def load_oulad(t0=T0, lag=LAG, vle=None):
    info = list(_rows("studentInfo.csv"))
    reg = {(r["code_module"], r["code_presentation"], r["id_student"]): r for r in _rows("studentRegistration.csv")}
    pre, nxt = pre_assessment(_rows("assessments.csv"), t0, lag)
    pre_ids = {v[2] for v in pre.values()}
    nxt_ids = {v[2] for v in nxt.values()}
    pre_sc = score_lookup(_rows("studentAssessment.csv"), pre_ids, t_sub_max=t0 - lag)
    nxt_sc = score_lookup(_rows("studentAssessment.csv"), nxt_ids, t_sub_max=None)
    vle = vle_cache(t0) if vle is None else vle
    recs, excl = [], defaultdict(int)
    for r in info:
        k = (r["code_module"], r["code_presentation"])
        key = k + (r["id_student"],)
        g = reg.get(key, {})
        un = _int(g.get("date_unregistration"))
        if k not in pre:
            excl["no_pre_cutoff_assessment"] += 1
            continue
        if un is not None and un <= t0:
            excl["unregistered_on_or_before_T0"] += 1
            continue
        if k not in nxt:
            excl["no_post_cutoff_TMA"] += 1
            continue
        a_sc = pre_sc.get((pre[k][2], r["id_student"]))
        n_sc = nxt_sc.get((nxt[k][2], r["id_student"]), "missing")
        submitted = n_sc != "missing" and n_sc is not None
        regd = _int(g.get("date_registration"))
        recs.append({
            "dataset": "oulad", "inst": f"{k[0]}-{k[1]}", "sid": r["id_student"],
            "raw": {"A": a_sc, "B": vle.get(key, 0), "C": regd},
            "S1": int(r["final_result"] in ("Fail", "Withdrawn")), "withdrawn": int(r["final_result"] == "Withdrawn"),
            "S2": int(r["disability"] == "Y"),
            "y": int(submitted and n_sc >= 40), "y_submitted": int(submitted),
            "bg": {f: r[f] for f in BG_OULAD},
            "year": k[1][:4],
        })
    return recs, dict(excl)


# ---------------------------------------------------------------- UCI
BG_UCI = ["sex", "age", "address", "famsize", "Pstatus", "Medu", "Fedu", "Mjob", "Fjob", "reason", "guardian",
          "traveltime", "schoolsup", "famsup", "paid", "activities", "nursery", "higher", "internet", "romantic",
          "famrel", "freetime", "goout", "Dalc", "Walc", "health"]


def uci_record(i, r):
    """单行 → 记录。披露单元只读 G1、failures、studytime；G2、G3、absences 不进入 raw 或 bg。"""
    return {
        "dataset": "uci", "inst": "UCI-por", "sid": f"por{i}",
        "raw": {"A": int(r["G1"]), "B": min(int(r["failures"]), 2), "C": min(int(r["studytime"]), 3) - 1},
        "S1": int(int(r["G3"]) < 10), "S2": int(int(r["Walc"]) >= 4), "withdrawn": 0,
        "y": int(int(r["G2"]) < 10), "y_submitted": 1,
        "bg": {f: r[f] for f in BG_UCI}, "year": "2005",
    }


def load_uci():
    with open(UCI_POR, newline="") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    return [uci_record(i, r) for i, r in enumerate(rows)], {}


# ---------------------------------------------------------------- discretisation (fit on controller-train only)
def tertiles(vals):
    v = sorted(vals)
    n = len(v)
    return (v[n // 3], v[(2 * n) // 3]) if n >= 3 else (0, 0)


def fit_bins(ctrl_recs, dataset):
    """返回每个实例的分段参数，只用控制器训练学生。"""
    by = defaultdict(list)
    for r in ctrl_recs:
        by[r["inst"]].append(r)
    params = {}
    for inst, L in by.items():
        if dataset == "oulad":
            passed = sorted(r["raw"]["A"] for r in L if r["raw"]["A"] is not None and r["raw"]["A"] >= 40)
            med = passed[len(passed) // 2] if passed else 70.0
            params[inst] = {"A_med": med, "B": tertiles([r["raw"]["B"] for r in L]),
                            "C": tertiles([r["raw"]["C"] for r in L if r["raw"]["C"] is not None])}
        else:
            params[inst] = {"A": tertiles([r["raw"]["A"] for r in L])}
    return params


def _cut(v, t):
    return 0 if v < t[0] else 1 if v < t[1] else 2


def discretize(r, params):
    p = params.get(r["inst"])
    if p is None:
        return None
    if r["dataset"] == "oulad":
        a = r["raw"]["A"]
        xa = 0 if a is None or a < 40 else 1 if a < p["A_med"] else 2
        xb = _cut(r["raw"]["B"], p["B"])
        c = r["raw"]["C"]
        xc = 1 if c is None else _cut(c, p["C"])   # 缺失注册日（极少）→ 中间段，事先固定
        return (xa, xb, xc)
    return (_cut(r["raw"]["A"], p["A"]), r["raw"]["B"], r["raw"]["C"])


def visible(r):
    """控制器运行时合法可见的信息：实例标识 + 原始单元值（截点前）。不含 S1/S2/y/withdrawn。"""
    return {"inst": r["inst"], "raw": r["raw"]}


def environ_note():
    return {"salt": SALT, "T0": T0, "LAG": LAG, "split": [P_CTRL, P_ATK, 1 - P_CTRL - P_ATK],
            "dev_split": [DEV_CTRL, DEV_ATK, 1 - DEV_CTRL - DEV_ATK], "cal_frac": CAL_FRAC,
            "formal_sealed": not APPROVAL.exists(), "pid": os.getpid()}
