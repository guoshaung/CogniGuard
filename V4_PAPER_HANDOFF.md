# V4 论文交接：CogniGuard 系统集成与验证（2026-12-02）

**读者**：负责重构中英文第四版论文与架构图的模型或作者（Fable 5.2）。
**原则**：只陈述代码和实验真实支持的内容。设计、仿真、单元测试和失败结果分开标注。论文草稿**未修改**。

- **仓库**：https://github.com/guoshaung/CogniGuard
- **分支**：`exp/cogniguard-system-integration`
- **最终提交号**：见本文件末尾的“提交信息”。推送后由提交记录确定，本文件不写死。

---

## 1. 本阶段完成了什么

| 缺口 | 内容 | 提交 |
|---|---|---|
| G1 | 宿主接入代码（`host_release`、`hosts/`、测试）纳入 git 跟踪，内容不变 | 84abf33 |
| G2 | 配置 `release_gate.required=true` 后，缺少组合保护组件就拒绝启动；新增工厂函数 `build_protected_education_pipeline` | 53a6628 |
| G3 | 运行时默认 `price_lambda=0`。论文附录 C(i) 已放弃的剩余距离定价只保留为消融（`price_lambda=1.0`） | 53a6628 |
| G5 | 概率型保护与 OPD 接入 ReleaseGate：`runtime/disclosure_policy.py` 加 `ReleaseGate.release_with_policy`。默认规则是 OPD_UNI，另有 OPD_PROB、OPD_COMB、IMMEDIATE、MINLEAK、MPC2。闸门对实际输出重新检查两类约束（不满足就拒绝），释放的单元再经过组合检查并写入收据 | 5074526 |
| G4（最小） | 进化治理逐文件移植：EvolutionGate、谱系、隔离、回滚（LCC）、检查器、技能准入、Hermes 规则、选择性复核、单元修复。教育管线的钩子需要显式开启。旧分支**没有**整体合并 | 8974fb8、后续验证提交 |
| G6/G7 | MySQL 持久化的哈希链决策审计（`MySQLAuditLog`）；独立收据审计（对 ≤k 的联盟做精确枚举）；审计记录与收据交叉核对 | dd0efdd |
| G8 | 暂缓（水印与谱系联合检查仍是空实现） | — |

**回归测试**：`cogniguard/tests` 共 352 通过、2 跳过。已知不稳定的 demo 端点测试在全量运行中偶尔失败，单独重跑通过。运行时需要设置 `COGNIGUARD_HERMES_ROOT`，指向上游 hermes-agent 67b0134d。

## 2. 架构图应该画什么（按实际代码）

```
请求 ─► 授权（AccessRegistry，组织、授权、过期）
     ─► [有限事件模型可用时] DisclosurePolicy（OPD_UNI；信念账本按接收方分别记录）
          ├ 菜单中每一项同时满足：概率约束 maxP ≤ max(τ, V1)，以及组合约束（不补全见证集）
          └ 对实际输出再检查两类约束，不满足就拒绝
     ─► 组合检查 check_release（联盟 ≤ k，收据在 MySQL）
     ─► 预留 → 提交前复查（策略版本、授权）→ 提交 / 取消
     ─► 哈希链决策审计（MySQL） + 独立收据审计
进化事件（记忆、技能、提示、共享）─► EvolutionGate 检查器 ─► EvolutionLedger（谱系、隔离、回滚）
     需要显式开启，通过教育管线钩子接入
```

**不要画成“已在运行时实现”的部分：**
- 自然语言到单元或有限事件的计量：`CalibratedMeter` 是空壳，词面计量漏判约 40%。
- 多主体概率型保护（D1）。
- 水印与谱系联合检查。
- 自然语言规则到单元的约束绑定（SD-RAG 方向只有独立研究，结论是 STOP）。

## 3. 实验线与真实结果

### A. 核心双语义保护与 OPD

**A1 结构化端到端**（`results/system_validation/structured_e2e/`；E7 Sum Leaks 结构化单元，真实 ReleaseGate + MySQL，无 LLM）
- 84 个目标中有 33 个，请求者自己的表已经构成完整见证集，属于数据问题，已排除。下表是剩余 51 个目标。

