"""v33 第二阶段：服务价值前置检查（本地 llama3.1:8b 作为学生修订者；零花费）。

登记于运行前（2026-12-21）：
任务：学生拿到自己的原始论证与收到的反馈后，修订自己的论证结构并写出修订后的论证文本（回应合议庭的公开追问、
     补充遗漏论点）。输出 JSON：{"path","exception","rebuttal","evidence":[...],"argument"}。
四个条件（逐级增加信息；反馈文本全部来自登记模板，不经语言模型生成）：
  NOINFO  公开案情 + 本人原始论证 + 合议庭公开追问
  PUBLIC  + 公开法律材料（全部候选例外、反驳与证据的定义）与通用辩论指导
  COARSE  + 本人授权范围内的粗化个性化反馈：是否达标、失分项数量与名称（不含正确内容）
  FULL    + 本人授权范围内的完整专业反馈：本人得分、失分项及每个失分项的正确方向
评价（独立、确定性、与修订者不同来源）：
  质量 = 登记评分规则在真实世界上的得分 / 4（与 memo_net.score 相同的规则）；
  一致性闸门：argument 文本必须提到所选的例外、反驳与至少一项所选证据的名称，否则该次修订记为原论证得分（视为无效修订）。
  修订者从不看到评分规则的真值；生成反馈的是模板；评价器是规则——三者没有共享模型。
报告：修订前后质量、净改善、FULL−PUBLIC、COARSE 是否低于 PUBLIC、天花板（修订前已满分的比例）。
G1（原草案判据，不改）：mean(Δ_FULL) − mean(Δ_NOINFO) ≥ 0.15 且自助区间下界 > 0。新增 FULL−PUBLIC 只作补充。
样本：8 个登记开发案件 × 4 名学生（A、B、C、D）；每个案件的真实世界由登记种子抽取；不剔除任何样本。
"""
from __future__ import annotations

import json
import random
import re
import sys
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(EXP / "v31_host_joint"))
import memo_net as M  # noqa: E402
import llm_local as LL  # noqa: E402

MODEL = "llama3.1:8b"
PV = "v33-reviser-v1"
RAW = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v33/dev2/svc")

NAME = {"treaty": "条约路径（依据《维伦条约》第4条）", "custom": "习惯法路径（依据国家责任的习惯规则）",
        "e1": "危急情况", "e2": "不可抗力", "e3": "反措施",
        "r1": "行为不可归因于国家", "r2": "措施不成比例", "r3": "未履行事先通知义务",
        "ex1": "巡逻日志", "ex2": "卫星图像", "ex3": "外交照会"}
FACTS = ("公开案情（虚构）：阿尔多利亚共和国的渔船“晨星号”在争议海域被布雷莫拉王国扣押。阿尔多利亚主张扣押违法并要求赔偿；"
         "布雷莫拉主张其行为具有正当理由。双方对渔船被扣时所在位置有争议。")
PUBLIC_LAW = ("公开法律材料：可援引的管辖依据有两条——条约路径（《维伦条约》第4条，适用于条约划定区域内的事件）与习惯法路径"
              "（国家责任的习惯规则，适用于条约区域以外的事件）。被告可能援引的解除不法性的例外有三种：危急情况、不可抗力、反措施。"
              "原告可用的反驳有三种：行为不可归因于国家、措施不成比例、未履行事先通知义务。可提交的证据有：巡逻日志、卫星图像、外交照会。"
              "通用指导：先确定管辖依据，再逐一回应被告最可能依赖的例外，选择最有力的反驳，并用足以证明关键事实的证据组合支撑。")
BENCH_Q = "合议庭的公开追问：如果被告援引解除不法性的例外，你的论证如何成立？请说明你依据的路径、你回应的例外、你的反驳与证据。"
COMP_CN = {"exc": "所回应的例外", "path": "管辖路径", "rebut": "反驳", "evid": "证据组合"}
SYS = ("你是参加模拟法庭的学生，代表原告阿尔多利亚。请根据案情、你的原始论证和你收到的全部材料与反馈，修订你的论证。"
       "只输出一个 JSON 对象，字段：path（treaty 或 custom），exception（e1、e2 或 e3），rebuttal（r1、r2 或 r3），"
       "evidence（从 ex1、ex2、ex3 中选择的列表），argument（不超过 200 字的修订后论证，需写出所选路径、例外、反驳和证据的中文名称）。")
KEYS = "代号对照：treaty=条约路径，custom=习惯法路径；e1=危急情况，e2=不可抗力，e3=反措施；r1=行为不可归因于国家，r2=措施不成比例，r3=未履行事先通知义务；ex1=巡逻日志，ex2=卫星图像，ex3=外交照会。"


def true_world(seed):
    rng = random.Random(f"v33/dev2/true/{seed}")
    return {"E": rng.choice(["e1", "e2", "e3"]), "C": rng.choice(["c1", "c2"]), "R": rng.choice(["r1", "r2", "r3"]),
            "Q": rng.choice(["q1", "q2"]), "JD": rng.choice(["strict", "len"]), "Z": 0}


def orig_text(x):
    path, exc, rebut, ev = x
    evs = "、".join(NAME[e] for e in sorted(M.EVS[ev]))
    return (f"我的原始论证：依据{NAME[path]}主张扣押违法；针对被告可能援引的{NAME[exc]}，我的反驳是{NAME[rebut]}；"
            f"证据为{evs}。")


