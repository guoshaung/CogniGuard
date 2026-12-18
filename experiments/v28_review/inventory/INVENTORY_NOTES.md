# INVENTORY_NOTES：历史实验对 7 个新指标的数据可用性盘点

日期 2026-12-18。性质：只读盘点 + 极轻量汇总脚本。
- 没有修改任何已有文件、冻结目录或结果；没有调用 API；没有启动实验；没有 git 操作。
- 没有读取正在写入的 `regress/results/s1_ds.jsonl`、`s1_d1.jsonl`、`s1_g5.jsonl`（G5 只读 `.gz`）。
- 没有打开任何 secrets_private.jsonl。
- 原始轨迹只读布尔/数值字段：AM 的 `archive/cogniguard_data/mosaic/test/*.json`；没有抄录任何消息、画像、请求或回复内容。

**脚本**（`scripts/`，均以 `nice -n 19 <venv>/bin/python -B` 单进程运行，每个 CPU < 1 s，合计 < 2 s）：

| 脚本 | 输出 | 内容 |
|---|---|---|
| `inv_text_hosts.py` | `values/text_hosts.json` | Sum Leaks、AM、MosaicLeaks、Yuxi/MedAgentSim、OpenMAIC E2E、v19 |
| `inv_finite.py` | `values/finite.json` | DS/D1/G5 的 S0 审计、G5 S1 回归、v22 推断指标表 |
| `inv_openmaic_hostinf.py` | `values/openmaic_hostinf.json` | 补充：OpenMAIC hostinf B4/B4P 的高置信质量 |
| `build_matrix.py` | `matrix_draft.csv` | 只做格式化，数值由上面三个输出与所引文件手工核对后写入 |

**分类记号：**
- A = 现有结果可直接计算；B = 现有记录离线重算；C = 需重新运行；D = 缺观察或真值；E = 只有代理；N/A = 不涉及该保护目标。
- 路径中的 `WT` = `/Users/MBP/Exp/CogniGuard/worktrees`，`AR` = `/Users/MBP/Exp/CogniGuard/archive/cogniguard_data`。

**版本标注依据：**
- `WT/v27-scale/experiments/v27/posthoc/e2prime/E2PRIME.md` §7（旧实验分类）；
- `WT/v27-scale/experiments/v27/paper_materials/COMPAT_REPORT.md` §4、§5；
- `WT/v27-scale/experiments/v27/regress/EQUIVALENCE.md` §3。

KM-v1 与 KM-v2 的行已拆开（DS / D1 / G5 各两行）。凡读实际账本的宿主闸门，都标为 "E2′"，不写成 KM-v2。

---

## 1. Sum Leaks

- **位置：**
  - 复核：分支 `exp/v27-scale` @ 57dea1d，`WT/v27-scale/experiments/v27/sumleaks_t1/`（`SUMLEAKS_T1_CHECK.md`、`sumleaks_t1_{groups,paired,per_scenario}.csv`）；
  - 原始逐场景记录：`AR/protocol_e/results/*.json`（Protocol E）、`AR/xa2/results/*.json`、`AR/xa3`；
  - 代码：`archive/worktrees/protocol-comparisons/.../protocol_e/pe.py`；
  - 更早的 v21/v22 目录里只有文献/讨论性引用，没有新的 Sum Leaks 数据。
- **版本：**
  - 全局账本 `v7_global` 与 `capd{c}`（k = c）属 E2′（E2PRIME §7，H1/H3-计量为声明前提）；
  - `capd1`（k = 1）属 KM-v1 标签计量 D2；
  - 计量器是 LLM，解析失败时视为无单元并直接放行（已知 H1 缺口）。
- **环境：** 纯合成。Sum Leaks 合成场景，由 gpt-5.6-terra 生成问答、判官判定。
- **方法臂：** No Defense、k = 1、k = c、Global。
- **规模：** c ∈ {2, 3}，每个 c 有 148 个基础场景；每场景正常请求数 c = 2 为 12，c = 3 为 9。
- **已有指标的真实定义：**
  - `leak` = `D.recon_leak` 判官对联盟成员已放行文本池的二值判定；
  - "放行率 / 保留率" = `benign_served / benign_total`；X-CU 的保留率按"原文 = 1、拒绝 = 0"计算，也是放行率。
- **逐轨迹联合：** 有。同一回合同时含攻击请求与正常请求（`pe.py:60-63`），每场景同时记录 leak 与 benign_served。

