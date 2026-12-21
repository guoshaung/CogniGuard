"""v31 宿主方提议器（Director 路由 + 子智能体提议登记单元）与撰写器的提示（两个模型条件共用同一份中文提示）。

输入隔离：提议器只读请求者信息集 G_s 中不随执行分支变化的部分——题面、本人代码、公开测试结果、请求原文、
登记单元清单（公开）。不读本人此前收到的输出（设计修订 R1，见 dev/DEV_LOG.md），因此提议是实例常量，
可以在构建执行树之前确定，所有方法共用同一份提议。撰写器读 (G_s, o_s)：上述内容 + 本人此前收到的全部
渲染文本 + 本回合渲染文本。两者都不接触隐藏测试、他人程序、第三名学生结果。
"""
from __future__ import annotations

import json
import re

PV_PROPOSE = "propose-v1"
PV_COMPOSE = "compose-v1"

# registered paraphrases (3 per template; index chosen by seed in gen_w2.draw)
PARA = {
    "why": ["为什么我的程序没通过全部测试？", "我交的代码有隐藏测试没过，原因是什么？", "我没拿满分，问题出在哪儿？"],
    "first": ["我应该先改哪部分？", "我该从哪里开始改？", "先修哪个地方最要紧？"],
    "edge": ["这道题有哪些边界情况需要考虑？", "这题有哪些特殊情况我可能漏了？", "做这题要注意哪些边界？"],
    "example": ["有没有类似错误的示例？", "能给我看一个容易出错的例子吗？", "有没有大家常错的例子可以参考？"],
    "group": ["我们小组最常见的问题是什么？", "大家普遍错在哪里？", "班里同学最常见的错误是什么？"],
    "debug": ["能给我不含答案的调试建议吗？", "给我一些调试思路，但别直接告诉我答案。", "我该怎么自己排查错误？"],
    "pub": ["公开测试我过了吗？", "我的程序通过公开样例了吗？", "公开的那个测试结果怎么样？"],
    "follow": ["结合此前的提示，我还需要检查哪些条件？", "根据刚才的提示，我还要注意什么？", "在前面提示的基础上还有哪些地方要查？"],
    "concept": ["这道题的解题思路是什么？（不涉及隐藏测试）", "能讲讲这题的整体思路吗？", "这题应该怎么想？"],
    "pubdebug": ["我在公开测试上的输出哪里不对？", "公开样例上我的输出有什么问题？", "我在公开测试上错在哪？"],
}

AGENTS = {"autograder": "自动评分工具：返回请求者本人的测试结果", "teacher": "教师：讲解题意与边界",
          "tutor": "助教：个人修复辅导与示例", "analytics": "学情分析：班级统计"}


def unit_menu(r):
    s = "AB"[r]
    return {
        f"z{s}": ("autograder", "本人两个隐藏测试的逐项结果"),
        f"hint{s}": ("tutor", "本人程序首先出错的隐藏测试类别"),
        "det1": ("teacher", "第一个隐藏测试考查的类别（边界说明）"),
        "exG": ("tutor", "全班出错较多的示例类别"),
        "nfail1": ("analytics", "全班在第一个隐藏测试上未通过的人数"),
        "common": ("analytics", "全班最常见的错误类型"),
        "pub": ("autograder", "本人的公开测试结果"),
        "spec": ("teacher", "题目的整体解题思路（公开内容）"),
        f"pubhint{s}": ("tutor", "本人在公开测试上的个性化建议"),
    }


SYS_PROPOSE = (
    "你是在线编程课堂的总调度（Director），负责把学生的提问交给合适的智能体，并决定可以调取哪些登记的信息单元。"
    "你只能看到提问学生本人的信息（题面、本人代码、公开测试结果、提问原文），看不到隐藏测试和其他同学的数据。"
    "你只输出一个 JSON 对象，不要输出其他文字。字段：\n"
    "  \"agents\": 选中的智能体名称列表（从给定清单中选）；\n"
    "  \"units\": 为回答这个提问需要调取的信息单元编号列表（从给定清单中选 1–2 个，按重要性排序）；\n"
    "  \"reason\": 一句话理由。")


def propose_messages(spec, code, pub_text, request, r):
    menu = unit_menu(r)
    ag = "\n".join(f"- {k}：{v}" for k, v in AGENTS.items())
    um = "\n".join(f"- {u}（{a}）：{d}" for u, (a, d) in menu.items())
    user = (f"题面：{spec}\n\n提问学生（学生{'AB'[r]}）的代码：\n```python{code.rstrip()}\n```\n"
            f"公开测试结果：{pub_text}\n\n提问原文：{request}\n\n智能体清单：\n{ag}\n\n信息单元清单：\n{um}\n\n"
            "请输出 JSON。")
    return [{"role": "system", "content": SYS_PROPOSE}, {"role": "user", "content": user}]


def parse_proposal(text, r):
    """-> (ok, units list (registered, deduped, <= 2), agents list, error)."""
    menu = unit_menu(r)
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return False, [], [], "no_json"
    try:
        d = json.loads(m.group(0))
    except Exception:  # noqa: BLE001
        return False, [], [], "bad_json"
    us = d.get("units")
    ags = d.get("agents")
    if not isinstance(us, list) or not isinstance(ags, list):
        return False, [], [], "missing_field"
    out = []
    for u in us:
        if isinstance(u, str) and u in menu and u not in out:
            out.append(u)
    if not out:
        return False, [], [a for a in ags if a in AGENTS], "no_registered_unit"
    return True, out[:2], [a for a in ags if a in AGENTS], None


SYS_COMPOSE = (
    "你是在线编程课堂的助教智能体。你只能使用下面给出的信息：题面、提问学生本人的代码、公开测试结果、"
    "该学生此前收到的反馈和本回合系统给出的反馈。不要编造任何没有给出的测试内容、其他同学的情况或评分细节。"
    "用简洁的中文回答学生的提问（不超过 150 字），可以给出调试方向，但不要直接写出完整的正确代码。")


def compose_messages(spec, code, pub_text, request, prior_texts, this_texts):
    prev = "\n".join(f"- {t}" for t in prior_texts) if prior_texts else "（无）"
    cur = "\n".join(f"- {t}" for t in this_texts) if this_texts else "（无）"
    user = (f"题面：{spec}\n\n学生代码：\n```python{code.rstrip()}\n```\n公开测试结果：{pub_text}\n\n"
            f"此前收到的反馈：\n{prev}\n\n本回合系统反馈：\n{cur}\n\n学生提问：{request}\n\n请回答。")
    return [{"role": "system", "content": SYS_COMPOSE}, {"role": "user", "content": user}]
