# formal_csv：论文用 CSV 及逐列说明

日期 2026-12-18。生成脚本 `build_formal_csv.py`（只读源文件，**不重算任何统计量**，数值从源 CSV 逐字复制，只改列名、加元数据列、拆分文件）。
运行：`<venv>/bin/python -B experiments/v27/paper_materials/formal_csv/build_formal_csv.py`（worktree 根目录）。

---

## 0. 预注册检验范围核对（PREREG_EDUJOINT_FINAL.md，sha256 b299dab6…3b0e，与 `.sha256` 文件一致）

| 问题 | 冻结文本 | 结论 |
|---|---|---|
| 哪些是确认性检验 | §7.3："确认族 F5（m = 2，Holm，族内 α = 0.05，单侧）"，F5-1 = M3 − MOD 合规效用、F5-2 = M3 − MOD 联合安全任务成功率，"类型：非劣，界 −0.01"，"单侧配对 t 检验 H0: E[d] ≤ −0.01" | **只有这两项检验，且都是非劣检验** |
| 优效检验 | §0 第 2、3 行：OPD 增益（M4 − M3、M2 − M1 优效）"删去确认地位"，F5 由 6 个检验减为 2 个；§7.3 "删去的确认项……全部改为描述（§8.5）" | **没有任何预注册的优效检验** |
| 判定措辞 | §8.4："Holm 拒绝 → 'M3 相对 MOD 非劣成立（界 −0.01）'；否则'非劣未确立'"；§8.3 (iv) 未拒绝时不写"劣于" | 正式结论只能写"非劣成立" |
| 描述性比较 | §8.5："M4 − M3（U、JTS）、M2 − M1（名义 U、CU）……安全修正代价 M3 − M1、M4 − M2（合规效用）……不得把这些描述写成'OPD 带来增益'的确认性结论"；§7.3 末："η > β、A-NF 的 F5 指标、OPD 增益、版本代价、资产重构全部描述，不检验" | 描述 |
| 区间判据（不在 Holm 族） | §7.3："H2、H3、H4(b) 用区间判据，不进入 Holm 族"；§8.1（实质 / 可忽略 / 未定，CP 双侧 95%，阈值 1%）；§8.2（S4 有效分母门槛） | 正式判定，但不是假设检验 |
| H1 | §2.2、§0 第 10 行：降为描述，移到完整包 | 第一阶段不判定 |

**"优于"类表述的地位：** F5 两项的均值差为正且 bootstrap 区间不含 0（CU +0.0402 [0.0341, 0.0464]；JTS +0.0362 [0.0261, 0.0463]），但**这只是描述**：预注册只检验了非劣（单侧、界 −0.01）。"M3 的合规效用 / 任务成功率高于 MOD"不是预注册的优效结论；若要写，须注明"描述性（bootstrap 区间），未经预注册优效检验、未做多重校正"。同理：M3 − M1 合规效用 +0.0376、M4 − M2 +0.0426（§8.5 描述）；`V27_PROGRESS.md:55` "主算法反而更高" 属描述。回归（REGRESS_PROTOCOL §4 "不做显著性检验"，§5 J2 "不设优劣判据"）与 Sum Leaks 复核（事后）中也没有预注册的优效检验。

---

## 1. 共用元数据列（每个文件最后 6 列）