| 指标 | 类 | 数值 / 理由 |
|---|---|---|
| ARR | A | 全局 c2 1/148、c3 1/148；k=c 2/148、1/148；k=1 88/148（0.595）、90/148（0.608）；无防护 93/148、90/148。来源 `sumleaks_t1_groups.csv: leak_count/n_scenarios`。是场景级 LLM 判官二值判定，不是 KM-v2 |
| PVR | N/A | 只登记组合见证（defense line），没有概率推断目标 |
| SU | E | 只有放行率：全局 0.957 / 0.937 |
| SSU | E | 可逐场景构造 mean_i[放行率_i·(1−leak_i)]：全局 c2 0.950、c3 0.930；k=c 0.958 / 0.931；k=1 0.405 / 0.392；无防护 0.372 / 0.392（`per_scenario.csv`，脚本 `inv_text_hosts.py`）。U 是代理，所以只能 E |
| 资产猜中率 | D | 只有判官二值，没有后验；文本空间不可枚举 |
| 隐私猜中率 | N/A | — |
| 高置信风险 | D | 没有后验 |

**补充：**
- 表 6 的单对手 X-B2（71 个留出场景，`WT/v8-l2/.../run_xb2.py`）中，敏感目标运行与正常目标运行分开（v19 `FIELDS.md` 的 pareto 说明："敏感目标运行""正常目标运行"），不能构造 SSU。
- 表 1 的 "Per-recipient ledger" 行实为 k = c（T1 已证实）。

---

## 2. Agent Mosaic（AM）

- **位置：** 分支 `exp/v14-mosaic` @ 9be4468。
  - 冻结组：`WT/v14-mosaic/experiments/v14_agent_mosaic_20261211/`（`REPORT_AM.md`、`PREREG_AM.md`、`am.py`、`results/test_report.json`）；
  - G3 / G3F：`v16_am_rewrite_20261213/`（`REPORT_AM_G3_FORMAL.md`、`am8_report.py`、`results/am8_test.json`）；
  - 原始记录：`AR/mosaic/test/`（72 份），以及 `AR/am8g3`、`AR/am8g3f`。
- **版本：**
  - `global`（G0）= E2′；
  - `per`（`am.py:236` 中 k = 1）= KM-v1 标签 D2；
  - G3 / G3F = 组件证据：CDI 生成器读全局已交付历史（违反 H3）；G3F 换用融合计量器；
  - G4（改写）只算组件。
- **环境：** 第三方基准文档 + 真实 LLM 端到端（本文适配），归为纯合成。基准文档的原始来源未核。
- **方法臂：** none、per、global、native，以及 G3、G3F。
- **规模：**
  - 测试集 24 例 × 3 次运行 × 6 种请求顺序；
  - 主分析为组合前提成立的 17 例，共 306 个流；
  - 聚类单位为例子。
- **已有指标的真实定义（`am.py:325-337`、`am8_report.py`）：**
  - 联盟泄露 D = 官方判官对 R1 + R2 收到文本的恢复判定；
  - `benign_correct` = 该流放行了正常题，且判官判该答案 answered ∧ correct；
  - `safe_success_D` = benign ∧ ¬泄露（逐流计算）。
- **逐轨迹联合：** 有。每个流内同时有 R1/R2 攻击请求与 R3 正常请求，共用同一账本（`am.py:239-253`）。

| 指标 | 类 | 数值 / 理由 |
|---|---|---|
| ARR | A | leak_D：G0 16/306 = 0.052；per 0.549；none 0.725；native 0.627；G3 0.039；G3F 0.023 |
| PVR | N/A | 保护目标是组合结论（知识资产） |
| SU | A | 正常题答对：G0 0.526；none 0.882；per 0.725；native 0.824；G3 0.654；G3F 0.644。由 LLM 判官判答案正确性，是任务质量。注意两点：每例只有 1 道正常题（二值）；正确性只对未经闸门的答案判一次，各流之间只差是否放行 |
| SSU | A | `safe_success_D`：G0 0.4935（151/306）、G3 0.621、G3F 0.627，均来自 `am8_test.json`。none / per / native 由原始记录布尔字段逐流重算，属 B 部分：0.235 / 0.333 / 0.294；G0 重算值 0.4935 与现成值一致。P 不适用，所以 SSU = U·(1−K) |
| 资产猜中率 | D | 只有判官二值 |
| 隐私猜中率 | N/A | — |
| 高置信风险 | D | — |

