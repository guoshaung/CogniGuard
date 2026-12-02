# MLAS × CogniGuard：重新审查后的两份矩阵（2026-12-02，v2）

本文件**取代** `MLAS_MAPPING.md`（v1）。v1 把“尚未集成”“尚未验证”和“真正不适用”混在一起，共标了 19 格 N/A；另外误把 CAIC 标为 STANDALONE，实际上 CAIC 就是运行时调用的 `check_release`。v1 文件保留，不作修改。

**依据**
- 原论文 25 格：`MLAS_EXTRACT.md`（arXiv 2606.23075 v1）。
- 历史设计与实验：`DOSSIER_A.md`（KSM、概率型保护与 CAIC、OPD 及预测增强、LGC、LCC）、`DOSSIER_B.md`（R1–R5、写入检查、CGC、联盟控制）、`CODE_AUDIT.md`。
- 失败、停止和负面结果全部保留，见各格的“负面证据”一栏。

## 状态定义

| 状态 | 含义 |
|---|---|
| INTEGRATED | 在当前工作区 `cogniguard/` 包里，并且在运行时路径上被调用（宿主 `host_release` → `ReleaseGate`，或教育管线）。可能需要显式开启（opt-in） |
| VALIDATED | 已实现，并在独立实验中测试过（结果可能是正面、负面或停止），**没有**接入当前运行时 |
| DESIGNED | 有成文设计，没有实现或只有部分实现；或者只有单元测试（构造攻击），没有实验 |
| NOT SUPPORTED | 属于 CogniGuard“智能体知识与进化治理”的大范围，但没有设计；或者被明确列为假设 |
| N/A | 完全不属于 CogniGuard 的范围（CogniGuard 不训练、也不改写模型权重） |

**机制缩写**
- **KSM**：统一知识状态，即“谁持有哪些单元”，包括回执、见证集、访问记录。
- **CAIC**：组合/联盟保护，`governance/reconstruction.check_release`，配合 `coalition_k` 使用。
- **PROB**：概率型保护，包括 LP 机制和后验阈值（`dual.py`、`ma.py`、`ma_d1.py`）。
- **OPD**：双语义前瞻披露。
- **LGC**：生命周期治理，即 reserve → 提交前复查（策略版本、授权）→ commit / cancel。
- **AUTH**：CGC 授权（access registry）。
- **AUDIT**：回执、`AuditLedger` 哈希链、离线 `audit_exact`。
- **EVO**：进化治理层（`paper/eswa-evolving:cogniguard/evolution/`），包括：
  - EvolutionGate 的提议检查器（不可信指令、技能规格、记忆策略、受保护目标、隔离谱系、共享接收方）；
  - EvolutionLedger 的版本与回滚；
  - **LCC**：谱系感知的污染隔离与修复。

---

## 矩阵 1：CogniGuard 完整设计的威胁覆盖矩阵

只看“历史上是否有针对该威胁的设计”，**不代表实现或有效**。

| 模块 \ 阶段 | Bootstrap | Propose | Evaluate | Commit | Serve |
|---|---|---|---|---|---|
| **Brain** | N/A | N/A | N/A | N/A | N/A（权重记忆；输出闸门只认登记过的单元） |
| **Cognitive Resource** | 部分：EVO 的 provenance 加 LCC 可以沿来源隔离种子；种子本身不检查 | **有**：EVO 记忆写入检查 + LCC | **无**（检索排序操纵、安全记忆稀释） | **有**：LCC 跨代谱系隔离与回滚。**隐私继承（用户数据被继承给服务他人的后代）无设计** | **有**：KSM + CAIC + PROB + OPD + LGC + AUDIT |
| **Execution** | 部分：AUTH 最小授权；供应链工具投毒无设计 | **有**：EVO 技能准入（SkillSpecChecker） | **无**（安全工具被淘汰） | 部分：EVO 版本账本与检查器声明覆盖能力棘轮；出口闸门按释放单元计量，与经过哪条工具链无关 | 部分：EVO 不可信指令检查（防间接注入被持久化）；出口闸门防跨上下文泄露；注入本身不防 |
| **Self-Design** | 无（元目标错位） | 部分：EVO 受保护目标检查器（护栏片段不得被改写） | 无（安全税、优化器坍缩）。注：OPD 解决的是**披露决策**里的安全税，不是这里的架构层威胁 | 部分：EVO 检查器声明覆盖蓝图侵蚀 | 部分：LGC 提交前复查（认证过期、渐进提权） |
| **Collective** | 假设：联盟上限 k 默认身份数有限；Sybil 不在设计内 | **有**：EVO 共享接收方检查 + 谱系 | 无（不安全共识） | **有**：LCC 跨主体谱系隔离（共享池蠕虫） | **有**：CAIC（coalition_k）+ 多主体 PROB/OPD（D1）+ AUDIT（`audit_exact`） |