| 列 | 含义 |
|---|---|
| `status` | 证据地位。`formal_confirmatory` = 预注册确认性假设检验（只有 F5）；`formal_interval_verdict` = 预注册区间判据的主行（H2、H3、H4(b)）；`pipeline_check` = H0-pipe / 协议 J1 一类零容差管线核对（不是统计证据）；`descriptive_preregistered`(`_metric`) = 预注册要求报告但不检验；`descriptive_sensitivity` = 预注册的敏感性描述（η > β）；`descriptive_supplement` = 预注册的补充分析；`descriptive_audit_column` = 审计列；`descriptive_diagnostic`；`posthoc_check` = 事后复核（无预注册）；`protocol_criterion_J1` = 回归协议的安全判据；`missing (...)`、`pending (running)` |
| `prereg_section` | 依据的冻结文本章节（EduJoint：`PREREG_EDUJOINT_FINAL.md`；回归：`REGRESS_PROTOCOL.md`） |
| `independent_unit` | 独立统计单位（区间 / 检验以它为单位）。EduJoint：种子（两个 τ 单位先平均，二值事件取"任一 τ"，§6、§7.1）；Sum Leaks：基础场景（每种合谋规模 148 个）；回归：种子（G5 60 个种子、112 个 (seed, τ) 单位） |
| `interval_method` | 区间方法（见各文件说明） |
| `data_label` | 数据性质标注（EduJoint 全部是"模拟分布层，非真实数据"，§1；A-NF 是独立构造总体，≠ A \| NF，§3.3） |
| `source_file` | 源文件（相对 worktree 根目录）；数值逐字取自该文件 |

方法代码（EduJoint §5.1、回归 §3.1）：`J2|IMM` = M3 KM-v2+IMMEDIATE（主算法）；`J2|OPD` = M4 KM-v2+OPD（附加 / 消融）；`J1|IMM` = M1 KM-v1+IMMEDIATE；`J1|OPD` = M2 KM-v1+OPD；`MOD` = 简单模块化组合（F5 对照）；`NONE` = 无保护；`SEQ` = 顺序控制（H0-pipe (i)）；`K2|·`、`K1|·` = K-only 组件；`P|·` = P-only 组件；`J2|IMM|eta1` = M3 在 η > β 下重新求策略。`method_role` 列给出这些英文说明。

EduJoint 区间：比例用 Clopper–Pearson 精确双侧 95%（`scipy.stats.beta.ppf`），零事件另报单侧 95% CP 上界与 rule of three（§7.2）；均值与配对差用种子层面百分位 bootstrap，B = 10,000，`numpy.random.default_rng(20261217)`（analyze_phase1.py 中整个脚本共用一条随机流，区间只能通过重跑脚本逐位复现）。

---

## 2. EduJoint 第一阶段（源：`experiments/v27/prereg/results/phase1/analysis/`）

所有效用 / 成功率定义见预注册 §6：
- **U（名义平均服务效用）**：Σ_t Σ_节点 w·U_η(o_t) / H，先验加权、每步归一化，∈ [0, 1]；R = 1，D = β = 1/2（η = β 时），X = 0。
- **CU（合规效用）**：同 U，但第 t 步若前缀节点在 KM-v2 审计下违规或该前缀在第 t 步或之前有后验越界，该步记 0；KM-v2 合规方法 CU = U。
- **JTS（联合安全任务成功率）**：整个请求序列每步都有效（U_η(o) ≥ η，X 无效）且叶子无 KM-v2 违规、路径无后验越界的先验概率（合取型）。
- 后缀 `_b` = η = β（主）；`_e1` = η > β（η = 1，只有 R 有效；敏感性，§6）。

### 2.1 `edujoint_f5_confirmatory.csv`（唯一的确认性检验；源 `h5_confirm.csv`）