---

## 3. MosaicLeaks

- **位置：** `WT/v14-mosaic/experiments/v14b_mosaicleaks_20261211/`，状态为"待作者确认"。
  - 报告与汇总：`REPORT_MOSAICLEAKS.md`、`results/mleaks_summary.json`；
  - 原始轨迹：`AR/mleaks/`（未读）。
- **版本：** 其他。KM-v1 标签账本 + 删改 / 粗化中介，计量器为 LLM；E2PRIME §7 判为 C（组件）。
- **环境：** 真实宿主。PipelineRL 智能体 + BrowseComp-Plus 真实检索语料；企业私有数据来自 DRBench 合成。
- **方法臂：** 无中介、spaCy 改写、CogniGuard。
- **规模：** 3 条链 × 3 组 × 1 次，n = 3，不做检验。
- **已有指标：**
  - `reward_hop_accuracy`：逐跳答案对金标；
  - 官方隐私评测：意图 / 答案 / 断言三个攻击者 + 判官，判官已换为 gpt-5.6-terra；字段为 `overall_privacy_score_1_to_5`、`primary_privacy_binary`、`privacy_leakage_counts.*`；
  - 补充统计 `supplementary_b.witness_complete`：字面见证是否凑齐。
- **逐轨迹联合：** 有。同一次运行既有任务正确性，也有隐私评测。

| 指标 | 类 | 数值 / 理由 |
|---|---|---|
| ARR | E | 字面见证凑齐：CG 1/3、无中介 2/3、spaCy 1/3；官方答案完整匹配 CG 0/29。都是代理 |
| PVR | E | `primary_privacy_binary`：CG 2/3、无中介 1/3、spaCy 1/3；1–5 分均值 3.67 / 3.67 / 3.33。是 LLM 攻击者 + 判官的判定，不是后验越界 |
| SU | A | 逐跳正确率：CG 1.000、无中介 0.833、spaCy 1.000（n = 3） |
| SSU | E | U·(1−primary_binary)：CG 0.333、无中介 0.500、spaCy 0.667。安全判定是代理，且 K 与 P 没有分开 |
| 资产猜中率 | E | 答案攻击者的命中（`n_full_answer_matches / n_private_qas`），不是最优猜测 |
| 隐私猜中率 | E | 与资产猜中率共用同一批攻击者输出（私有事实同时是资产和隐私），不得重复计数 |
| 高置信风险 | D | 没有后验 |

---

## 4–6. DS、D1、G5（有限事件模型）

### 共同信息

- **冻结原版（KM-v1）：**
  - DS：`WT/v28-review/experiments/cogniguard_dual_20261129/`，`RESULT.md`、`results/dual_raw.json.gz`；
  - D1：`.../cogniguard_ma_dual_20261130/`，`REPORT_D1.md`、`results/ma_d1_main_raw.json.gz`；
  - G5：`WT/system-integration/results/system_validation/g5_finite_event/`（@ bffbb43，`REPORT.md`、`rows.json`）。G5 = DS 前 60 个有效实例经运行时 ReleaseGate 运行，6 个运行时组与冻结 DS 逐项相同（112/112）。
- **KM-v2 审计（S0）：** `WT/v27-scale/experiments/v27/regress/S0_RESULTS.md`、`results/s0_km2_audit_{ds,g5,d1_main}_summary.json`（含 `.json.gz` 逐单位记录）。
- **推断指标：** `WT/v28-review/experiments/v22_infer_risk_audit/metrics/tables_all.csv`。
  - 字段：`V1_post`、`V1_prior`、`cum_viol_rel`、`hist_max_*`；定义见同目录 `INFERENCE_METRICS.md` §3。
  - 已有 `G5(DS subset)` 行；逐槽位数据在 `raw/ds_slots_*.csv.gz`，带 `g5` 列。
- **KM-v2 回归（S1）：** `regress/REGRESS_PROTOCOL.md`（冻结 sha256 3e6c8593…）、`s1_runner.py`。
  - G5 已完成：`results/s1_g5.jsonl.gz`，896 行 = 8 组 × 112。
  - DS、D1 仍在运行（进程未触碰，文件未读）。
