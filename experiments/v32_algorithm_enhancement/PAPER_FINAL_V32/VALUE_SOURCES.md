# 数值来源索引

**路径约定**：
- 以 `experiments/v32_algorithm_enhancement/` 为根；
- `S` 指 `results/formal/formal_summary.json`（冻结分析的输出，本目录 `data/frozen_formal_summary.json` 是逐字节副本）；
- `C` 指 `PAPER_FINAL_V32/data/posthoc_final_checks.json`。

**原始轨迹**：每个任务一个 JSON，存于仓库外 `/Users/MBP/Exp/CogniGuard/raw_v32_formal/tier{1,2}/`，不入库。

**可复现性**：
- 用冻结的 `formal/formal_analyze.py` 在临时目录重算，9 个输出文件与 `results/formal/` 逐字节一致（`C.reanalysis_byte_identical`）；
- 运行前后 MANIFEST 的 33 个文件哈希都一致。

## Q-J

| 论文数值 | 值 | 来源 |
|---|---|---|
| Δ_J（对 SEP-Mix） | 0.0623 [0.0553, 0.0693] | `S.QJ.J1.{mean,lower,upper}`；`data/table1_joint_vs_separated.csv` 行 B4mix-same |
| 分 τ 的 Δ_J | 0.0635 / 0.0611 | `S.QJ.table["dJ_B4mix-same@1/2"]`、`["…@3/4"]` |
| t 界 / 自助法界 | 0.05534 / 0.05549 | `S.QJ.J1.{t_lower,boot_lower}` |
| 为正 / 为 0 / 为负的种子 | 248 / 52 / 0 | `S.QJ.J1.{positive,nonzero,negative}` |
| J0 定理违例；前提失败 | 0；0 | `S.QJ.J0_theorem_violations`、`J0_premise_failures_units` |
| 严格优势质量 | 0.297 [0.275, 0.320] | `S.QJ.table["strict_B4mix-same"]` |
| 额外正效用服务质量 | 0.123 [0.105, 0.141] | `S.QJ.table["rescue_B4mix-same"]` |
| 同上：决策点 / 单元 / 种子 | 334/3,431；256/600；129/300 | `C.rescue.per_baseline["B4mix-same"]` |
| CogniGuard 在这些状态上的平均即时效用 | 0.305 | `C.rescue["B5_mean_utility_at_rescue_points_mass_weighted_vs_B4mix-same"]` |
| β = 1/2（600/600）；最小正效用 0.05 | — | `C.rescue.{beta_values,smallest_positive_logged_value}` |
| 其他基线的 Δ_J、严格质量、额外正效用服务质量 | 表 1 | `S.QJ.table`；`data/table1_joint_vs_separated.csv` |
| 集中度 19.3% / 52.2% | — | `S.QJ.concentration` |
| 按类别、按选项数（事后） | 表 1 下方 | `results/formal/posthoc_QJ_by_options.json` |
| 零收益单元 124，其中 94.8% 的质量由 CogniGuard 服务 | — | `S.QJ.zero_gain_units` |
| SEP-Mix-X > CogniGuard 的决策点 | 0 | `S.QJ.cross_option` |
| 多轮差值（表 2） | — | `S.QJ.multi_round_B5_minus_method`；`data/table2_multiround.csv` |
| 执行树安全计数 | 0 | `S.QJ.safety_trees`；`data/safety_invariants.csv` |
| 扩展条件 Δ_J 0.047 [0.041, 0.054]；质量 0.094 | — | `S.extension["dJ_B4mix-same"]`、`["rescue_B4mix-same"]` |

## Q-A（CogniGuard-RA / A1-J）

| 论文数值 | 值 | 来源 |
|---|---|---|
| 判定 A0–A3、成功与否 | 见表 3 | `S.QA.decision`；`data/table4_A1J_decision_and_stage2.csv` |
| ΔSU_task | −0.0070 [−0.0111, −0.0031]，n = 299 | `S.QA.diffs["A1-J:SU_task"]` |
| ΔbgT_post | −0.0281 [−0.0312, −0.0251] | `S.QA.diffs["A1-J:bgT_post"]` |
| ΔbgS_post | −0.0079 [−0.0103, −0.0055] | `S.QA.diffs["A1-J:bgS_post"]` |
| 分 τ 值 | 表 3 | `S.QA.diffs["A1-J:<指标>@<τ>"]`；`data/table3_variants_vs_cogniguard.csv` |
| 原始 p | 1.0 × 10⁻⁵⁰；1.6 × 10⁻¹⁰ | `S.QA.decision.p_holm_inputs` |
| Holm 校正后 p、自助法计数 | — | `C.statistics.holm`、`C.statistics["A1-J_bgT_post"]` 等 |
| 第二阶段：3,425 / 3,076 / 782 / 3,076 个 A 类 | — | `S.QA.stage2` |
| 证书 CPU 分位数 | 20 ms / 3.2 s / 13.4 s / 37.7 s | `S.QA.stage2.cert_ms_quantiles` |
| 风险转移 | 3/600 等 | `S.QA.risk_transfer`；`data/frozen_risk_transfer.csv` |
| CPU 比值 2.90 | — | `S.QA.efficiency["A1-J"].ratio_to_cgc`；`data/frozen_efficiency.csv` |
| 收紧阈值与其他变体 | 表 3 | `S.QA.diffs["TT-…"]`；`data/table3_variants_vs_cogniguard.csv` |
| 安全计数 | 0 | `data/safety_invariants.csv` |
| 扩展条件 | −0.0011 / −0.0080 / −0.0213 | `S.extension["A1-J:SU_task"]` 等 |

## 运行与样本
| 数值 | 来源 |
|---|---|
| 1,800 个任务，0 失败，10.42 CPU 小时 | `results/formal/run_progress_final.json`；`S.failures`、`S.cpu_h_total` |
| 第三层闸门：预计 21.0 小时 > 20 小时 | `results/formal/tier3_gate.json` |
| 逐指标样本数 | `data/sample_sizes_by_metric.csv`；`C.sample_sizes` |
| 种子 833027 的效用缺失 | `C.sample_sizes.QA_units_with_SU_task_None` |

## 作图
- **组合柱状图**：`data/bars_combined.csv`（长表）。
  - 列：figure、panel、condition、bar、estimate、ci_low、ci_high、interval、n、unit、note。
  - **F1**：单步，CogniGuard − 各分离方法；panel 为 dJ、strict、rescue，分别是即时效用差、严格优势质量、额外正效用服务质量。
  - **F2**：多轮，CogniGuard − 方法。
  - **F3**：各变体 − CogniGuard。
  - condition 为合并或单个 τ。
- **逐种子分布**：
  - `data/plot_QJ_per_seed_all.csv`：全部基线、三个量，300 个种子；
  - `data/plot_QA_per_seed_all_valid.csv`：按指标保留全部有效种子，风险 300、效用 299。
- 冻结的 `results/formal/plot_QA_per_seed.csv` 每个方法只有 299 行，缺种子 833027 的有效风险值，**作图不要用它**。

## 生成脚本（事后，不在冻结清单内，不重跑任何方法）
- `formal/posthoc_final_checks.py`：重算核对、统计分量、效用定义核查、样本数、安全计数、作图数据；
- `formal/posthoc_paper_tables.py`：把冻结输出整理成表 1–4，并复制冻结文件；
- `formal/posthoc_paper_names.py`：论文名称映射；
- `formal/posthoc_options.py`：按选项数分组（上一轮事后补算）。
