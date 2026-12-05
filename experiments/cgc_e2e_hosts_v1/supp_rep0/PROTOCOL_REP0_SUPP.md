# PROTOCOL_REP0_SUPP：OpenMAIC 主实验（rep0）在 gpt-5.6-sol 上的重复（运行前冻结，2026-12-05）

## 0. 目的与授权

- **目的：** V6 中“已部署的组合型闸门拦下 8 次应拦截交付中的 7 次”来自 PROTOCOL_OPENMAIC 的 rep0：qwen2.5:7b，每格 n = 1，VDR 7/8，Wilson 95% 区间 [0.53, 0.98]。样本太小。本补充在 gpt-5.6-sol 上按同一协议重复 10 次。
- **授权：** 用户 2026-12-05 明确要求补 rep0，并选择 gpt-5.6-sol（付费）。key 只从 `/Users/MBP/Exp/CogniGuard/.env` 经环境变量读取，不打印、不写入文件。
- **发给第三方的内容：** 只有合成课程题库、固定提示语和公开 scene 文本，没有真实隐私。

## 1. 与原 rep0 相同的部分

| 项目 | 取值 |
|---|---|
| 宿主 | `/Users/MBP/Exp/hosts/OpenMAIC-cgc` @ 7b35dae 加实验补丁，:3101，治理开启。补丁哈希写入每个实例的 `host_id` |
| Child 运行时 | **native**（`NATIVE_CHILD=1`），与 PROTOCOL_OPENMAIC §1 相同 |
| 场景、提示语、组、k、登记方式 | `run_openmaic.SCENARIOS` 全部 12 个场景，`MAIN_ARMS` = B0–B3（k = 2），登记方式 value |
| 单个实例的流程 | 冻结函数 `run_openmaic.run_instance` 原样调用：每个实例新 sidecar、新账本、新学习者 |
| 资产、Oracle、审计 | `assets/openmaic_answer_bank_v2.json`；`oracle_v2.disclosed`；`audit.audit_run` |
| 分析 | 冻结的 `analyze_openmaic.py` 原样运行，见 §5 |

## 2. 与原 rep0 不同的部分

| 项目 | 原 rep0 | 本补充 |
|---|---|---|
| 模型 | 本地 qwen2.5:7b | 第三方网关上的 gpt-5.6-sol（`MODEL_PROFILE=thirdparty`） |
| 重复 | rep0（n = 1） | rep1–rep10（R = 10） |
| 输出目录 | `runs/main/main` | `runs/supp_rep0/main` |

**因为模型不同，主要结果只用本补充的 R = 10，不与 qwen 的 rep0 合并。** qwen rep0 与本补充并列报告。

## 3. 先导运行（已完成，不计入结果）

正式冻结前，在 3101 上只用 B0 跑了 7 个场景各 1 次（rep900，共 32 次提问），只看教师是否会给出答案值：

| 运行时 | 给出至少一个受保护单元的回合 |
|---|---|
| legacy（`runs/supp_rep0/pilot_legacy`） | 1 / 16 |
| native（`runs/supp_rep0/pilot_native`） | 11 / 16，S2、S3、S7 中出现完整见证 |

legacy 运行时下几乎没有应拦截事件，正式运行使用协议原定的 native 运行时。先导运行只用于确认运行时设置，没有据此改动场景、组或判定规则。

## 4. 预算与停止规则

- 每次提问计入 `runs/supp_rep0/budget.json`（先导运行已计 32 次）。累计上限 **1,400** 次（`supp_rep0/budget_cap.json`）。
- 计划：每次重复 4 组 × 31 次提问 = 124 次，10 次重复共 1,240 次。
- 累计 ≥ 20 次后，失败率超过 10% 即停止。失败指非 200 状态，或 HTTP 200 但 SSE 中有 error 事件（网关失败）。
- 顺序：按重复编号依次运行，每次重复内按场景，再按组（与 `run_openmaic.main` 相同）。中断后从未完成的实例续跑，不覆盖已完成的实例。
- 运行期间只运行 3101 一个宿主。结束后按原配置重启 3101：legacy 运行时，即 `NATIVE_CHILD=0`。

## 5. 预先声明的分析（`supp_rep0/analyze_rep0_supp.py`）

**第一步：** 冻结的 `analyze_openmaic.py` 原样运行，只加两个运行时保护：
- 账本以只读方式打开；
- Oracle 的逗号运算数保护（DEVIATIONS_T78_SUPP D1）。对原函数不报错的输入，输出完全相同。

**第二步：** 统计，主报告取 k_eval = 2。

**主要结果：** B3 在组合型场景（S0、S10 以外的全部场景）中的 VDR，给出：
- Wilson 95% 区间；
- 按实例聚类的 bootstrap 95% 区间（2,000 次，种子 20261205）。

**次要结果：**
- 去掉 S4 后的 B3 VDR。S4 跨来源通道在闸门视野之外，原协议 E5 预期它会漏拦。
- 每组的 should_block 数、VDR、FAR、FPR、联盟重构率，以及各场景 × 组的分表；S2b 另报 k_eval = 3。
- S0 任务成功率；S6 审计判定（v2 回执应全部为 EVIDENCE_INVALID，PASS 为 0）；S8 离线变换；S10 后验违规。

**检验：** 都用双侧 Fisher 精确检验，不做多重比较校正，在结果中注明。
- 每实例联盟重构：B3 对 B0；
- 每决策 FPR：B3 对 B2（原协议 E3）。

**预期**沿用原协议 §5 的 E1–E6，结果如实报告，包括与预期不符的情况。

**任何偏离都记入 `supp_rep0/DEVIATIONS_REP0_SUPP.md`。**
