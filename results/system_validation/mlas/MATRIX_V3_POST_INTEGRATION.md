# MLAS 矩阵 v3：系统集成之后（2026-12-02，分支 `exp/cogniguard-system-integration`）

本版是在 v2.1（`MATRIX2_STATUS_v2_1.md`）基础上完成 G1–G7（G8 暂缓）之后的状态。**状态**和**证据等级**分开记录。

**状态**
- INTEGRATED：代码在 `cogniguard/` 包中，并在运行时路径上被调用（可能需要显式开启）。
- VALIDATED：只在独立实验中验证过。
- DESIGNED：只有设计。
- NOT SUPPORTED：在 CogniGuard 治理范围内，但没有设计。
- N/A：不在治理范围内。

**证据等级**
- **S-E2E**：结构化端到端，经过运行时闸门和 MySQL 回执，不用 LLM。
- **SIM**：仿真重放。
- **UNIT**：只有单元测试（构造攻击）。
- **HIST**：历史独立实验。
- **—**：没有证据。
- **LLM-E2E**：真实 LLM 端到端。**到目前为止没有任何一格达到这一级。**

| # | 格 | v2.1 总体 | **v3 总体** | 本轮变化 | 证据等级 |
|---|---|---|---|---|---|
| 1 | Brain × Bootstrap | NOT SUPPORTED | NOT SUPPORTED | — | — |
| 2 | Brain × Propose | N/A | N/A | — | — |
| 3 | Brain × Evaluate | N/A | N/A | — | — |
| 4 | Brain × Commit | N/A | N/A | — | — |
| 5 | Brain × Serve | INTEGRATED（部分） | INTEGRATED（部分） | 出口闸门的默认定价改为 0 | S-E2E（只覆盖登记单元） |
| 6 | CR × Bootstrap | DESIGNED | DESIGNED | 来源与谱系模块已进入包，但没有针对种子的检查或实验 | — |
| 7 | CR × Propose | VALIDATED | **INTEGRATED（需开启）** | G4：EvolutionGate 与写入检查器进入包，教育管线钩子可以接入真实的 EvolvingAgentState | SIM（R3 重放结论一致）+ UNIT；HIST 负面：写入检查拦截 InjecAgent 0%，R4 无结论 |
| 8 | CR × Evaluate | NOT SUPPORTED | NOT SUPPORTED | — | — |
| 9 | CR × Commit | VALIDATED（部分） | **INTEGRATED（需开启，部分）** | G4：谱系隔离与回滚（LCC）进入包；隐私继承仍然 NOT SUPPORTED | SIM（R3：H1、H2、H4 支持，H3 失败，误回滚 0.62） |
| 10 | **CR × Serve** | INTEGRATED | **INTEGRATED（组合型 + 概率型 + OPD）** | G5：`release_with_policy` 把概率型保护与 OPD 接入 ReleaseGate；G3：取消定价默认值；G6/G7：哈希链审计与独立回执审计 | S-E2E（E7 结构化，以及双语义有限事件实例） |
| 11 | Ex × Bootstrap | INTEGRATED（部分） | INTEGRATED（部分） | — | UNIT/集成测试（授权、过期、跨组织）；HIST：X3-E2E 0/21,120 |
| 12 | Ex × Propose | VALIDATED | **INTEGRATED（需开启）** | G4：技能准入检查器进入包 | SIM + UNIT（R2 曾有 bug，R3 已修复） |
| 13 | Ex × Evaluate | NOT SUPPORTED | NOT SUPPORTED | — | — |
| 14 | Ex × Commit | DESIGNED | **INTEGRATED（需开启）** | G4：检查器与版本账本进入包 | 只有 UNIT（`test_mlas_cells`，构造攻击） |
| 15 | Ex × Serve | INTEGRATED（部分） | INTEGRATED（部分） | 不可信指令检查器进入包 | 出口：S-E2E；防注入持久化：SIM，HIST 拦截 0% |
| 16 | SD × Bootstrap | NOT SUPPORTED | NOT SUPPORTED | — | — |
| 17 | SD × Propose | DESIGNED | **INTEGRATED（需开启）** | G4：受保护目标检查器进入包 | 只有 UNIT |
| 18 | SD × Evaluate | NOT SUPPORTED | NOT SUPPORTED | — | — |
| 19 | SD × Commit | DESIGNED | **INTEGRATED（需开启）** | G4 | 只有 UNIT |
| 20 | SD × Serve | INTEGRATED（部分） | INTEGRATED（部分） | — | 集成测试（提交前复查、撤销授权、取消）；HIST：X3-E2E |
| 21 | Co × Bootstrap | NOT SUPPORTED | NOT SUPPORTED（列为假设） | — | — |
| 22 | Co × Propose | VALIDATED | **INTEGRATED（需开启）** | G4：共享接收方检查器进入包 | SIM |
| 23 | Co × Evaluate | NOT SUPPORTED | NOT SUPPORTED | — | — |
| 24 | Co × Commit | VALIDATED | **INTEGRATED（需开启）** | G4：跨主体谱系隔离进入包 | SIM（R1 作废，R4 无结论） |
| 25 | **Co × Serve** | INTEGRATED | INTEGRATED | G3、G6、G7；联盟上限 k 下的组合型保护经过结构化端到端验证。**多主体概率型保护（D1）没有接入**：运行时的信念账本按接收方分别记录，联盟只由组合检查覆盖 | S-E2E（E7 联盟）；多主体概率型：HIST（D1） |

## 统计（合计 25）

| 总体状态 | v2.1 | **v3** |
|---|---|---|
| INTEGRATED（含需开启、部分） | 6 | **14**（#5、#7、#9、#10、#11、#12、#14、#15、#17、#19、#20、#22、#24、#25） |
| VALIDATED | 5 | 0 |
| DESIGNED | 4 | 1（#6） |
| NOT SUPPORTED | 7 | 7（#1、#8、#13、#16、#18、#21、#23） |
| N/A | 3 | 3（#2、#3、#4） |

## 必须同时说明的事

1. 新增的 8 个 INTEGRATED 格（#7、#9、#12、#14、#17、#19、#22、#24）的证据都**只有仿真或单元测试**。**不能**写成“运行时已防御成功”。真实 LLM 实验（R4）没有得出结论；写入检查对 InjecAgent 的拦截率为 0%。
2. #10、#25 的证据来自**结构化**端到端实验，不是自然语言。文本 → 单元或有限事件的计量仍然是缺口（`CalibratedMeter` 为空，E3b-v2 词面计量漏判约 40%）。
3. G8（水印与谱系联合）暂缓，接口仍是空实现。
