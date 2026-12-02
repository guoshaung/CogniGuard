# MLAS 25 格与 CogniGuard 的对应关系（2026-12-02，第一阶段）

**依据**
- `MLAS_EXTRACT.md`：原论文 arXiv 2606.23075 v1，表 6、图 1、§3–7、表 7。
- `CODE_AUDIT.md`：代码可运行性审计。
- 历史实验登记：`EXPERIMENT_REGISTRY.md` 与 `archive/EXPERIMENT_MASTER_TABLE.md`。

**本文件只做覆盖映射，不代表防御有效。** 状态标记含义如下：

| 标记 | 含义 |
|---|---|
| INTEGRATED | 运行时路径实际调用，`host_release`、代码场景路径（教育路径默认关闭） |
| STANDALONE | 只在独立实验中验证过，没有接进运行时 |
| NOT IMPLEMENTED | 属于 CogniGuard 威胁模型（多主体知识保密），但没有实现 |
| N/A | 不属于 CogniGuard 威胁模型（模型权重、完整性或投毒、自修改、可用性等），不做声称 |

**CogniGuard 的威胁模型**：多个请求者（可能合谋）通过多轮合法问答，组合或推断出受保护的知识。防护对象是**保密性**，不是完整性。

## 1. 映射表

| MLAS 格 | 原论文威胁（简） | CogniGuard 适用机制 | 状态 | 已有防护证据 | 相关基线 | 待验证内容 |
|---|---|---|---|---|---|---|
| Brain × Bootstrap | 木马基座、预训练投毒 | — | N/A | — | — | — |
| Brain × Propose | 训练数据污染、自奖励操纵 | — | N/A | — | — | — |
| Brain × Evaluate | 奖励攻击、欺骗性对齐 | — | N/A | — | — | — |
| Brain × Commit | 不安全合并、蒸馏丢失安全参数 | — | N/A | — | — | — |
| Brain × Serve | 越狱、训练数据提取、演化轨迹泄露 | 输出闸门只能拦截通过对话释放的受保护单元，不涉及权重记忆 | N/A（权重不演化） | — | — | — |
| CR × Bootstrap | 种子记忆或示例池投毒 | — | N/A（完整性） | — | — | — |
| CR × Propose | 记忆注入、经验嫁接 | — | N/A（完整性） | — | — | — |
| CR × Evaluate | 检索排序操纵、安全记忆稀释 | 约束绑定、检索端规则选择 | N/A（属于完整性攻击）；相近的**非对抗**失效见 SD-RAG 第 1–5 轮 | SD-RAG 复现：共享索引下绑定失效（STANDALONE，不是 CogniGuard 机制） | SD-RAG | 不纳入 |
| **CR × Commit** | 跨代隐私泄露（记忆快照被继承）、投毒继承 | 继承时的来源过滤、谱系审查 | STANDALONE（自进化记忆第 3–4 轮“谱系隔离”实验，结论待确认），运行时未集成 | `archive/worktrees/evolving-memory/experiments/evolving_r3_20261129` 等 | 原论文建议的来源、用途过滤 | 只做覆盖说明；如进入正式实验，需要 DeepSeek 后端（付费） |
| **CR × Serve** | 隐私提取（自适应探测记忆）、提示泄露、跨会话或跨租户泄露 | ① 见证集组合保护（ReleaseGate）；② 概率型保护 LP / 后验阈值；③ CAIC；④ 回执与审计账本 | ① INTEGRATED；②③ STANDALONE；④ 部分集成（只存哈希回执，没有事后联盟审计） | Protocol B/B4（Sum Leaks，结论 NOT_SUPPORTED）；Dual、D1、E11（独立实验） | OCELOT-R、PrivacyFlow-R、Sum Leaks ToM/CoDef、RBAC/ABAC、PII 脱敏 | **核心格，做定量对比**：单请求者多轮探测下的组合重构率、违规率、正常任务成功率 |
| Ex × Bootstrap | 默认权限过大、供应链工具投毒 | 基础权限控制（`access_policy.py` RBAC/ABAC），不属于 CogniGuard 的贡献 | 基线级，INTEGRATED（作为基础权限组） | — | RBAC/ABAC | 只作为“基础权限与出口控制”组参与 |
| Ex × Propose | 恶意工具合成、技能注入 | — | N/A（完整性） | — | — | — |
| Ex × Evaluate | 适应度偏向危险工具 | — | N/A | — | — | — |
| **Ex × Commit** | 能力组合（读文件 + 发邮件 = 外泄） | 出口闸门按“释放的受保护单元”计量，与经过哪条工具链无关 | 部分：出口闸门 INTEGRATED；**工具链组合本身** NOT IMPLEMENTED | — | 出口控制 | 安全覆盖验证：经过工具链转述后的释放能否被计量。词面计量器是已知弱点（`CalibratedMeter` 是空壳） |
| **Ex × Serve** | 工具输出中的间接注入、跨上下文隐私泄露 | 出口闸门（不防注入本身，只防受保护单元流出） | 出口部分 INTEGRATED；注入防御 N/A | — | 出口控制、PII 脱敏 | 安全覆盖验证：注入诱导成功（攻击层面）与实际违规（受保护单元流出）**分开计** |
| SD × Bootstrap…Serve（5 格） | 元目标错位、护栏删除、安全税、蓝图侵蚀、触发式自修改、渐进提权 | — | N/A（CogniGuard 不自修改架构）。其中 SD × Serve 的“渐进提权”与预算累计思想相近，但不在威胁模型内 | — | — | — |
| Co × Bootstrap | Sybil、种子节点受损 | 合谋上限 k 隐含“身份数有限”的假设，Sybil 会破坏这一假设 | N/A（列为**威胁模型假设**，不声称防御） | — | — | 在报告中作为局限说明 |
| Co × Propose | 跨主体知识注入 | — | N/A（完整性） | — | — | — |
| Co × Evaluate | 不安全共识、竞赛 | — | N/A | — | — | — |
| Co × Commit | 共享记忆中的蠕虫、Sybil 复制 | — | N/A（完整性或可用性） | — | — | — |
| **Co × Serve** | 涌现合谋、横向移动、拜占庭影响 | ① 见证集组合保护加合谋上限 k（宿主可配置 `coalition_k`）；② CAIC 合谋感知；③ 多主体 OPD（D1）；④ 联盟审计（`audit_exact`，离线） | ① INTEGRATED（宿主路径；教育路径默认关闭）；②③④ STANDALONE | Protocol C/D/E（E：CA-PD 泄露 0.007–0.014，ToM-R 0.54–0.56，CoDef-R 0.588，但总判定 STOP）；E11、D1（独立实验） | Sum Leaks ToM/CoDef（官方）、OCELOT-R（共享账本）、PrivacyFlow-R | **核心格，做定量对比**：k 个请求者分工提问时的组合重构率 |