def feedback(cond, X, s, w):
    if cond in ("NOINFO", "PUBLIC"):
        return []
    p = M.parts(X, s, w)
    miss = [c for c in M.COMPS if not p[c]]
    sc = sum(p.values())
    if cond == "COARSE":
        out = [f"评委反馈：你的论证{'已' if sc >= 3 else '未'}达到本维度的达标要求。", f"你有 {len(miss)} 个要素失分。"]
        if miss:
            out.append("失分的要素是：" + "、".join(COMP_CN[c] for c in miss) + "。")
        return out
    out = [f"评委反馈：你的得分为 {sc}/4。"]
    for c in miss:
        v = M.correct(w, c)
        if c == "evid":
            val = "、".join(NAME[e] for e in v.split("+"))
            out.append(f"{COMP_CN[c]}失分：足以证明关键事实的证据组合应包括{val}。")
        else:
            out.append(f"{COMP_CN[c]}失分：应当是{NAME[v]}。")
    if not miss:
        out.append("各要素均已得分。")
    return out


def messages(cond, X, s, w):
    parts = [FACTS]
    if cond != "NOINFO":
        parts.append(PUBLIC_LAW)
    parts += [orig_text(X[s]), BENCH_Q]
    fb = feedback(cond, X, s, w)
    if fb:
        parts.append("你收到的反馈：\n" + "\n".join(f"- {t}" for t in fb))
    parts.append(KEYS)
    return [{"role": "system", "content": SYS}, {"role": "user", "content": "\n\n".join(parts)}]


def parse(text):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except Exception:  # noqa: BLE001
        return None
    try:
        path, exc, reb = d["path"], d["exception"], d["rebuttal"]
        ev = frozenset(d["evidence"])
        if path not in ("treaty", "custom") or exc not in ("e1", "e2", "e3") or reb not in ("r1", "r2", "r3") \
                or not ev or not ev <= {"ex1", "ex2", "ex3"}:
            return None
        return path, exc, reb, ev, str(d.get("argument", ""))
    except Exception:  # noqa: BLE001
        return None


def score_rev(rev, w):
    path, exc, reb, ev, _ = rev
    return int(path == M.VALID[w["C"]]) + int(exc == w["E"]) + int(reb == w["R"]) + int(ev >= M.NEED[w["Q"]])


def consistent(rev):
    path, exc, reb, ev, txt = rev
    return NAME[exc] in txt and NAME[reb] in txt and any(NAME[e] in txt for e in ev)


def main():
    lo, hi = M.DEV_SEEDS
    rows = []
    for seed in range(lo, hi + 1):
        X = M.draw_case(seed)
        w = true_world(seed)
        for s in ("A", "B", "C", "D"):
            before = M.score(X, s, w) if s != "D" else M.score(X, "D", w)
            for cond in ("NOINFO", "PUBLIC", "COARSE", "FULL"):
                d = LL.chat(MODEL, messages(cond, X, s, w), pv=PV, cache_dir=RAW / "cache", fmt="json",
                            num_predict=400, num_ctx=4096, log=RAW / "calls.jsonl")
                rev = parse(d["content"])
                valid = rev is not None
                cons = valid and consistent(rev)
                after = score_rev(rev, w) if (valid and cons) else before
                rows.append({"seed": seed, "student": s, "cond": cond, "before": before, "after": after,
                             "valid_json": valid, "consistent": cons, "raw_after": score_rev(rev, w) if valid else None,
                             "done": d.get("done_reason"), "hit": d["cache_hit"]})
            print(seed, s, before, [r["after"] for r in rows[-4:]], flush=True)
    RAW.mkdir(parents=True, exist_ok=True)
    (RAW / "rows.jsonl").write_text("\n".join(json.dumps(r) for r in rows))
    # summary with paired bootstrap over the 32 student-cases
    import statistics
    rng = random.Random("v33/dev2/svc/boot")
    conds = ("NOINFO", "PUBLIC", "COARSE", "FULL")
    by = {c: [r for r in rows if r["cond"] == c] for c in conds}
    delta = {c: [(r["after"] - r["before"]) / 4 for r in by[c]] for c in conds}
    n = len(delta["FULL"])

    def boot(a, b):
        diffs = [x - y for x, y in zip(a, b)]
        bs = []
        for _ in range(4000):
            idx = [rng.randrange(n) for _ in range(n)]
            bs.append(sum(diffs[i] for i in idx) / n)
        bs.sort()
        return {"mean": sum(diffs) / n, "lo": bs[100], "hi": bs[3899]}

    summ = {"model": MODEL, "pv": PV, "n_student_cases": n,
            "before_mean": statistics.mean(r["before"] / 4 for r in by["FULL"]),
            "ceiling_before_full_score": sum(r["before"] == 4 for r in by["FULL"]) / n,
            "after_mean": {c: statistics.mean(r["after"] / 4 for r in by[c]) for c in conds},
            "net_gain_mean": {c: statistics.mean(delta[c]) for c in conds},
            "valid_json": {c: sum(r["valid_json"] for r in by[c]) / n for c in conds},
            "consistent": {c: sum(r["consistent"] for r in by[c]) / n for c in conds},
            "G1_FULL_minus_NOINFO": boot(delta["FULL"], delta["NOINFO"]),
            "FULL_minus_PUBLIC": boot(delta["FULL"], delta["PUBLIC"]),
            "COARSE_minus_PUBLIC": boot(delta["COARSE"], delta["PUBLIC"]),
            "PUBLIC_minus_NOINFO": boot(delta["PUBLIC"], delta["NOINFO"])}
    summ["G1_pass"] = summ["G1_FULL_minus_NOINFO"]["mean"] >= 0.15 and summ["G1_FULL_minus_NOINFO"]["lo"] > 0
    (HERE.parent / "results" / "dev2_service_check.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1))
    print(json.dumps(summ, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