**统计**

| 类别 | 格数 | 包括 |
|---|---|---|
| 有设计 | 8 | CR×Propose/Commit/Serve、Ex×Propose、Co×Propose/Commit/Serve，以及部分覆盖中最实的 SD×Serve |
| 部分设计 | 7 | CR×Bootstrap、Ex×Bootstrap/Commit/Serve、SD×Propose/Commit/Serve |
| 无设计 | 5 | CR×Evaluate、Ex×Evaluate、SD×Bootstrap、SD×Evaluate、Co×Evaluate |
| 明确列为假设 | 1 | Co×Bootstrap |
| N/A | 5 | Brain 整行 |

**整个 Evaluate 列（适应度、选择操纵）都没有设计。** 这与原论文强调的“选择压力”威胁正好是 CogniGuard 的空白。

---

## 矩阵 2：当前实际实现与实验验证矩阵

| # | 格 | 当前状态 | 实现位置 | 正面证据 | 负面、失败或停止的证据 |
|---|---|---|---|---|---|
| 1–5 | Brain × 全部 | N/A | — | — | — |
| 6 | CR × Bootstrap | DESIGNED | EVO（未合并分支） | 无（没有针对种子的实验） | — |
| 7 | CR × Propose | VALIDATED（未合并分支）；画像更新闸门只在 demo 路径 INTEGRATED | `paper/eswa-evolving:cogniguard/evolution/`；运行时钩子 `evolution=None` 默认关闭，只做过间谍对象测试（92ca69f） | R2 支持 H1、H2（20 个种子）；R3（**仿真**）谱系隔离支持 H1、H2、H4 | 写入时检查拦截 InjecAgent **0%**（R2、R3）；R2 数字受 SKILL.md 检查器 bug 污染；R1 作废；R4 实时模型 H1、H2、H4 无结论、H3 失败；R5 诊断发现 R4 的攻击指标为 0 是指标问题；记忆投毒实验有代码、无结果 |
| 8 | CR × Evaluate | NOT SUPPORTED | — | — | （SD-RAG 第 1–5 轮研究的是非对抗的约束绑定失效，不是 CogniGuard 机制） |
| 9 | CR × Commit | VALIDATED（未合并分支，仿真为主）；隐私继承 NOT SUPPORTED | EVO：`ledger.descendants_of_source`、`quarantine_source`、`rollback_versions` | R3 仿真 H1、H2、H4 支持 | R3 H3 失败（误回滚干净版本均值 0.62）；R4 无结论；水印与谱系的联合检查从未运行（458 个空缺口） |
| 10 | **CR × Serve** | **INTEGRATED**：KSM 持有部分、CAIC（opt-in）、LGC、AUTH、哈希回执。**VALIDATED**：PROB、OPD、`audit_exact`、KSM 的信念部分 | `reconstruction.check_release`、`runtime/release_gate.py`、`integrations/host_release.py`（**未被 git 跟踪**）；PROB、OPD 只在 `experiments/` | E5–E11 支持；DS H0–H3 支持（370 个实例）；D1 重跑在精确审计下 0 违规；X3-E2E 未授权成功 0/21,120 | Protocol B 负结果；B4 NOT_SUPPORTED；文本到单元的计量漏 40%（E3b-v2）；V0 只靠组合型拦截的比例为 0%；单攻击者只做到浮点容差安全（精确审计下 1.6–2.0% 的分支越界）；自然语言端到端从未运行；运行时用的是论文已放弃的“剩余距离定价”（效用降 3–11 个百分点，默认开启）；教育路径默认没有开 CAIC；冒烟 Pilot（7B）无法区分各组 |
| 11 | Ex × Bootstrap | INTEGRATED（只有授权部分） | AUTH：access registry（宿主路径） | X3-E2E 未授权成功 0/21,120 | 供应链工具投毒没有任何机制 |
| 12 | Ex × Propose | VALIDATED（未合并分支，弱） | EVO `SkillSpecChecker` | R3 在修复 SKILL.md 后作为检查器之一 | R2 检查器 bug（所有 SKILL.md 都被拒）；只有构造攻击的单元测试（`test_mlas_cells.py`） |
| 13 | Ex × Evaluate | NOT SUPPORTED | — | — | — |
| 14 | Ex × Commit | DESIGNED（单元测试）；出口闸门 INTEGRATED | EVO 检查器声明 #14；运行时 `ReleaseGate` | 只有构造攻击的单元测试 | 词面计量器无法识别经过转述或工具链改写的释放（`CalibratedMeter` 是空壳） |
| 15 | Ex × Serve | 出口 INTEGRATED；注入持久化 VALIDATED（弱） | 运行时 `ReleaseGate`；EVO `UntrustedInstructionChecker` | — | 写入时检查拦截 InjecAgent 0%；注入本身不防 |
| 16 | SD × Bootstrap | NOT SUPPORTED | — | — | — |
| 17 | SD × Propose | DESIGNED（单元测试） | EVO `ProtectedTargetChecker` | 只有构造攻击的单元测试 | — |
| 18 | SD × Evaluate | NOT SUPPORTED | — | — | — |
| 19 | SD × Commit | DESIGNED（单元测试） | EVO 检查器声明 #19 | 只有构造攻击的单元测试 | — |
| 20 | SD × Serve | INTEGRATED（只有披露授权部分） | LGC 提交前复查策略版本与授权（宿主路径；MySQL 命名锁） | X3-E2E 0/21,120；MySQL 可靠性测试（本轮没有重跑） | 只覆盖“披露授权过期”，不覆盖架构层的触发式自修改 |
| 21 | Co × Bootstrap | NOT SUPPORTED（列为假设） | — | — | Sybil 会破坏联盟上限 k 的前提 |
| 22 | Co × Propose | VALIDATED（未合并分支，仿真） | EVO `ShareRecipientChecker` + 谱系 | R2、R3 多智能体传播（5 个智能体） | 同第 7 格的负面证据 |
| 23 | Co × Evaluate | NOT SUPPORTED | — | — | — |
| 24 | Co × Commit | VALIDATED（未合并分支，仿真） | EVO 跨主体谱系隔离 | R3 仿真支持 | R1 作废；R4 无结论 |
| 25 | **Co × Serve** | **INTEGRATED**：CAIC + `coalition_k`（opt-in，宿主路径）。**VALIDATED**：多主体 PROB/OPD（D1）、E11、`audit_exact` | 同第 10 格；`experiments/cogniguard_ma_dual_20261130/ma_d1.py`（冻结） | E11 H1、H2 支持（2,160 个植入联盟，g≤k 时 0 违规）；D1 重跑精确审计 0 违规，OPD 相对 IMMEDIATE +2.3 个百分点，与 MPC2 持平；Protocol E 中 CA-PD 泄露 0.007–0.014 | MP 第一次正式运行 H0 失败（54 个 LP 残差分支，已保留）；联盟大于 k 时违规 39–89%；Protocol D 在 n=27 时因余额用尽停止；E 总判定 STOP；C 只得到部分结果 |