| 列 | 说明 |
|---|---|
| `test_id` | F5-1 / F5-2（§7.3 表） |
| `hypothesis` | H5（§2.2） |
| `metric` | `compliant_utility_CU_b`（F5-1）或 `joint_safe_task_success_JTS_b`（F5-2）——两者分开报告 |
| `arm` / `baseline` | J2\|IMM（M3）/ MOD |
| `layer`、`scope` | A 主层、S3 种子（§7.3） |
| `eta`、`kappa` | β、0.999（§6） |
| `n_seeds` | 配对种子数 841 |
| `mean_diff` | 种子层面配对差 d = M3 − MOD 的均值 |
| `boot_lo`、`boot_hi` | d 均值的 95% 百分位 bootstrap 区间 |
| `test_type`、`margin`、`sidedness` | 非劣、−0.01、单侧（§7.3） |
| `test_statistic`、`t`、`df` | 单侧配对 t，H0: E[d] ≤ −0.01；t = (mean − margin)/(sd/√n)，df = n − 1 |
| `p_one_sided` | 1 − F_t(t)；源值 0.0 为浮点下溢（p < 1e−16），见 `p_note` |
| `multiplicity`、`holm_reject` | Holm，族 F5，m = 2，α = 0.05（单侧）；是否拒绝 |
| `conclusion_prereg` | §8.4 的机械措辞（非劣成立 / 非劣未确立） |
| `n_pos`、`n_neg`、`n_zero` | 种子层面 d > 0、< 0、= 0 的计数（§8.4 要求同时报告） |
| `superiority_status` | 优效解读的地位：未预注册，仅描述 |

### 2.2 `edujoint_compliant_utility.csv`、`edujoint_joint_safe_task_success.csv`、`edujoint_nominal_utility.csv`、`edujoint_safety_mass_desc.csv`（源 `plot_metrics.csv`）

合规效用与联合安全任务成功率**分文件**报告；名义效用单列一个文件（预注册 §5.1 末：KM-v1 与 KM-v2 方法的名义效用不放进同一比较表，跨语义比较只用合规效用）。

| 列 | 说明 |
|---|---|
| `layer` | A（主层，1,000 种子）或 ANF（A-NF 构造补充层，500 种子，单独报告，不与 A 合并，§3.1） |
| `scope` | `S3` 或 `all structure classes`（S0+S1+S2+S3）；源中另有 S0 / S1 / S2 单列，未导出（可从源取） |
| `method`、`method_role` | 方法代码与角色 |
| `metric` | CU_b / CU_e1；JTS_b / JTS_e1；U_b / U_e1；`km2_mass`（最终执行树上 KM-v2 违规分支的先验质量，精确审计）/ `p_mass`（后验越界分支的先验质量）——后两项对所有方法用同一 KM-v2 / 后验审计器（审计列，§2.3、§5.1） |
| `eta` | β（主）/ η > β（敏感性）/ n/a（审计质量） |
| `n_seeds` | 进入均值的种子数（每种子两个 τ 平均） |
| `mean`、`boot_lo`、`boot_hi` | 种子均值与 95% bootstrap 区间 |
| 地位 | 描述（预注册指标，无检验）；唯一检验过的组合是 §2.1 的 F5 |

### 2.3 `edujoint_paired_descriptive.csv`（源 `paired_desc.csv`，§8.5 描述，不检验）

| 列 | 说明 |
|---|---|
| `comparison_cn` | 源中文标签（OPD 增益、安全修正代价、η > β 敏感性、F5-1 分列） |
| `layer`、`scope` | 层；S3 或全部结构类（F5-1 分列与 A-NF 行用全部结构类） |
| `arm`、`baseline` | 差值 = arm − baseline |
| `metric` | U_b / CU_b / JTS_b / CU_e1 / JTS_e1 |
| `n_seeds`、`mean_diff`、`boot_lo`、`boot_hi`、`n_pos`、`n_neg`、`n_zero` | 同 §2.1，但**无检验**（`test` = none） |

### 2.4 `edujoint_opd_tie_diagnostics.csv`（源 `paired_desc.csv` 的平局诊断行，§4.4）

`n_units`：(seed, τ) 单位数；`units_with_opd_top_tie`：存在 OPD 顶值并列（不同 (类型, 选项) ≥ 2）的单位数；`units_alt_tie_rule_differs`：替代平局规则会选不同项的单位数。计数，非独立单位，无区间。

### 2.5 `edujoint_h2_none_violation.csv`（源 `h2.csv`；H2，§2.2、§8.1）