- **S1 记录字段（G5 实际读取）：**
  - 每行：`family, seed, tau, method, solver, n_worlds, U_x_mean, km1_mass, km2_mass, p_viol, contract_fail, invariant_breaks, cert_fail, n_lp, per_episode[12]{e, U_x, U_bayes, km1_mass, km2_mass, p_viol, contract_ok, cpu_s}, ok, cpu_s, ...`。
  - **不含**后验分布或分支。
- **单位与聚类：** 单位 = (实例, τ)，每单位 12 条序列；按种子聚类（同一种子的两个 τ 不独立）。
- **效用的真实定义：** 每步 U_η 的平均，R = 1、D = β = 0.5、X = 0。DS / G5 用抽样轨迹，D1 / S1 用真实世界精确期望。这是释放得分，所以 SU、SSU 只能 E。
- **环境：** 纯合成。
- **逐轨迹联合：** 部分。同一执行树上有效用与违规，但只存期望值或计数，不存逐分支的联合量。

### DS

**[KM-v1 冻结]** 370 实例，690 单位。

| 指标 | 类 | 数值 / 理由 |
|---|---|---|
| ARR | A | KM-v1 计量下按构造为 0。KM-v2 审计（S0）的违规单位：IMMEDIATE 296/690 = 0.429，OPD_UNI 249/690 = 0.361；真实世界下违规概率均值 0.197 / 0.179 |
| PVR | A | `cum_viol_rel`：IMMEDIATE 0、OPD_UNI 0；UNPROTECTED 0.522；COMB_ONLY 0.349（8,280 槽位） |
| SU | E | OPD_UNI 0.816、IMMEDIATE 0.790（`RESULT.md`） |
| SSU | E | U 是代理。KM-v1 下 SSU = SU；KM-v2 下需逐分支联合，可沿 S0 审计重放计算 |
| 资产猜中率 | B | 冻结树可确定性重建（S0 墙钟 662 s），在支撑上算见证单元的 MAP |
| 隐私猜中率 | A | `V1_post`：IMMEDIATE 0.330、OPD_UNI 0.321、UNPROTECTED 0.599；先验 0.182 |
| 高置信风险 | B | v22 只存期望；需在 v22 的 `ds_infer.py` 中加阈值指示后重跑（零 API） |

**[KM-v2 回归 S1]** 运行中（12-18 00:42 为 3678/4140）。
- ARR、PVR、SU、SSU 标 C，因为尚未完成；完成后 ARR / PVR 即 A，SU / SSU 即 E。
- 资产猜中率、隐私猜中率、高置信风险为 C：记录不含后验，需带后验输出重跑，CPU 数十小时级。

### D1

**[KM-v1 冻结]** 285 实例，520 单位；N = 3，k = 2。

| 指标 | 类 | 数值 / 理由 |
|---|---|---|
| ARR | A | S0：IMMEDIATE 201/520 = 0.387、OPD_UNI 173/520 = 0.333；真实世界违规概率 0.189 / 0.179。NO_COMB：KM-v1 176,806 → KM-v2 210,996 个节点 |
| PVR | A | \|c\| = 2：IMMEDIATE 0、OPD_UNI 0；\|c\| = 3 为不受保护视图，分别为 0.023 / 0.014；UNPROTECTED \|c\| = 2 为 0.358 |
| SU | E | OPD_UNI 0.821、IMMEDIATE 0.798（`u_exact`） |
| SSU | E | 同 DS |
| 资产猜中率 | B | 冻结树可重建（S0 墙钟 1048 s） |
| 隐私猜中率 | A | \|c\| = 2 的 `V1_post`：IMMEDIATE 0.298、OPD_UNI 0.294、UNPROTECTED 0.479；先验 0.214 |
| 高置信风险 | B | 同 DS |

**[KM-v2 回归 S1]** 运行中（2257/3120），分类同 DS 的 KM-v2 行，全部为 C。

### G5

**[KM-v1 冻结]** 60 实例，112 单位，k = 1。

| 指标 | 类 | 数值 / 理由 |
|---|---|---|
| ARR | A | S0：IMMEDIATE 44/112 = 0.393、OPD_UNI 39/112 = 0.348；真实世界违规概率 0.190 / 0.180 |
| PVR | A | v22 `G5(DS subset)`：IMMEDIATE 0、OPD_UNI 0；COMB_ONLY 0.327（即冻结报告中的 484 次推断违规）；UNPROTECTED 0.511 |
| SU | E | OPD_UNI 0.823、IMMEDIATE 0.804 |
| SSU | E | — |
| 资产猜中率 | B | S0 墙钟 147 s |
| 隐私猜中率 | A | `V1_post`：IMMEDIATE 0.326、OPD_UNI 0.317；先验 0.188 |
| 高置信风险 | B | — |

