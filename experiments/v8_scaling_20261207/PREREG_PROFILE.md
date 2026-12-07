# PREREG_PROFILE：联合保护的性能剖析（PREREG_SCALE 的独立附录）

**冻结：** 2026-12-07，在任何剖析运行之前；`PREREG_SCALE` 不变。哈希见 `PREREG_PROFILE.sha256`。
**代码：** 提交 `d9b47bb` 的冻结代码，不修改；剖析只在外层用 `cProfile` 与 `tracemalloc` 包装 `ek1._run`，脚本为 `profile_ek1.py`。
**证据等级：** OFFLINE。只描述耗时构成，不作假设检验。

## 1. 问题

N 增大时，联合保护的耗时主要花在哪里：
- 联合状态，即历史树的展开与分组；
- 联盟（视图）枚举；
- LP 求解；
- 精确审计。

各部分如何随 N 与保护规模 m 增长，内存峰值多大。

## 2. 设计

- 种子：正式种子 410000–410399 中，对 N = 3、4、5、6 各取前 8 个有效实例（按种子顺序，不看结果挑选）。
- 每个实例运行一次完整的 `ek1._run`，即全部 m 与两个组。cProfile 记录各函数的自身耗时与累计耗时，tracemalloc 记录内存峰值。
- 函数归类，规则写在脚本中，冻结后不改：
  - 实例生成：`md.make`；
  - LP 求解：`Ctx.lp`（ma 与 ma_d1）及 `scipy` 内部函数；
  - 精确有理数认证：`certify`、`det_exact`、`vmax_ex`、`exact_row`、`agg_ex` 与 `fractions` 模块；
  - 联盟枚举与按视图分组：`Ctx.group`、`Ctx.vin`、`Ctx.key`、`Ctx.holdings`、`Ctx.comb_ok`、`Ctx.constraint_beliefs`、`groups_for`、`restrict`；
  - 联合状态（历史树）展开：`build`、`apply`、`extend`、`menu`、`menu_cert`、`agg`；
  - 精确审计：`audit_exact`、`audit`、`comb_by_size`、`true_utility_exact`；
  - 其余。
  - 归类按函数的自身耗时（tottime）累加，规则见 `profile_ek1.py` 的 `CATS`。

## 3. 报告

- 各类别耗时占比随 N 的变化，以及 m = 1、2、N 时的对比；
- 历史树节点数、视图数、LP 调用次数随 N 的增长；
- 内存峰值。
- 结论只描述瓶颈所在。N = 5、6 是规模边界实验，不能据此宣称解决了真实课堂的可扩展性。