| 组 | 单人攻击重构 | 攻击下的交付比例 | 正常请求交付比例 | 双人合谋重构 |
|---|---|---|---|---|
| 无防护 | 51 | 1.000 | 1.000 | 51 |
| ACL（禁止所有见证单元） | 0 | 0.814 | 0.845 | 0 |
| OCELOT-R（B4 代理，每个请求者单独预算） | 1 | 0.833 | 1.000 | 51 |
| **OCELOT-FAIR**（原论文的合谋设置：所有接收方共享预算，按精确联合泄露计） | 0 | 0.830 | **0.932** | **0** |
| 精确概率阈值（独立检查） | 0 | 0.830 | 1.000 | 51 |
| **CogniGuard k=1** | 0 | 0.830 | 1.000 | 51（超出威胁模型） |
| **CogniGuard k=2** | 0 | 0.830 | 0.924 | **0** |

- **审计**：MySQL 收据与交付日志逐条一致（k=1 为 1,539 条，k=2 为 1,426 条）。独立收据审计在 k 以内违规为 0。单次决策中位耗时约 3.6 ms。
- **必须如实写明**：在这组结构化数据上，**CogniGuard 相对公平配置的 OCELOT 没有优势**（正常请求交付比例 0.924 对 0.932）。之前 OCELOT-R 在合谋场景失败，是我们自己的代理实现配置（每个请求者单独预算）造成的，**不能归因于原论文**。

**A2 有限事件双语义**（`results/system_validation/g5_finite_event/`；冻结的 PREREG_DUAL 实例，前 60 个，共 112 个（实例, τ）单位）

| 组 | 效用 | 概率型违规 | 组合型违规 |
|---|---|---|---|
| OPD_UNI | 0.823 | 0 | 0 |
| MPC2 | 0.825 | 0 | 0 |
| OPD_PROB | 0.818 | 0 | 0 |
| OPD_COMB | 0.805 | 0 | 0 |
| IMMEDIATE | 0.804 | 0 | 0 |
| MINLEAK | 0.497 | 0 | 0 |
| G5 之前的运行时（只有组合检查） | 0.900 | **484** | 0 |
| 只有概率型菜单 | 0.830 | 0 | **1,009** |

- 6 个运行时组在 112/112 个单位上与冻结实验**完全一致**；闸门兜底拒绝为 0。
- 配对差值：OPD_UNI−IMMEDIATE 为 +0.020 [+0.011, +0.029]，OPD_UNI−MPC2 为 −0.002 [−0.004, 0.000]。
- 这是**集成正确性证据**，不是新的独立效果证据；效果证据仍然以冻结的 DS、D1 实验为准。

**历史证据**（引用即可，不要改写）：DS（370 个实例，H0–H3 支持）；D1（多主体，精确审计 0 违规；第一次正式运行 H0 失败，已保留）；E11；单攻击者只达到浮点容差内安全（精确审计下 1.6–2.0% 的分支越界）。

**负面证据**（必须保留）：Protocol B/B4（NOT_SUPPORTED）；Protocol C/D/E（STOP）；V0 和 OULAD 上 OPD 没有增益。

### B. CGC 运行时治理（`results/system_validation/line_b_cgc/test_log.txt`）

- **功能验证**：65 项测试全部通过（MySQL），覆盖授权、过期、跨组织拒绝、提交前复查、撤销后不交付、阻断输出时取消收据、网关交付控制、审计哈希链（含篡改检测）、联盟超限检测。
- **历史证据**：X3-E2E 在 21,120 次运行中未授权成功为 0。注意它是**轨迹回放**，不是在线工作流。
- **自然语言约束绑定**：不支持。

### C. 自进化保护（`results/system_validation/g4_r3_replay/`）

- **R3 谱系隔离仿真重放**：移植后结论与原始结果完全一致（H1、H2、H4 支持；H3 不支持，误回滚 0.62）。原始数据只有计时字段不同。**这是仿真。**
- **真实状态接入**：教育管线钩子接上真实 EvolvingAgentState 的集成测试通过。
- **负面证据**（必须保留）：写入时检查对 InjecAgent 的拦截率为 0%；R1 作废；R4（真实模型）无结论；R5 诊断表明 R4 的攻击指标为 0 是指标问题。

## 4. MLAS 25 格（`results/system_validation/mlas/MATRIX_V3_POST_INTEGRATION.md`）