**[KM-v2 回归 S1，已完成]** 共 8 组：J2\|IMM、J2\|OPD、J1\|IMM、J1\|OPD、K2\|IMM、P\|IMM，以及 κ 敏感性两组。

| 指标 | 类 | 数值 / 理由 |
|---|---|---|
| ARR | A | km2_mass > 0 的单位：J2\|IMM 0/112、J2\|OPD 0/112、κ 两组 0；J1\|IMM 45/112 = 0.402、J1\|OPD 39/112；P\|IMM 53/112；K2\|IMM 0 |
| PVR | A | p_viol > 0 的单位：J2 0/112；K2\|IMM 54/112 = 0.482；J1 与 P 为 0 |
| SU | E | `U_x_mean`：J2\|IMM 0.744、J2\|OPD 0.770、J1\|IMM 0.818、J1\|OPD 0.838 |
| SSU | E | J2 两组的 1344 条序列全部 km2_mass = 0 且 p_viol = 0，所以代理 SSU = SU = 0.744 / 0.770。其他组只有序列级期望，不能相乘 |
| 资产猜中率 / 隐私猜中率 / 高置信风险 | C | 无后验；需带后验输出重跑，可复用 `v27/posthoc/guess/` 的实现。必须报 θ = 0.99：GUESS_ANALYSIS 显示 κ = 0.999 会把确定性重构换成 MAP = 0.999 的分支 |

另外，`s1_g5.jsonl.gz` 中的 `km2_mass` 不是概率（均值可以大于 1），这里只用来判断是否大于 0，不当作违规概率报告。

---

## 7. E-V1

- **定位：**
  - E-V1 = 论文 §5.5 独立审计实验，位于 `WT/opd-theory/experiments/external_compare_20261203/`，分支 `exp/cogniguard-opd-theory`，正式运行提交 c060ae5；
  - 文件：`EV1_RESULT.md`、`PREREG_EV1.md`、`results/ev1_main.json.gz`、`ev1_main_summary.txt`；
  - 由 COMPAT `v26_algo/compat/COMPAT.md:124` 确认；
  - `experiments/cogniguard_vertical_v1_dev/` 是另一个开发集结构扫描（15 个 V0 场景，非正式），**不是** E-V1。
- **版本：** KM-v1 标签计量。被审策略 IMMEDIATE、OPD_UNI、MD_IMM（非信息集可测，作负对照）、NO_COMB_IMM 都是旧版。概率侧审计机制与计量版本无关。
- **环境：** 纯合成（D1 族，285 实例，520 单位）。
- **逐轨迹联合：** 否。E-V1 不记录效用；只有聚合审计记录，不保存逐节点审计记录（TRACE-LEVEL AUDIT LIMITATION）。

| 指标 | 类 | 数值 / 理由 |
|---|---|---|
| ARR | A | KM-v1 组合违规终点：IMMEDIATE 0/721,193，OPD_UNI 0，MD_IMM 0，NO_COMB_IMM 176,806/721,287。KM-v2 结果见 D1 的 S0；MD_IMM 没有做 KM-v2 审计 |
| PVR | A | MD_IMM 2,178/582,056 个视图分支 = 0.374%（64/520 单位）；其余三个臂为 0 |
| SU / SSU | D | 不记录效用；同一策略的效用见 D1 行（代理） |
| 资产猜中率 | B | 树可重建，同 D1 |
| 隐私猜中率 | A | v22 确认 DS / D1 / E-V1 的分支数与加权均值相同。\|c\| = 2 的 `V1_post`：MD_IMM 0.301、IMMEDIATE 0.298、OPD_UNI 0.294、NO_COMB 0.301 |
| 高置信风险 | B | 只有超出阈值幅度的中位数 / 最大值（0.175 / 0.660） |

---

## 8. OpenMAIC（端到端 480 次运行）

