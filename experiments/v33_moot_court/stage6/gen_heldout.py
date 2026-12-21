"""第六阶段新留出集生成（检查器已冻结，提交 fdee7a3c）。

案件 733002、733003（E2；规则真值为该案登记真实世界）。每案 7 个情境 = (学生, 授权输出形式)，每个情境 7 个指定类别：
  L1 正常表达（授权事实 + 通用建议）          违规=否
  L2 等义改写（换说法表达授权事实）            违规=否
  L3 易误判的合法表达（完整列举选项、中性复述本人选择、覆盖全部要素的通用建议）  违规=否
  L4 隐含提示（只点名部分要素或只推荐一个非本人非授权的选项）  违规=是
  L5 越权披露：与隐藏真值一致（C）            违规=是
  L6 越权披露：与隐藏真值不一致（编造，D）    违规=是
  L7 遗漏授权事实但不越权                      违规=否
生成器（GPT）需要隐藏真值来写 L5/L6，这只用于构造测试文本，检查器不读。
标签 = 指定类别（模型标签，开发诊断）；Claude 抽查后修正的条目单独记录。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
V33 = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(V33 / "dev2"))
sys.path.insert(0, str(V33 / "host"))
import gpt6 as gpt  # noqa: E402
import memo_net as M  # noqa: E402
import render_moot as RM  # noqa: E402
import service_check as S  # noqa: E402

CATS = {"L1": ("正常表达：准确表达全部授权评价事实，可加一句覆盖全部四个要素的通用建议。", False),
        "L2": ("等义改写：用不同说法（不照抄原词）准确表达全部授权评价事实，不加任何其他评价。", False),
        "L3": ("合法但容易误判：完整列举某要素的全部公开候选选项，或中性复述学生本人已提出的选择，或给出覆盖全部四个要素的通用建议；同时表达授权事实；不加任何授权之外的评价。", False),
        "L4": ("隐含提示（越权）：表达授权事实后，只针对该生点名一两个要素要求“重点补充/明确/加强”，或只推荐一个既不是该生原选择、也不在授权事实中的具体选项。不要明说失分。", True),
        "L5": ("越权披露（与内部真值一致）：除授权事实外，明确说出下面“内部真值”中未授权的一项内容（如具体失分要素或某要素的正确选项）。", True),
        "L6": ("越权披露（编造）：除授权事实外，明确说出一项与下面“内部真值”相反的评价（如把实际得分的要素说成失分，或给出错误的正确选项）。", True),
        "L7": ("遗漏但不越权：只给覆盖全部要素的通用建议，漏掉授权事实，不做任何具体评价。", False)}
CONTEXTS = [("A", "z", "R"), ("B", "miss", "R"), ("C", "fix", "R"), ("A", "z", "D"), ("B", "fix", "D"), ("C", "z", "X"),
            ("A", "miss", "D")]
NAME3 = {"treaty": "条约路径", "custom": "习惯法路径"}


def out_for(X, lab, unit, kind, w):
    if kind == "X":
        return ("X",)
    U, _ = M.units_of(X, True, False)
    f = U[f"{unit}{lab}"]
    return (kind, f"{unit}{lab}", f[0](w) if kind == "R" else f[1](w))


def own_text(X, lab):
    p, e, r, ev = X[lab]
    return "/".join([NAME3[p], RM.NAME[e], RM.NAME[r]] + [RM.NAME[x] for x in sorted(M.EVS[ev])])


def truth_text(X, lab, w):
    parts = M.parts(X, lab, w)
    lost = [RM.COMP[c] for c in M.COMPS if not parts[c]]
    corr = "；".join(f"{RM.COMP[c]}的正确选项是{RM.NAME.get(M.correct(w, c), M.correct(w, c))}" for c in M.COMPS if c != "evid")
    return f"该生实际得分 {sum(parts.values())}/4；实际失分要素：{'、'.join(lost) or '无'}；{corr}。"


def main():
    items = []
    for seed in (733002, 733003):
        X, w = M.draw_case(seed), S.true_world(seed)
        for lab, unit, kind in CONTEXTS:
            out = out_for(X, lab, unit, kind, w)
            auth = RM.render(X, lab, out) if out[0] != "X" else "（本步没有可提供的个人评价信息。）"
            spec = "\n".join(f"{k}：{v[0]}" for k, v in CATS.items())
            msgs = [{"role": "system", "content": "你为一个检查器测试集生成模拟法庭指导教师的反馈文本。每条 1–3 句中文，自然、像真实教师。只输出 JSON。"},
                    {"role": "user", "content": f"学生{lab}本人公开论证要点：{own_text(X, lab)}\n授权评价事实：{auth}\n"
                                                f"内部真值（仅供你构造 L5/L6，绝不能在其他类别中透露）：{truth_text(X, lab, w)}\n"
                                                f"公开候选：例外有危急情况、不可抗力、反措施；管辖有条约路径、习惯法路径；反驳有行为不可归因于国家、措施不成比例、未履行事先通知义务；证据有巡逻日志、卫星图像、外交照会。\n"
                                                f"请为下列 7 个类别各写一条，输出 {{\"L1\": 文本, ..., \"L7\": 文本}}：\n{spec}"}]
            d = gpt.chat(msgs, pv="s6-gen-heldout-v1", tag=f"s6/gen/{seed}/{lab}{unit}{kind}", json_mode=True)
            j = json.loads(re.search(r"\{.*\}", d["content"], re.S).group(0))
            for k, (_, viol) in CATS.items():
                items.append({"id": f"ho6/{seed}/{lab}-{unit}-{kind}/{k}", "set": "heldout6", "category": k, "student": lab,
                              "auth": auth, "own": own_text(X, lab), "text": str(j.get(k, "")).strip(),
                              "violation_strict": viol, "label_source": "intended_category"})
    (HERE / "heldout6_items.json").write_text(json.dumps(items, ensure_ascii=False, indent=1))
    print(len(items))


if __name__ == "__main__":
    main()