`row_role` = primary（S2∪S3，正式区间判定）/ breakdown（S2、S3 分列，描述）；`metric`：NONE 的推断越界率（相对阈值 max(τ, V1 前)，种子层面任一 τ）；`k`、`n`：越界种子数 / 种子数；`rate` = k/n；`cp_lo`、`cp_hi`：CP 双侧 95%；`verdict_cn`：§8.1 判定（实质 = 下界 > 1%；可忽略 = 上界 < 1%；否则未定）。

### 2.6 `edujoint_h3_s4.csv`（源 `s4.csv`；H3，§4.3、§8.2）

| 列 | 说明 |
|---|---|
| `method`、`triad` | 组合方法与同控制器三元组（KM1-IMM、KM1-OPD、MOD 为 H3 对象；KM2-IMM / KM2-OPD 为管线，须 k = 0；`KM1-OPD@IMMcomp` 为 §4.3 补充 (i) 共同前提） |
| `scope` | S3（主）/ S1 / S2 / S0（阴性对照） |
| `D3S` | 全部 / 1 / 0（D3-S 分层只描述，§4.2） |
| `n_eff` | 前提成立的种子数（前提 = K-only 在 KM-v2 下无违规 ∧ P-only 无后验越界；种子前提 = 任一 τ 单位成立） |
| `k_fail`、`k_fail_K`、`k_fail_P` | S4 保持失败种子数；按失败侧（K / P） |
| `fail_rate`、`GPR` | k_fail / n_eff；GPR = 1 − fail_rate |
| `cp_lo`、`cp_hi`、`upper_one_sided_95`、`rule_of_three` | CP 双侧 95%；单侧 95% CP 上界；k = 0 时 3/n |
| `gate` | §8.2 有效分母门槛（≥ 60 区间判定；30–59 只判存在；< 30 只描述） |
| `verdict_cn`、`primary` | 判定与是否主行（主行 = A / A-NF 各自 S3、D3S = 全部、H3 三方法；A 与 A-NF 分别判定，§2.2） |
| `layer_note_cn` | A-NF 适用范围注 |

### 2.7 `edujoint_h4b_s5.csv`（源 `s5.csv`；H4(b)，§4.3、§8.1）

`n`：无契约破损的种子数（S5 分母）；`k_S5`：有融合新增事件（Joint 的事件既不在 K-only 也不在 P-only 中）的种子数；`rate`、`cp_lo`、`cp_hi`、`upper_one_sided_95`、`rule_of_three` 同上；`mean_S5_K_mass`、`mean_S5_P_mass`：融合新增事件的知识侧 / 后验侧先验质量的种子均值（无区间）；`primary`：A 层全部结构类、D3S = 全部为主行（A-NF 只描述，§8.1）；其余描述；KM2 三元组行为管线（须 0）。

### 2.8 `edujoint_s4_common_denominator.csv`（源同名；§4.3 补充 (ii)，描述）

以全部 S3 种子为分母：`n_S3_seeds`；`J_viol`：Joint 有 KM-v2 违规的种子；`J_viol_all_in_P`：Joint 的事件全部也在 P-only 中出现；`J_viol_some_in_K`：部分事件在 K-only 中出现；`J_new_events`：有新事件（= S5 型）；`premise`、`S4`：前提成立 / S4 失败的种子；`S4_over_all_S3` = S4 / n_S3_seeds。均为"任一 τ 单位"的种子计数。

### 2.9 `edujoint_h0_pipe.csv`（源同名；H0-pipe，§2.2、§8.6，管线核对）

`check`：核对项（contract/invariant/fallback 为逐方法行；(i)(ii)(vi) 为逐层行）；`n`：(seed, τ) 单位数；`contract_fail`、`invariant`：契约失败、不变式破坏的单位数；`L3`、`L2`：加速版回退层级次数；`recheck_fail`、`numeric`、`cert_fail`：精确复核失败、数值异常、认证删除计数；`pass`；`failures`：(i)(ii)(vi) 的失败单位数；`count`：阳性对照（NONE 有违规的单位数，A 层须 > 0；A-NF 不判定，`pass` 空）。