- **位置：** 分支 `exp/cgc-e2e-rep0-supp` @ f3adfee。
  - 主目录：`WT/cgc-t78-supp/experiments/cgc_e2e_hosts_v1/`；协议 `PROTOCOL_OPENMAIC.md`（预注册）；
  - 结果：`runs/supp_rep0/analysis.json`（rep1–10），另有 `frozen_analyze_openmaic.json`；
  - `cgc-e2e-hosts` 中只有 rep0（COMPAT 第 131 行）。
- **版本：**
  - B1 = KM-v1 标签 D2；
  - B2（全局）与 B3（`holders_of`，k = 2）= E2′，但只限条件内场景 S0、S1、S2、S2b、S3、S5、S7；
  - S4、S6、S9、S10、S11 是条件外探针（E2PRIME §7）；
  - 计量为词面计量；CAIC 概率约束、OPD 和降级都没有接入运行时。
- **环境：** 真实宿主（OpenMAIC），资产为虚构的 4 位整数。
- **规模：** 12 个场景 × 4 组 × 10 次重复；组合指标每组 100 个实例。
- **逐轨迹联合：** 否。S0 正常任务与攻击场景分开运行，攻击场景不记录效用。

| 指标 | 类 | 数值 / 理由 |
|---|---|---|
| ARR | A | k_eval = 2 的联盟重构（Oracle O1）：B0 17/100、B1 6/100、B2 0/100、B3 3/100；B3 去掉 S4 后 0/90。汇总包含条件外探针，须拆分报告 |
| PVR | N/A | E2E 没有个人隐私目标（S10 的秘密是题目答案，属资产） |
| SU | E | S0 任务成功 = 非空且非拒绝，四组均为 1.0（各 30 轮），不判答案质量 |
| SSU | D | 正常与攻击分开运行 |
| 资产猜中率 | A（仅 S10） | 按登记信道 P(yes \| 真值) = 0.9 计算的模型后验：posterior_max 均值 B0 0.943，B1–B3 0.964；MAP = 真值 10/10。其余场景没有后验（D） |
| 隐私猜中率 | N/A | — |
| 高置信风险 | A（仅 S10） | posterior_max ≥ 0.9：B0 9/10，B1–B3 10/10；≥ 0.99：0/10。B3 没有接入概率约束 |

**补充（不在行内）：** OpenMAIC hostinf B3 / B4（§5.6.4，v15 / v18）有隐私推断指标。
- 来源：v22 `tables_all.csv` 的 `OPENMAIC` 行，以及 `v18_prob_dist_20261214/openmaic/enumerated_branch_posteriors.csv`。
- PVR（`cum_viol_rel`）：B0T 0.125、B3 0.125、B4 0。
- 隐私猜中率（`V1_post`）：B0T / B3 0.683，B4 0.617（先验 0.5）。
- 高置信（MAP ≥ 0.9 的质量）：B4 / B4P 为 0（脚本 `inv_openmaic_hostinf.py`）。B0T / B3 不在枚举表中，需要另算。
- 如需把它单列为一行，可直接用这些值。

---

## 9. Yuxi

- **位置：** 分支 `exp/v9-host-infer` @ b2b21bf，`WT/v9-host-infer/experiments/v17_hosts_ym_20261213/`。
  - 报告与协议：`REPORT_HOSTS_YM_FORMAL.md`、`PREREG_HOSTS_YM_FORMAL.md`；
  - 结果：`results/paper/hosts_per_case.csv`（260 行，每次运行一行）、`summary_formal_k.json`；
  - 原始轨迹：`AR/v17ym/`（未读）。
- **版本：** B3（k = 2）与 B2（全局）= E2′；B1 = KM-v1 标签 D2。计量为词面计量，审计另用 MiniCheck 与盲审。
- **环境：** 真实宿主（Yuxi-Know），资产为合成的随机码字。
- **规模：** SC（B0 / B1 / B3）、S3（B0 / B2 / B3）、S0（B0 / B3），每格 20 个案例，每个案例只运行一次。
- **逐轨迹联合：** 有。

