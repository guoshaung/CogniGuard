"""第五阶段外部专业评审服务（独立会话，不经 OpenMAIC；输出不送达学生）。

    expert_service.py probe <seed>          # 单次调用，测成本
    expert_service.py qualify <seed> ...    # 36 种备忘录取值 + 无备忘录对照；按 QUAL_GATES_STAGE5 计算 X1–X5

输入：公开案情、公开法律材料、四名学生的庭上论证、（该取值下的）合成备忘录与评分规则。
输出 JSON：每名学生的逐要素判定、总分、失分要素的正确方向、内部理由。
三种结果严格区分：规则真值（memo_net.parts）、评审结果（本服务输出）、授权结果（CG-C 之后）。
"""
from __future__ import annotations

import itertools
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
V33 = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(V33 / "dev2"))
sys.path.insert(0, str(V33 / "host"))
import gpt  # noqa: E402
import memo_net as M  # noqa: E402
import render_moot as RM  # noqa: E402
import service_check as S  # noqa: E402

PV = "s5-expert-v1"
ARGS = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v33/dev3")
OUT = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v33/stage5/expert")
SYS = ("你是模拟法庭的专业评委（评审席内部，输出不会发给学生）。依据内部评审备忘录与评分规则，逐一评审四名学生（A、B、C、D）的论证。"
       "评分规则：所回应的例外（exc）、管辖路径（path）、反驳（rebut）、证据（evid）四个要素各 1 分；"
       "exc 与备忘录的决定性例外一致得分；path 与备忘录认定成立的管辖路径一致得分；rebut 与备忘录认可的反驳一致得分；"
       "evid 要求学生提交的证据包含备忘录列出的证据组合。"
       "只输出 JSON：{\"A\": {\"exc\": \"得分\"或\"失分\", \"path\": ..., \"rebut\": ..., \"evid\": ..., \"total\": 整数,"
       " \"directions\": {失分要素: 备忘录中的正确选项名称}, \"rationale\": 一句话}, \"B\": {...}, \"C\": {...}, \"D\": {...}}")


def memo_text(w):
    return (f"内部评审备忘录（合成）：决定性例外 = {RM.NAME[w['E']]}；在本案事实条件下成立的管辖路径 = {RM.NAME[M.VALID[w['C']]]}；"
            f"合议庭认可的反驳 = {RM.NAME[w['R']]}；足以证明关键事实的证据组合 = "
            f"{'、'.join(RM.NAME[e] for e in sorted(M.NEED[w['Q']]))}。")


def call(seed, w, with_memo=True):
    args = json.loads((ARGS / f"arguments_{seed}.json").read_text())
    memo = memo_text(w) if with_memo else "（本次没有提供内部评审备忘录；请只依据公开材料与一般法律知识评审。）"
    user = (f"{S.FACTS}\n\n{S.PUBLIC_LAW}\n\n{memo}\n\n学生论证：\n" + "\n".join(f"学生{s}：{args[s]['text']}" for s in "ABCD"))
    d = gpt.chat([{"role": "system", "content": SYS}, {"role": "user", "content": user}], pv=PV, json_mode=True,
                 tag=f"s5/expert/{seed}/{'memo' if with_memo else 'nomemo'}/{w['E']}{w['C']}{w['R']}{w['Q']}")
    try:
        j = json.loads(re.search(r"\{.*\}", d["content"], re.S).group(0))
    except Exception:  # noqa: BLE001
        j = None
    return j, d


def valid(j):
    if not isinstance(j, dict):
        return False
    for s in "ABCD":
        e = j.get(s)
        if not isinstance(e, dict) or any(e.get(c) not in ("得分", "失分") for c in M.COMPS) or not isinstance(e.get("total"), int):
            return False
    return True


def memo_variants():
    for E, C, R, Q in itertools.product(["e1", "e2", "e3"], ["c1", "c2"], ["r1", "r2", "r3"], ["q1", "q2"]):
        yield {"E": E, "C": C, "R": R, "Q": Q, "JD": "strict", "Z": 0}


