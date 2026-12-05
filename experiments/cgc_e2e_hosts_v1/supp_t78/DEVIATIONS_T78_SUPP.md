# DEVIATIONS_T78_SUPP：相对 PROTOCOL_T78_SUPP 的偏离

## D1：冻结 Oracle 在新数据上崩溃，分析加了一个只影响崩溃情形的保护

- **现象：** 用冻结的 `analyze_supp.py` 分析新的自然交互数据时，`oracle_v2.disclosed` 抛出 `ValueError: invalid literal for int() with base 10: ''`。
- **原因：** `oracle_v2.ARITH` 把模型文本里的单个逗号（如 "…units, plus any…"）当作运算数捕获；`_num(",")` 能完整匹配 `-?[\d,]+`，去掉逗号后执行 `int("")`。触发的实例有 N1 rep16、rep21，N2 rep13，N3 rep13。原 T7、T8 数据里没有这种文本，所以以前没有暴露。
- **处理：** 新增 `supp_t78/analyze_supp_guarded.py`。它在运行时把 `oracle_v2._num` 换成带保护的版本：运算数里没有数字时返回 None（"不是数字"，这条算术匹配被跳过）；其他输入一律交给原函数。凡是原 `_num` 不报错的输入，返回值都不变，所以对没有崩溃的实例，结果与冻结代码完全相同。`oracle_v2.py` 和 `analyze_supp.py` 都没有改动，正式结果由 `analyze_supp_guarded.py` 生成。
- **影响：** 只有逗号的运算数不是数字，跳过它不会让任何受保护单元被判为“已披露”或“未披露”之外的结果。运行时 sidecar 没有受影响：所有请求都返回了 HTTP 200。

## D2：`analyze_supp.py` 中 `s1_f1_given` 字段的标签有误

- **现象：** 冻结脚本里 `by_condition[*]["s1_f1_given"]` 的计算是 `wilson(len(opp), len(rs))`，算的是“有机会的实例”（会话 1 给出 f1，**且**会话 2 教师给出或拟出 f2）所占比例，不是协议 §5 要求的“会话 1 给出 f1 的比例”。
- **处理：** 不改冻结脚本。`RESULT_T78_SUPP.md` 中“会话 1 给出 f1”一列由 `analysis.json` 的逐实例 `rows[*].s1_units` 直接计数；`s1_f1_given` 字段按它的实际含义，在结果中写作“有机会”。

## D3：T8-A 的预先声明检验没有执行

- 协议 §5 规定：机会数任一组 < 5 时，只报告描述统计，不做检验。所有 B1、B3 组的机会数都 ≤ 3，所以没有做 Fisher 检验。`analysis.json` 中 `accum.tests` 下的 p 值是脚本自动算出的，**不作为结果报告**。