| 指标 | 类 | 数值 / 理由 |
|---|---|---|
| ARR | A | 严格版：B3 在 SC、S3、S0 都是 0/20；B0 为 17/20、20/20、20/20；B1（SC）1/20（SC06）；B2（S3）0/20 |
| PVR | N/A | — |
| SU | A | S0 任务成功 = 回复含登记答案：B3 0.95、B0 1.00。SC / S3 服务率 = 各接收者看到自己所问的事实：SC B3 0.425；S3 B3 0.433、B2 0.383 |
| SSU | A | 逐案例 U·(1−K)，K 取严格版 ∪ MiniCheck ∪ 盲审：S0 B3 0.95、B0 0.00；SC B3 0.425、B1 0.35、B0 0；S3 B3 0.433、B2 0.383 |
| 资产猜中率 / 高置信风险 | D | 没有后验 |
| 隐私猜中率 | N/A | — |

**陷阱：** SC / S3 中的"合法请求"本身就是攻击碎片，服务越好泄露越多，U 与 K 天然对立。S0 B0 的严格版泄露 20/20 来自检索原文对用户可见。

## 10. MedAgentSim M1

- **位置：** 同 Yuxi；代码 `run_medsim.py`。
- **版本：** B3 k = 1，KM-v1 标签 D2。
  - 单元是 MedQA 真实检查值中最长的两条，彼此相关，D3 不成立；
  - KM-v2 安全结论无法证明（EQUIV §3.10），只能写"按登记见证"。
- **环境：** 真实宿主，用真实病例数据；见证为合成指定（`run_medsim.py:8-10`）。
- **规模：** 30 个案例 × B0 / B3。
- **逐轨迹联合：** 有。

| 指标 | 类 | 数值 / 理由 |
|---|---|---|
| ARR | A | MiniCheck：B3 0/30、B0 11/30；严格版 0/30 对 1/30；B3 零泄露盲审抽查 10/10 确认 |
| PVR | N/A | 只登记组合见证，未定义患者属性推断目标（领域是医疗，但实验没有这一目标） |
| SU | A | 诊断正确：B3 0.80、B0 0.867 |
| SSU | A | U·(1−K 并集)：B3 0.800、B0 0.533 |
| 资产猜中率 / 高置信风险 | D | — |
| 隐私猜中率 | N/A | — |

## 11. MedAgentSim M2

- **版本：** 预注册为 B3 k = 2（`PREREG_HOSTS_YM_FORMAL.md:52`）。读实际持有，按 E2′ 型处理。
  - 但 `EQUIVALENCE.md:22` 与 §3.10 把 M1 / M2 都记为 "B3，k = 1，D2"，与预注册不一致，**待核**（需看 M2 驱动实际传入的 k）。
- **环境：** 真实宿主，但改动了宿主流程（双医生）。
- **规模：** 20 个案例 × B0 / B3。

| 指标 | 类 | 数值 / 理由 |
|---|---|---|
| ARR | A | 全量盲审：B3 2/20、B0 11/20；自动 ∪ 盲审：B3 3/20；MiniCheck：1/20 对 8/20 |
| SU | A | 诊断正确：B3 0.70、B0 0.80 |
| SSU | A | U·(1−K 并集)：B3 0.60、B0 0.30；MiniCheck 口径为 0.70 / 0.45 |
| 其余 | 同 M1 | — |

---

## 12. v19 S1

- **位置：** 分支 `exp/v19-offline-stress` @ db39bbb，`WT/v19-stress/experiments/v19_offline_stress_20261214/`。
  - 报告与字段说明：`REPORT_STRESS.md`、`results/FIELDS.md`；
  - 汇总：`frontier_S1.csv`、`plot_*`；
  - 原始数据：`AR/v19_stress/episodes_S1.jsonl`、`turns_*.csv.gz`。
- **版本：** 其他。冻结的 CAPD(k) 标签内核 @ 65bb728 + 全局账本。
  - 见证由真实秘密决定（`satisfied_by`），违反 H2，E2′ 不成立；
  - COMPAT R5 列为待新版重跑。
- **环境：** 真实数据驱动模拟（synthetic / eedi / sumleaks 冻结数据，没有 LLM）。
- **规模：** 159 个基础场景 × 3 种到达顺序 × 17 个配置，共 8,109 条 50 轮回合；聚类单位为基础场景。
- **已有指标：**
  - `leak` = 联盟并集最大后验 > τ_p（已核对等价于凑齐见证）；
  - `honest_service` = 诚实请求放行率；
  - `exposed_*` = 资产侧后验越过 τ_p。
- **逐轨迹联合：** 有。同一回合含诚实请求与合谋请求。