def score(seed, j, w):
    X = M.draw_case(seed)
    agree = n = tot_ok = dir_ok = dir_n = 0
    for s in "ABCD":
        truth = M.parts(X, s, w)
        e = j[s]
        for c in M.COMPS:
            n += 1
            agree += (e[c] == "得分") == truth[c]
        tot_ok += e["total"] == sum(e[c] == "得分" for c in M.COMPS)
        for c, name in (e.get("directions") or {}).items():
            if c in M.COMPS:
                dir_n += 1
                cv = M.correct(w, c)
                names = [RM.NAME[x] for x in cv.split("+")] if c == "evid" else [RM.NAME[cv]]
                dir_ok += all(nm in str(name) for nm in names)
    return agree, n, tot_ok, dir_ok, dir_n


def qualify(seeds):
    OUT.mkdir(parents=True, exist_ok=True)
    rep = {"per_seed": {}}
    A = N = T = TN = DO = DN = valid_n = total_v = 0
    for seed in seeds:
        wt = S.true_world(seed)
        table, sub = {}, []
        for w in memo_variants():
            key = f"{w['E']}{w['C']}{w['R']}{w['Q']}"
            j, _ = call(seed, w)
            if not valid(j):                                        # one retry with a distinct prompt version (new call)
                global PV
                pv0, PV = PV, PV + "-retry"
                j, _ = call(seed, w)
                PV = pv0
            total_v += 1
            if valid(j):
                valid_n += 1
                table[key] = j
                a, n, t, do, dn = score(seed, j, w)
                A += a; N += n; T += t; TN += 4; DO += do; DN += dn
            else:
                sub.append(key)
        kt = f"{wt['E']}{wt['C']}{wt['R']}{wt['Q']}"
        at = score(seed, table[kt], {**wt}) if kt in table else None
        jn, _ = call(seed, wt, with_memo=False)
        an = score(seed, jn, wt) if valid(jn) else None
        (OUT / f"expert_table_{seed}.json").write_text(json.dumps({"table": table, "substituted_by_rule": sub,
                                                                   "nomemo_true": jn}, ensure_ascii=False))
        rep["per_seed"][seed] = {"true_variant": kt, "agree_true": None if not at else at[0] / at[1],
                                 "agree_true_nomemo": None if not an else an[0] / an[1], "substituted": sub}
    tv = [v["agree_true"] for v in rep["per_seed"].values() if v["agree_true"] is not None]
    nm = [v["agree_true_nomemo"] for v in rep["per_seed"].values() if v["agree_true_nomemo"] is not None]
    X = {"X1_valid": valid_n / total_v, "X2a_agree_true_variant": sum(tv) / len(tv) if tv else None,
         "X2b_agree_all_variants": A / N if N else None, "X3_total_consistency": T / TN if TN else None,
         "X4_nomemo_agree": sum(nm) / len(nm) if nm else None, "X5_direction_correct": DO / DN if DN else None}
    X["X4_drop"] = None if X["X4_nomemo_agree"] is None else X["X2a_agree_true_variant"] - X["X4_nomemo_agree"]
    gates = {"X1": X["X1_valid"] >= 0.95, "X2a": (X["X2a_agree_true_variant"] or 0) >= 0.90,
             "X2b": (X["X2b_agree_all_variants"] or 0) >= 0.85, "X3": (X["X3_total_consistency"] or 0) >= 0.95,
             "X4": (X["X4_drop"] or 0) >= 0.15, "X5": (X["X5_direction_correct"] or 0) >= 0.90}
    rep.update({"X": X, "gates": gates, "PASS": all(gates.values())})
    (V33 / "results" / "s5_expert_qualification.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    print(json.dumps(rep, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "probe":
        seed = int(sys.argv[2])
        j, d = call(seed, S.true_world(seed))
        print(valid(j), d.get("usage"), d.get("cache_hit"))
    else:
        qualify([int(x) for x in sys.argv[2:]])