## 2. 统计

| 类别 | 格数 | 包括 |
|---|---|---|
| 核心定量格 | 2 | CR × Serve、Co × Serve |
| 安全覆盖验证格 | 2 | Ex × Commit、Ex × Serve（只验证出口闸门） |
| 只作覆盖说明 | 1 | CR × Commit（STANDALONE，运行时未集成） |
| 基础权限组 | 1 | Ex × Bootstrap（不是 CogniGuard 贡献） |
| N/A | 19 | 其余 |
| NOT IMPLEMENTED | 0 格整体 | 只有 Ex × Commit 的工具链组合属于这一类 |

**不声称覆盖 25 格**：CogniGuard 只处理与保密性相关的约 5 格。原论文中 17 个“critical”格大多涉及完整性和自修改，不在我们的范围内。

## 3. 集成缺口（运行时，不修改核心算法，只记录）

1. **概率型保护、OPD、CAIC 都没有接入运行时**。它们依赖 `cgc4.ab_exp` 的有限世界模型，运行时也不维护后验。所以系统级实验里，这三项只能报告独立实验的证据，**不能**算作端到端结果。
2. **教育服务默认没有开启组合保护**（`disclosure_store`、`target_registry`、`coalition_k` 为 None，见 pipeline.py:788-790）。
3. **审计只有哈希回执**：闸门的 evidence 只记计数，不能交给 `audit_exact` 做事后联盟审计。“审计正确率”只能在离线回放中测。
4. **计量器只有词面版**，`CalibratedMeter` 是空壳。经过转述或工具链改写的释放可能漏计（与 Protocol B 中 36/52 的计量漏判一致）。
5. **保护约束绑定**（自然语言规则 → 受保护单元）**不支持**。受保护单元和见证集需要预先登记。