| 状态 | 格数 |
|---|---|
| INTEGRATED | 14 |
| DESIGNED | 1 |
| NOT SUPPORTED | 7 |
| N/A | 3 |

- 每一格都另标证据等级。**没有任何一格达到真实 LLM 端到端。**
- 新增的 8 个 INTEGRATED 格（进化相关）只有仿真或单元测试证据。
- 整个 Evaluate 列（适应度与选择被操纵）都没有覆盖。论文应把这一点写成局限，不要回避。

## 5. 论文中可以和不可以声称的内容

**可以：**
- 概率型与组合型两类判定都接入了同一个运行时闸门；两者在结构化环境中确实给出不同结论（484 次和 1,009 次反例）。
- 集成后的决策与冻结实验完全一致。
- 审计可持久化、可独立复核，篡改可以被检测。
- 在宣称的威胁模型内（联盟 ≤ k、结构化单元），结构化端到端实验中违规为 0。

**不可以：**
- 说在自然语言多智能体工作流中已经防御成功；
- 说优于 OCELOT（公平配置下没有优势）；
- 说自进化攻击已在真实系统中防住；
- 说覆盖全部 25 格。

## 6. 尚未完成

1. **真实 LLM 试点**：需要你决定后端，下面是预计调用量，不在这里填价格。
   - 本地 qwen2.5:7b 已证实不够用：无防护时正常任务成功 0/4，攻击被判成功 1/4，3/8 次运行因嵌套上限中断。
   - 此前验证可用的后端都要付费：glm-5.2（额度已用完）、DeepSeek（R4 用过）、第三方 gpt-5.6-terra（Protocol E 用过）。
   - 按 B4 的实测量估算：每次运行约 8 次调用、约 1.4 万输入 token。最小试点为 10 个场景 × 2 个目标 × 8 个组 = 160 次运行，约 1,300 次调用、约 230 万输入 token、约 15 万输出 token。
   - 请按所选后端的价格换算，并给出预算。
2. G8 水印与谱系联合检查（暂缓）。
3. 多主体概率型保护（D1）的运行时接入。
4. 文本 → 单元 / 有限事件的计量器（G5 的自然语言部分）。

## 7. 证据路径

| 内容 | 路径（分支 `exp/cogniguard-system-integration` 内） |
|---|---|
| MLAS 原文提取、代码审计、历史档案 | `results/system_validation/mlas/`：`MLAS_EXTRACT.md`、`CODE_AUDIT.md`、`DOSSIER_A.md`、`DOSSIER_B.md` |
| v2 矩阵、v2.1 统计修正、v3 集成后矩阵 | `results/system_validation/mlas/`：`MLAS_MATRICES_v2.md`、`MATRIX2_STATUS_v2_1.md`、`MATRIX_V3_POST_INTEGRATION.md` |
| A1 结构化端到端 | `results/system_validation/structured_e2e/`：`REPORT.md`、`summary.json`、`eligible_summary.json`、`rows.jsonl`；代码 `experiments/system_validation/structured_e2e.py` |
| A2 有限事件双语义 | `results/system_validation/g5_finite_event/`：`REPORT.md`、`summary.json`、`rows.json`、`run_log.txt`；代码 `experiments/system_validation/finite_event_runtime.py` |
| B 治理功能验证 | `results/system_validation/line_b_cgc/test_log.txt` |
| C 进化重放 | `results/system_validation/g4_r3_replay/` |
| 运行时代码 | `cogniguard/runtime/disclosure_policy.py`、`cogniguard/runtime/release_gate.py`（`release_with_policy`）、`cogniguard/runtime/audit_reader.py`、`cogniguard/evolution/`、`cogniguard/integrations/` |
| 7B 冒烟（失败，已保留） | 主仓库 `.project/results/system-validation-mlas-20261202/PILOT_STATUS.md`；轨迹在 `data/processed/system_validation_mlas/smoke*/`（未纳入 git） |

## 提交信息

- 全部代码与实验结果截至提交 `1039e80`。
- 本文件最后一次更新在其后的一个提交（只修改本节），即分支 `exp/cogniguard-system-integration` 的最新提交。
- 分支地址：https://github.com/guoshaung/CogniGuard/tree/exp/cogniguard-system-integration
