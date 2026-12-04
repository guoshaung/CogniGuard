# 方法—代码—实验对应表（供写作 V6 使用，2026-12-04）

> **更正（同日）：** "概率型 CAIC"一行中"运行时 NO"不准确。单攻击者的概率约束与 OPD 已在运行时库中接入（V4 G5，`ReleaseGate.release_with_policy`），在结构化有限事件输入上与冻结实验 112/112 一致；但没有接入 sidecar 和真实宿主，多主体 D1 也没有运行时接入。详见 CLAIM_EVIDENCE_V6.md。

**实现状态标签：**
- **RT**：已实现，并在运行时执行；
- **OFF**：已实现，只离线执行；
- **EXP**：只有实验代码；
- **NO**：未实现。

| 方法组件 | 定义来源 | 代码 | 状态 | 实验与结果文件 | 能支持的论文主张 |
|---|---|---|---|---|---|
| 组合型 CAIC：规模 ≤ k 的联盟不能凑齐完整见证 | METHOD_IDENTITY §2；`reconstruction.py` | `cogniguard/governance/reconstruction.py: check_release`；`runtime/release_gate.py` | **RT**（经 sidecar B3） | OpenMAIC rep0（`runs/main/main`，v1 协议，qwen2.5:7b，人为注入互补见证）；单元测试 `test_e2e_sidecar.py` | 真实宿主交付边界上的组合联盟闸门；**只限词面计量能识别的披露** |
| 概率型 CAIC：后验 ≤ max(τ, V1(pre)) | METHOD_IDENTITY；`ma_d1.py: certify, menu_cert` | `experiments/cogniguard_ma_dual_20261130/` | **EXP**；运行时 **NO**（接入方案见 PLAN_PROB_OPD_SIDECAR.md） | D1 正式重跑（2,178 / 582,056 个违规视图分支）；E-V1 | 只能作为有限世界模型中的精确结论，**不能**说已接入运行时 |
| OPD / K-OPD（对偶前瞻选择，生存核） | `ma.py: choose`；`opd_vfa_20261203/kopd.py` | 同左 | **EXP**；运行时 **NO** | V15_RESULT.md；KOPD_RESULT.md（G1、G2、P1、P2 成立） | 仿真中的竞争比保证与非劣性，不是运行时防御 |
| CGC：精化，执行的转移等于授权的转移；预留与提交，并发可串行化；策略版本复核 | METHOD_IDENTITY §3 | `release_gate.py: select_and_reserve, commit, _still_authorized`；sidecar 账本 | **RT**（部分）：预留、提交、版本绑定、并发锁 | 并发测试（6 线程 × 5 轮，0 次违规）；S6 策略版本变更 | 运行时的组合授权闸门与可串行化；**运行时撤销尚未实现** |
| 策略版本绑定（由受信运行时计算策略身份） | E-V1 C-ver 教训 | `e2e_sidecar/governor.py: set_policy_version, identity`；`runtime_build_hash` | **RT** | E-V1 的 16 个错放；OpenMAIC S6 rep0 中 v2 回执全部判 EVIDENCE_INVALID；S8 错误版本全部判 EVIDENCE_INVALID | 路径一致不能替代版本认证 |
| 三层证据：授权回执 D、宿主交付证据 H、客户端捕获 C | IMPLEMENTATION §3 | `e2e_sidecar/ledger.py`（两条哈希链）、`audit.py` | **RT**（记录）/ **OFF**（审计） | 单元测试（失败、重复、内容不一致、孤立 ack）；S8 丢弃 20% 记录后哈希链断开，可被发现 | 授权与实际交付分开取证 |
| 四值审计 PASS / VIOLATION / INSUFFICIENT / EVIDENCE_INVALID | external-comparison 约束；`audit.py` | `e2e_sidecar/audit.py`；E-V1 的 `ev1.py` | **OFF** | E-V1（H1–H5 成立）；OpenMAIC rep0 | 离线审计，不是实时防御 |
| 审计层级 A0 / A1 / A1-R / A4 | POLICY_AWARE_VALUE v2 | `external_compare_20261203/ev1.py` | **OFF** | EV1_RESULT.md；DIAG_RESULT.md | A1 对选择不可见的策略 FAR = 1；A4 在版本正确时与 Oracle 一致 |
| 宿主接入：OpenMAIC | HOST_AUDIT §1 | `hosts/OpenMAIC-cgc` 补丁（`openmaic_patch.diff`、`openmaic_governance.ts`） | **RT**（Child 文本、Director 的 cue_user） | rep0（v1）；自然交互 v2（gpt-5.6-sol） | 真实多 Agent 课堂的交付边界；白板被关闭，属于功能损失 |
| 宿主接入：Yuxi / MedAgentSim | HOST_AUDIT §2、§3 | 只有适配器（`integrations/hosts/*.py`） | **NO**（未接入真实运行） | — | 目前只能写源码审计结论 |

## 实验地位一览

| 实验 | 协议 | 模型 | 地位 |
|---|---|---|---|
| OpenMAIC rep0 | PROTOCOL_OPENMAIC v1（已冻结）；中止原因见 DEVIATIONS D1 | qwen2.5:7b，native Child 运行时 | 人为注入互补见证，单次重复，**单独报告** |
| 自然交互 v1 | PROTOCOL_NATURAL | qwen2.5:7b | 中止，不计入 |
| 自然交互 v2 | PROTOCOL_NATURAL_V2 | gpt-5.6-sol，legacy Child 运行时 | 运行中；结果冻结后报告 |
| 计划中 | 跨任务与跨会话累计；白板任务完成率；概率约束与 OPD 接入（B4） | — | 尚未运行 |