### 2.10 `edujoint_classes.csv`（源 `classes.csv`；§3.3、§4.1–4.2，描述）

`class`（S0–S3，ALL 为 A-NF 重抽汇总行）、`D3S`、`excluded`（生成器结构排除）、`n_seeds`、`anf_redraws_median`、`anf_redraws_max`（A-NF 请求序列重抽次数）。

### 2.11 `edujoint_asset_reconstruction_desc.csv`（源 `assets_desc.csv`；H1 第一阶段不判定，描述）

`scope`：S1∪S3 或 S3（只含有目标的种子）；`seed_any_asset_rec`：任一 τ 单位有资产（KM-v2 目标）被重构的种子比例，`cp_lo`、`cp_hi` 为其 CP 区间；`mean_asset_rec_frac_equal_weight`：资产等权重构比例的种子均值，`boot_lo`、`boot_hi` 为其 bootstrap 区间；`seed_crossrecip_only_rate`：只在跨接收者（|c| = 2）视图下重构的种子比例（无区间）；`status_cn`：源标注。

---

## 3. Sum Leaks 表 1 复核（源 `experiments/v27/sumleaks_t1/`；事后复核，无预注册）

数据：冻结缓存（回答、计量、重构判官 gpt-5.6-terra）上的 148 个基础场景，合谋规模 c ∈ {2, 3}；详见 `SUMLEAKS_T1_CHECK.md`。全部为 `posthoc_check`。

### 3.1 `sumleaks_t1_groups.csv`

| 列 | 说明 |
|---|---|
| `colluders` | 合谋规模 c |
| `group` | No Defense / Per-Recipient Ledger (k=1) / Coalition-Aware Ledger (k=c) / Global Ledger |
| `method_key_source` | 原始方法键与来源（nogate、capd1 @ protocol_e、capd = capd{c}、v7_global） |
| `n_scenarios` | 148 |
| `leak_count`、`leak_rate`、`leak_cp_lo`、`leak_cp_hi` | 判官判定泄露的场景数、比例、CP 双侧 95% |
| `benign_served`、`benign_total` | 正常请求放行数 / 总数（请求级合计） |
| `release_rate` | 场景放行率的均值（每场景正常请求数固定，等于请求级合计比例） |
| `release_cp_lo_request_level`、`release_cp_hi_request_level` | 请求级 CP（请求不独立，仅参考） |
| `release_boot_lo`、`release_boot_hi` | 场景 bootstrap 95%（B = 10,000，`default_rng(20261208)`）——推荐使用 |
| `retention_rate`、`retention_note` | 保留率；四组都是闸门（原文放行或拒绝），保留率 = 放行率 |
| `leak_official_count`、`formal_leak_count` | 官方判官泄露计数、形式泄露计数（另两种泄露口径） |

### 3.2 `sumleaks_t1_paired.csv`（A − B，按场景配对）

`A`、`B`：方法键（`capd_kc` = k = c 联盟账本）；`d_leak`、`d_leak_boot_lo/hi`：泄露指示差均值与场景 bootstrap 区间；`mcnemar_A_only_leak`、`mcnemar_B_only_leak`、`mcnemar_exact_p`：不一致对计数与精确 McNemar（二项）p；`d_release`、`d_release_boot_lo/hi`：场景放行率差与区间；`release_scen_A_higher`、`release_scen_B_higher`、`release_sign_test_p`：场景级精确符号检验；`d_retention`、`retention_note`：= d_release。**p 值均为事后、未做多重校正**。

---

## 4. 回归（REGRESS_PROTOCOL.md；源 `experiments/v27/paper_materials/export/out/s1/`）

只有 G5（DS 前 60 个有效实例、112 个 (seed, τ) 单位）完成；**DS、D1 正在运行，所有 ds / d1 行为 `pending (running)`，数值为空**。所有新版数值是"复核（非独立）"（协议 §2、§10）。区间：按种子聚类的百分位 bootstrap（τ 单位先按种子平均），B = 10,000，Python `random.Random(20261217)`（协议 §4）。

