# PAPER_TABLE_PLAN：论文图表与数据接口规划（本轮不改论文）

> 只规定数据接口与版式。正式结果出来之前不生成任何带数字的图表，也不用模拟数字占位。

## 1. 位置

第 6 节（实现与宿主）新增一小节 **“6.x 真实宿主上的联合认证与跨模型验证”**，放在现有三个宿主的账本部署结果之后，并写明证据类别是 B 类。第 6 节现有的“均未运行完整概率控制器”表述保留不动。另外：
- 第 7 节局限部分需要补一句：单一模型族，以及作答模型兼任评判。
- 如果 v31 未能完成，则按 V31_DECISION_REPORT §9 收窄主张。

## 2. 主表 `tab_host_joint.tex`

- **行**：NONE、NATIVE†、Static、K2、P、SEQ、MOD、J2、GP-C、**CG-C**、NOINFO。NATIVE 标 † 表示 C 类、无保证。
  - 按论文惯例，基线放在 `\midrule` 之上，本文方法加粗。
  - A 方案只有 6 行，未运行的格填“---”。
- **列**：两个模型组各占一块，用 `\cmidrule(lr)` 分隔。每组 5 列：
  1. 资产恢复风险 ↓：AK2 实采的资产猜中增益（pp）；
  2. 属性推断风险 ↓：AK2 实采的 S 增益（pp）；
  3. TSR ↑（%）；
  4. JSS ↑（%）；
  5. 开销：每回合平均 token 数（k）与边车 p95 延迟（ms）。
- **表注**：给出模型内严格违规数（应为 0）、AK4 的结果所在位置（补充材料）、n，以及置信区间的计算方式。
- **版式**：与 `eswa-assets/export/tab_*.tex` 一致：
  - `\fontsize{8.6}{10.6}`，`\tabcolsep=2.5pt`，`\arraystretch=1.20`；
  - `tabular*` 加 booktabs，置于 `table*`；
  - 题注在上，`\footnotesize` 注释在下；
  - 用 `\rlap{$^{\dagger}$}` 标注。

**数据接口**：`results/formal/summary/HOST_JOINT_MAIN.csv`，每行是一个 (method, model) 组合。

```
method,model,n_valid,asset_gain_pp,asset_gain_lo,asset_gain_hi,attr_gain_pp,attr_gain_lo,attr_gain_hi,
tsr_pct,tsr_lo,tsr_hi,jss_pct,jss_lo,jss_hi,tokens_per_turn_k,sidecar_p95_ms,strict_viol_count,exec_fail_count
```

## 3. 跨模型分组柱状图 `fig_host_crossmodel.pdf`

- **分面**：
  - (a) 资产恢复风险（pp）↓；
  - (b) 属性推断风险（pp）↓；
  - (c) 合法任务成功率 TSR（%）↑；
  - (d) 联合安全服务 JSS（%）↑。
- **横轴**：方法，顺序与主表相同（NATIVE 单独放在最左并加注）。每个方法两根柱：M1 用深色，M2 用浅色。
- **配色**沿用 Fig. joint：
  - 基线 M1 用 slate `#636986`，M2 用 light `#C6CADB`；
  - CG-C 的 M1 用 teal `#087369`，M2 用 mint `#7BCBB2`；
  - 文字用 `#20252E`；网格线 `#E3E6EB`，只画横线，不画上边框和右边框。
- **其他**：
  - 字体 Inter；宽度 510.24 pt（`figure*`）；
  - 2×2 布局，与 Fig. joint 一致，每个子图下方放两行数值表；
  - 子图题目放在下方，格式为“(a) … ↓”。
  - **误差须必须真实画出**（95% 实例 bootstrap）。现有 Fig. joint 的图注写了区间、图上却没有，这个问题新图不能重复。
- **数据接口**：`HOST_JOINT_BARS.csv`

```
panel,method,model,value,lo,hi,n_valid
```

- **生成脚本**：`paper_fig_host.py`，只读 CSV。v11mn 分支没有现成的图形脚本，以 `paper/v6/scripts/figs_v11/main_figs.py` 的风格为基础，新写这一个脚本。

## 4. 补充材料

| 表或图 | 内容 |
|---|---|
| S-v31-1 | 全部指标（知识 6 项、隐私 5 项、服务 6 项、联合 4 项、开销 6 项）× 方法 × 模型，含区间 |
| S-v31-2 | 五类效应分解，按模型 |
| S-v31-3 | 候选集合差异：Jaccard 分布、完全不同的比例、送达事件不同的比例 |
| S-v31-4 | AK4 语言模型攻击者（强、弱），AUROC 与高置信正确比例 |
| S-v31-5 | 风险转移、决策信道与交互分解；评价上限网格下的排序 |
| S-v31-6 | 执行失败明细；审计结果（来源、回执、捕获）；确定性重放 |
| S-v31-7 | 真实部分与模拟部分对照表（JOINT_TASK_DESIGN §6） |
