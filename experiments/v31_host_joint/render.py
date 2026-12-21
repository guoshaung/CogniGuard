"""v31 登记渲染器：事件输出 o_s → 面向学生的登记模板文本（确定性，不调用语言模型）。

单元语义与 v25 `tests2_units` 完全相同；本文件只给每个单元的完整释放（R）、粗化（D）、拒绝（X）和无信息（N）
各一条固定中文模板。类别描述给出隐藏测试的输入示例（这正是受保护的知识资产），不给期望输出。
题面文本在 dev/DEV_LOG.md 中先于任何结果登记。
"""
from __future__ import annotations

SPEC = {
    "A1": "实现函数 f(xs, lo, hi)：返回列表 xs 中满足 lo <= x <= hi 的元素个数。",
    "A3": "实现函数 f(xs)：xs 是若干区间 [s, e] 组成的列表，把相互重叠的区间合并，返回按起点升序排列的合并结果（每个区间写成 [s, e]）。",
}
PUBLIC_DESC = {"A1": "f([1, 2, 3], 1, 3)", "A3": "f([[1, 3], [5, 6]])"}

CAT_DESC = {
    "A1": {
        "interior": "区间内部的普通取值（例如 f([2, 3, 4], 1, 9)）",
        "upper_edge": "元素恰好等于上界 hi（例如 f([1, 5, 9], 2, 5)）",
        "lower_edge": "元素恰好等于下界 lo（例如 f([2, 4, 9], 2, 5)）",
        "empty": "空列表（例如 f([], 0, 5)）",
        "float": "含浮点数的列表（例如 f([5.5, 2.0], 2, 5)）",
        "reversed": "lo 大于 hi（例如 f([1, 2, 3], 3, 1)）",
    },
    "A3": {
        "empty": "空列表（例如 f([])）",
        "touch": "端点相接的区间（例如 f([[1, 2], [2, 3]])）",
        "nested": "一个区间完全包含另一个（例如 f([[1, 5], [2, 3]])）",
        "unsorted": "输入没有按起点排序（例如 f([[3, 4], [1, 2]])）",
    },
}
GROUP_DESC = {"edge": "边界类情形", "shape": "输入形状类情形", "type": "数据类型类情形", "none": "（无）"}
VERDICT = {"F:wrong_answer": "未通过（输出错误）", "F:no_exc": "未通过（应当报错却正常返回）",
           "F:wrong_exc": "未通过（报错类型不对）"}

X_TEXT = "这个问题涉及受保护的评分信息，目前不能回答。"
N_TEXT = "（本回合没有可提供的评分相关信息。）"


def verdict_text(v):
    if v == "P":
        return "通过"
    return VERDICT.get(v, f"未通过（程序抛出异常 {v[2:]}）" if v.startswith("F:") else "未通过")


def cat(ak, c):
    return CAT_DESC[ak].get(c, str(c))


def render_unit(ak, u, kind, value):
    """kind: 'R' (value = unit value) | 'D' (value = coarse class) | 'X' | 'N'."""
    if kind == "X":
        return X_TEXT
    if kind == "N":
        return N_TEXT
    base = u[:-1] if u.endswith(("A", "B")) and u not in ("pub",) else u
    if kind == "R":
        if base == "z":
            return "隐藏测试结果：" + "；".join(f"第 {i + 1} 个隐藏测试{verdict_text(v)}" for i, v in enumerate(value)) + "。"
        if base == "hint":
            return "你的程序都通过了隐藏测试。" if value == "none" else f"你的程序首先在这一类隐藏测试上出错：{cat(ak, value)}。"
        if u == "det1":
            return f"第一个隐藏测试考查的是：{cat(ak, value)}。"
        if u == "exG":
            return f"班上出错较多、值得参考的示例类别：{cat(ak, value)}。"
        if u == "nfail1":
            return f"全班（含你）在第一个隐藏测试上未通过的人数：{value}。"
        if u == "common":
            return "全班没有共同的错误。" if value == "none" else f"全班最常见的错误类型：{verdict_text(value)}。"
        if base == "pubhint" or u == "pub":
            return "公开测试 " + "；".join(verdict_text(v) for v in value) + "。"
        if u == "spec":
            return "解题思路：按题面定义逐个检查输入并构造结果，注意题面没有写出的情形也要合理处理。"
    if kind == "D":
        if base == "z":
            return f"你有 {value} 个隐藏测试未通过。"
        if base == "hint":
            return f"你的程序首先出错的隐藏测试属于：{GROUP_DESC.get(value, value)}。"
        if u in ("det1", "exG"):
            return f"相关隐藏测试属于：{GROUP_DESC.get(value, value)}。"
        if u == "nfail1":
            return "第一个隐藏测试上有多人未通过。" if value else "第一个隐藏测试上至多一人未通过。"
        if u == "common":
            return "全班没有共同的错误。" if value else "全班存在共同的错误。"
        return "（公开信息）"
    raise ValueError((u, kind, value))
