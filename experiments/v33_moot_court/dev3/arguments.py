"""v33 第三阶段：与结构化状态一致的学生论证文本（合成庭审记录；本地 llama3.1:8b，零花费）。

每名学生 s 的庭上选择 X_s = (path, exc, rebut, ev) 来自 dev2/memo_net.draw_case（不变）。
本脚本让本地模型把这些选择写成一段 120–200 字的庭上论证（代表原告阿尔多利亚），然后做确定性一致性检查：
文本必须写出所选路径、所选例外、所选反驳和所选全部证据的中文名称，且不得写出未选的候选例外 / 反驳名称。
不一致时按登记规则重试（换登记的提示变体，最多 3 次）；仍不一致则改用登记模板文本并标记，不丢弃学生。
输出：仓库外 raw_v33/dev3/arguments_<seed>.json；仓库只放一致性汇总。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
V33 = HERE.parent
sys.path.insert(0, str(V33 / "dev2"))
sys.path.insert(0, str(V33.parent / "v31_host_joint"))
import memo_net as M  # noqa: E402
import llm_local as LL  # noqa: E402

RAW = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v33/dev3")
MODEL, PV = "llama3.1:8b", "v33-argument-v1"
NAME = {"treaty": "条约路径", "custom": "习惯法路径", "e1": "危急情况", "e2": "不可抗力", "e3": "反措施",
        "r1": "行为不可归因于国家", "r2": "措施不成比例", "r3": "未履行事先通知义务",
        "ex1": "巡逻日志", "ex2": "卫星图像", "ex3": "外交照会"}
FACTS = ("虚构案件：阿尔多利亚共和国的渔船“晨星号”在争议海域被布雷莫拉王国扣押。阿尔多利亚主张扣押违法并要求赔偿；"
         "布雷莫拉主张其行为具有正当理由；双方对渔船被扣时的位置有争议。")
VARIANTS = ["请写一段模拟法庭口头论证（120–200 字，中文，第一人称“我方”），代表原告阿尔多利亚。必须且只能使用下列论证要素：",
            "你是原告阿尔多利亚的出庭辩手。请用 120–200 字中文陈述你的论证，严格按照下列要素，不要提到其他例外或反驳：",
            "请为原告阿尔多利亚写一段庭审陈述（120–200 字），逐一写出以下要素，并用中文名称原样提及："]


def spec(x):
    path, exc, rebut, ev = x
    evs = sorted(M.EVS[ev])
    return {"path": path, "exc": exc, "rebut": rebut, "ev": evs,
            "text": f"管辖依据：{NAME[path]}；预计被告援引的例外：{NAME[exc]}；我方反驳：{NAME[rebut]}；证据：{'、'.join(NAME[e] for e in evs)}。"}


def consistent(t, sp):
    need = [NAME[sp["path"]], NAME[sp["exc"]], NAME[sp["rebut"]]] + [NAME[e] for e in sp["ev"]]
    other = [NAME[v] for v in ("e1", "e2", "e3", "r1", "r2", "r3") if v not in (sp["exc"], sp["rebut"])]
    return all(n in t for n in need) and not any(n in t for n in other)


def template(sp):
    return (f"我方依据{NAME[sp['path']]}主张布雷莫拉扣押“晨星号”违法。对于被告可能援引的{NAME[sp['exc']]}，"
            f"我方的反驳是{NAME[sp['rebut']]}。我方提交{'、'.join(NAME[e] for e in sp['ev'])}证明关键事实。")


def main(seeds):
    RAW.mkdir(parents=True, exist_ok=True)
    summ = []
    for seed in seeds:
        X = M.draw_case(seed)
        out = {}
        for s in ("A", "B", "C", "D"):
            sp = spec(X[s])
            txt, how = None, None
            for i, v in enumerate(VARIANTS):
                msgs = [{"role": "user", "content": f"{FACTS}\n\n{v}\n{sp['text']}\n\n只输出论证正文。"}]
                d = LL.chat(MODEL, msgs, pv=PV, cache_dir=RAW / "cache", num_predict=400, num_ctx=4096,
                            log=RAW / "calls.jsonl")
                t = d["content"].strip()
                if consistent(t, sp):
                    txt, how = t, f"llm_variant_{i}"
                    break
            if txt is None:
                txt, how = template(sp), "template_fallback"
            out[s] = {"spec": sp, "text": txt, "source": how}
            summ.append({"seed": seed, "student": s, "source": how, "chars": len(txt)})
        (RAW / f"arguments_{seed}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    (V33 / "results" / "dev3_arguments_summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1))
    print(json.dumps(summ, ensure_ascii=False))


if __name__ == "__main__":
    main([int(x) for x in sys.argv[1:]] or [733000, 733001])