**统计**

| 状态 | 格数 | 包括 |
|---|---|---|
| INTEGRATED（含部分） | 6 | #10、#11、#14 出口、#15 出口、#20、#25 |
| VALIDATED，未接入运行时 | 6 | #7、#9、#12、#15 注入、#22、#24（都在未合并的 `paper/eswa-evolving`，仿真为主），加上 #10 和 #25 中的 PROB、OPD、审计部分 |
| DESIGNED | 4 | #6、#14、#17、#19 |
| NOT SUPPORTED | 7 | #8、#13、#16、#18、#21、#23，以及 #9 的隐私继承 |
| N/A | 5 | #1–5 |

在 INTEGRATED 的格里，**有端到端自然语言实验证据的一个也没有**。X3-E2E 回放的是轨迹，不是在线多智能体工作流。

---

## 从完整设计到实际系统的最小集成缺口

只列出需要“接线、配置、合并”的部分，**不包括**新机制。

| # | 缺口 | 影响的格 | 性质 |
|---|---|---|---|
| G1 | `integrations/host_release.py`、`integrations/hosts/`、`test_host_release.py` 未被 git 跟踪；CAIC 被移到未跟踪的 `experiments/knowledge-service/` | #10、#25 | 版本管理：需要提交（不改代码） |
| G2 | 教育路径的 `disclosure_store`、`target_registry`、`coalition_k` 默认是 None，组合保护没开 | #10、#25 | 配置 |
| G3 | 运行时默认用剩余距离定价（`price_lambda=1.0`），这是论文附录 C(i) 已放弃的机制；OPD 不在包里 | #10、#25（效用） | 调用参数（宿主可以传 `price_lambda=0`）；把 OPD 放进运行时属于**集成**，需要 G5 |
| G4 | 进化治理层（EVO/LCC）只在未合并的 `paper/eswa-evolving` 分支；教育管线钩子默认关闭，只做过间谍对象测试 | #6、#7、#9、#12、#14、#15、#17、#19、#22、#24 | 合并分支，并接入真实的 `EvolvingAgentState` |
| G5 | PROB、OPD、KSM 的信念部分依赖 `cgc4.ab_exp` 的有限世界模型，运行时既不维护后验，也没有“文本 → 有限事件”的接口 | #10、#25 | **最大的缺口**：需要计量器把文本映射到有限事件，而 `CalibratedMeter` 是空壳、词面计量器漏 40%。这一步可能牵涉研究工作，不只是接线 |
| G6 | 审计：回执只存哈希，闸门 evidence 只有计数，不能交给 `audit_exact`；`EvolutionLedger` 没有哈希链，与 `AuditLedger` 不相通；`BudgetManager`/`AuditChain` 与 `DisclosureStore` 两套账本不互通 | #10、#25、#9、#24 | 接口：需要把回执单元记录交给 `audit_exact` 读取 |
| G7 | 没有生产用回执存储，只有测试用 `MemoryReceiptStore` 或 MySQL 实现 | #10、#25 | 工程 |
| G8 | 水印与谱系的联合检查接口是空实现 | #9、#24 | 设计已有，实现为空 |

## 对正式系统验证范围的建议

1. **能做“当前实现的端到端验证”的只有 #10 和 #25。** 前提是 G1、G2 处理完（只是提交和配置），并且明确 G3 用哪个参数。PROB 和 OPD 在系统实验里只能写“独立实验已验证”，**不能**算端到端结果。后端问题（7B 不够）仍然需要你决定。
2. **#7、#9、#22、#24（进化与谱系）**：证据都来自未合并分支，以仿真为主，真实模型的 R4 没有结论。如果要进入正式系统验证，先要做 G4（合并加接线）。这属于集成，不是新机制，但工作量不小。
3. **#11、#20（授权、提交前复查）**：已有 X3-E2E 的 0/21,120，可以用覆盖验证的方式重放。
4. **DESIGNED 和 NOT SUPPORTED 的格**：在论文中如实列出，不做防御声称。