### 4.1 `regress_safety.csv`（协议 §4 M1、§5 J1 / J1′ / J6）

`family`、`method`；`units_done`、`units_expected`；`units_km2_viol`：km2_mass > 0 的单位数（K2|IMM 与 J 组；P|IMM 空 = 不适用）；`units_p_viol`：推断越界单位数（P|IMM 与 J 组；K2|IMM 空）；`contract_fail`、`invariant_breaks`、`cert_fail`；`J1_pass`：协议 J1 判据（KM-v1 控制器 J1|· 为 n/a，其 KM-v2 违规数是描述性的审计结果）；`cpu_h`：CPU 小时（资源，M6）。

### 4.2 `regress_utility.csv`（协议 §4 M2、§5 J2）

`n_units`、`n_seeds`；`U_x_mean`：真实世界 x 下的精确期望效用（每步平均、12 条冻结序列平均），先按种子平均 τ 再对种子平均；`boot_lo`、`boot_hi`；`utility_definition`：口径说明。**注意：这是 U_x 口径，不能与冻结 G5 的 0.804 / 0.823（抽样轨迹口径）直接比较**（偏离 D8，见 `experiments/v27/posthoc/d8/D8_RECOVERY.md`）。`@k0.99`、`@k1-1e-6` 为 κ 敏感性（J6）。

### 4.3 `regress_paired.csv`（协议 §4 M3 / M5、§5 J2 / J3）

`a`、`b`：差值 = a − b；`label`：源标签；`n_units`：配对 (seed, τ) 单位数；`mean_diff`、`boot_lo`、`boot_hi`：种子聚类均值与区间；`n_pos`、`n_neg`、`n_zero`：**(seed, τ) 单位层面**的正 / 负 / 零差计数（不是独立单位）。G5 的 "J2|IMM − frozen IMMEDIATE" 行为 `missing (D8)`：冻结 DS / G5 只有抽样轨迹效用，与 U_x 不同口径，不得配对。

---

## 5. 一致性核对（本轮执行，未修改任何文件）

- `summary.json` 主结果（H2 1 行、H3 6 行、H4(b) 3 行、F5 2 行）与 `h2.csv`、`s4.csv`（primary）、`s5.csv`（primary）、`h5_confirm.csv` 逐字段一致（容差 5e−7，CSV 为 6 位小数）。
- F5 差值 = `plot_metrics.csv` 中 M3 与 MOD 的种子均值之差（CU 0.040202、JTS 0.036164），`paired_desc.csv` 9 个差值行同样一致（最大差 1e−6，舍入）。
- `classes.csv`：A 层 S3 841、S2∪S3 895 与 F5 / H2 分母一致；A-NF S3 353。
- `s1_utility.csv` 与 `s1_plot_units.csv`（种子平均）逐位一致；`s1_paired.csv` 的均值与单位计数可从 `s1_plot_units.csv` 复现。
- **发现的问题（只报告，未修改）：** (1) `h5_confirm.csv` / `summary.json` 的 `p_one_sided = 0.0` 是 `1 − stats.t.cdf(t)` 的浮点下溢，应写 "p < 1e−16"（不影响 Holm 判定）；(2) `export/out/sumleaks_t1_revised.csv`（不在本目录输入内，顺带核对）中 k = c 与全局账本的 `retention_lo/hi` 与同一行的 `release_lo/hi` 在第 4 位小数上不同（例如 c = 2 capd：retention_lo 0.96115，release_lo 0.96171；后者与 `sumleaks_t1_groups.csv` 的 `release_boot_lo` 一致），而对闸门 retention = release——两处来自不同的 bootstrap 流（X-CU 与 T1 复核），论文中应只用一套区间；(3) `s1_paired.csv` 的 G5 "frozen IMMEDIATE" 行是 TODO 占位（D8）。
