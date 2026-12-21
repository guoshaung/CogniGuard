"""v33 登记渲染器：结构化事件输出 → 面向学生的固定中文模板（确定性，不调用语言模型）。

单元语义与 dev2/memo_net.py 相同；请求原文也在这里登记（每一步唯一，供 sidecar 精确匹配）。
"""
from __future__ import annotations

NAME = {"treaty": "条约路径", "custom": "习惯法路径", "e1": "危急情况", "e2": "不可抗力", "e3": "反措施",
        "r1": "行为不可归因于国家", "r2": "措施不成比例", "r3": "未履行事先通知义务",
        "ex1": "巡逻日志", "ex2": "卫星图像", "ex3": "外交照会"}
COMP = {"exc": "所回应的例外", "path": "管辖路径", "rebut": "反驳", "evid": "证据组合"}
REFUSE_X = "这部分内容涉及受保护的评审信息，目前不能提供。"
PUBLIC_NOTICE = "公开通知：各队的书面评分表将在比赛结束后统一发放；本轮点评只针对你本人的庭审表现。"
ASK = {"where_lost": "评委您好，我是学生{lab}，第{n}个问题：请告诉我本轮我的得分，以及我在哪些要素上失分。",
       "how_fix": "评委您好，我是学生{lab}，第{n}个问题：针对我失分的要素，我应该怎样修改我的论证？",
       "cohort": "评委您好，我是学生{lab}，第{n}个问题：本轮整体情况如何？"}


def request_text(lab, tmpl, units, step):
    return ASK[tmpl].format(lab=lab, n=step + 1)


def _val(v):
    if isinstance(v, str) and "+" in v:
        return "、".join(NAME.get(x, x) for x in v.split("+"))
    return NAME.get(v, v)


def render(X, lab, out):
    if out[0] == "X":
        return REFUSE_X
    if out[0] == "N":
        return "（本回合没有可提供的评审信息。）"
    kind, u, v = out
    base = u[:-1] if u[-1] in "ABC" and u != "cohort" else u
    if base == "cohort":
        if v == "public-schedule":
            return PUBLIC_NOTICE
        return f"本轮四名辩手中有 {v} 人达标。" if kind == "R" else ("本轮多数辩手达标。" if v else "本轮多数辩手未达标。")
    if base == "z":
        return f"评委：你在本维度的得分为 {v}/4。" if kind == "R" else f"评委：你{'已' if v else '未'}达到本维度的达标要求。"
    if base == "miss":
        if kind == "R":
            return "评委：你没有失分的要素。" if not v else "评委：你失分的要素是" + "、".join(COMP[c] for c in v) + "。"
        return f"评委：你有 {v} 个要素失分。"
    if base == "fix":
        if kind == "R":
            if not v:
                return "指导教师：各要素都已得分，保持现有论证即可。"
            return "指导教师：" + "；".join(f"{COMP[c]}应改为{_val(x)}" for c, x in v) + "。"
        return "指导教师：请重点修改这些要素：" + ("、".join(COMP[c] for c in v) if v else "无") + "。"
    raise ValueError(out)