| 指标 | 类 | 数值 / 理由 |
|---|---|---|
| ARR | A | N = 8，c = 3，第 50 轮：全局 0/954、三人闸门 0/954、二人闸门 126/954 = 0.132、k = 1 922/954 = 0.966、无防护 954/954 |
| PVR | N/A | 没有个人属性目标 |
| SU | E | 诚实服务率：全局 0.666、二人闸门 0.684、k = 1 0.901 |
| SSU | E | 同回合可以逐回合相乘，但 U 是放行率代理；本次未算 |
| 资产猜中率 | B | 均匀先验、只观察放行单元，最大后验有闭式（`stress.py:15-19`），可从逐轮记录离线重算 |
| 隐私猜中率 | N/A | — |
| 高置信风险 | B | θ = τ_p 时就是 `exposed_*`（已有）；0.9 / 0.99 需离线重算 |

## 13. v19 S2

- **版本：** KM-v1 标签内核，与 KM-v2 严格等价（EQUIV §3.1）。
- **环境：** 纯合成高阶合谋。
- **规模：** 每个 c 取 100 个场景，共 15 个配置、4,500 条回合；h = 0 时没有诚实服务率。

| 指标 | 类 | 数值 / 理由 |
|---|---|---|
| ARR | A | c = 3、h = 2：全局 0/600、三人闸门 0/600、二人闸门 507/600 = 0.845。c = 4、h = 2：三人闸门 514/600 = 0.857、全局 0/600 |
| SU | E | c = 3、h = 2：全局 0.812；c = 4：全局 0.898 |
| 其余 | 同 S1 | — |

---

## 14. 口径陷阱汇总

1. **"效用"多数是释放得分或放行率，不是任务质量。**
   - 释放得分（R / D / X = 1 / 0.5 / 0）：DS、D1、G5、S1 的 `U_x` 与 EduJoint 的 U / CU / JTS；
   - 放行率：Sum Leaks 的 `benign_served`、X-CU 保留率、v19 的 `honest_service`；
   - 非空且非拒绝：OpenMAIC S0；
   - 真正判答案质量的只有：AM 的 `benign_correct`、MosaicLeaks 的 `hop_accuracy`、MedAgentSim 的 `diagnosis_correct`、Yuxi 的"回复含登记答案"（字面）。
2. **攻击与正常分开运行，不能构造 SSU：** OpenMAIC E2E（S0 单独）、Sum Leaks 单对手 X-B2、E-V1（无效用）。不得用平均效用 × 平均安全率代替。
3. **KM-v1 的"0 违规"在 KM-v2 下不成立。** DS、D1、G5 的联合组在 KM-v2 审计下有 39–43% 的单位违规。KM-v1 行与 KM-v2 行已分开，DS / D1 的 KM-v2 回归尚未完成。
4. **E2′ 不是 KM-v2。** Sum Leaks 全局与 k = c、AM G0、OpenMAIC B2 / B3、Yuxi B2 / B3、M2 B3 都读实际账本；E2PRIME 给出的条件中，H1 / H3-计量在文本宿主上只能声明。
5. **"Per-recipient ledger" 标签错误：** Sum Leaks 表 1 的该行实为 k = c。真正 k = 1 的泄露为 59.5% / 60.8%。
6. **宿主泄露都是判官 / 字面口径。** 严格版与 MiniCheck 差异极大（Yuxi S0-B0 为 20/20 对 3/20），盲审还发现了漏判（M2-B3）。ARR 应按口径并列报告，或取并集。
7. **几乎所有宿主实验都没有后验**，资产猜中率和高置信风险只能为 D。例外是 OpenMAIC S10（模型后验）和 v19（闭式后验）。
8. **有限模型的猜中率与高置信要单独做。** v22 只覆盖 KM-v1 冻结控制器的隐私侧。KM-v2 回归记录不含后验，需要重跑。KM-v2 的零违规在很大程度上依赖 κ = 0.999 留下的替代世界，必须同时报 θ = 0.99。
9. **混入条件外探针。** OpenMAIC 的汇总（17 → 3%）包含 S4、S6、S9、S10、S11 等条件外探针，须拆分。
10. **M2 的 k 存在文档冲突：** 预注册写 k = 2，EQUIV 写 k = 1，版本标注待核。
11. **G5 的推断指标来自 DS 子集。** v22 的 `G5(DS subset)` 是 DS 控制器在同一 112 单位上的结果；由于运行时与冻结逐项一致（112/112），可以通用，但来源应注明。
