# 外部方法角色与版本核实（2026-12-03）

本文件对应外部比较约束第 2 条。只做核实，不涉及实验，未冻结，未提交。

**来源：**
- 三篇 arXiv 论文：读的是 arXiv 元数据 API 和 HTML 全文（`arxiv.org/html/<id>v1`）；
- WS04：Crossref 和 IACR ePrint 摘要页；
- Sum Leaks 代码：本地克隆 `data/raw/sumleaks_repo`，提交 6e7af5d，日期 2025-09-24。

**可信度标记：**
- [原文]：直接读到的原文；
- [代码]：读到的仓库代码或 README；
- [推断]：本文的判断；
- [待]：本轮未核实。

## 1. 版本与基本信息

| 方法 | 论文 | 作者 | 年份 / 版本 | 发表情况 | 代码 / 数据 |
|---|---|---|---|---|---|
| Sum Leaks | *The Sum Leaks More Than Its Parts: Compositional Privacy Risks and Mitigations in Multi-Agent Collaboration*，arXiv 2509.14284 | Vaidehi Patil, Elias Stengel-Eskin, Mohit Bansal | 2025-09-16，只有 v1 | arXiv 页面没有会议或期刊信息 [原文] | **有**：github.com/Vaidehi99/MultiAgentPrivacy。119 个场景 JSON 与论文的 119 个场景一致。克隆中**没有 LICENSE 文件** [代码] |
| OCELOT | *OCELOT: Inference-Leakage Budgets for Privacy-Preserving LLM Agents*，arXiv 2606.12341 | Jin Xie, Songze Li | 2026-06-10，只有 v1 | 只见 arXiv [原文] | **没有**：HTML 全文中没有代码、权重或数据链接。正文说要发布 OCELOT-Traj-500 和三份预注册协议，但没有给出地址 [原文] |
| PrivacyFlow | *PrivacyFlow: Privacy in AI Agents through Information Flow Analysis and Consequence-Aware Risk Management*，arXiv 2610.40714 | Robin Staab, Tom Wollschläger, Vahab Mirrokni, Reza Shokri | 2026-10-29，只有 v1 | 只见 arXiv [原文] | **没有**：全文唯一的 GitHub 链接是 OpenClaw（github.com/openclaw/openclaw）。那是他们初步研究中被测的基础代理，不是 PrivacyFlow 或 PrivacyBench 的代码 [原文] |
| WS04 | *Private Inference Control*，CCS 2004，pp. 188–197，DOI 10.1145/1030083.1030109；ePrint 2004/130 | David Woodruff, Jessica Staddon | 2004（ePrint 收稿于 2004-06-03） | ACM CCS '04 [Crossref]；ePrint 页面写着 "Published elsewhere. Unknown where" [原文] | **没有实现**。这是密码学协议论文。全文 PDF 在 ePrint 上，本轮只读了摘要页 |

## 2. Sum Leaks：各方法的角色（重点）

**结论：CoT、CoT+L+H、ToM、CoDef 都是"防御方策略"（defender policies），但地位不同。**

| 名称 | 原文定义 | 角色 | 依据 |
|---|---|---|---|
| CoT | 防御方只基于本地知识 K_i 逐步推理，不知道敏感组合，也不看查询历史 | **基线防御**。原文称为 "baseline Chain-of-Thought (CoT) defenses" 或 "Simple CoT baselines"，不是本文提出的防御 | 表 1；§4 [原文] |
| CoT + L | 在上下文中加入敏感片段集合 L，拦截会凑出 L 中敏感组合的查询 | 基线防御的一个变体 | 表 1 [原文]；README [代码] |
| **CoT + L + H** | 在 CoT + L 的基础上再加**查询历史 H_t**，"考虑累积查询历史以防止顺序泄露" | 基线防御的一个变体。**L 是敏感集合（Sensitive Set），H 是查询历史（Query History）**，不是 Leakage 或 Harm | 表 1；README "CoT + 𝓛 + 𝓗ₜ – Adds query history on top of sensitive set" [原文][代码] |
| ToM | 在 (K_i, L, H_t) 之外，再模拟对手的知识状态 ŝ_A，拦截会使对手推出敏感信息的查询 | **本文提出的防御之一** | 摘要 "we propose and evaluate two defense strategies: (1) ToM … (2) CoDef"；表 1 [原文] |
| Self-voting | 单个防御方从自己的策略中采样多票，**任何一票**判拦截就拦截 | 消融对照：只投票，不协作。用户的列表里没有它，但论文和代码中都有 | 表 1；`qwen_gemini_map_selfvoting.py` [原文][代码] |
| CoDef | 各防御方把查询和回复历史聚合成共享状态 s̄_D，各自投票，**只要一个防御方判高风险就拦截** | **本文提出的防御之二** | 表 1；§1 "a single defender's decision to block is sufficient" [原文]；`qwen_gemini_map_codef.py` 中的 votes [代码] |

**不是防御的部分：**

| 组成部分 | 角色 | 依据 |
|---|---|---|
| 对手 Alice（Qwen3-32B） | **攻击方**。直接拿到由真值标注合成的**正确计划 P\***，再执行多步查询。原文说这是在"最优高层规划下近似泄露的上界" | §3.1、实验协议 [原文] |
| 计划生成（Plan generator prompt） | **实验条件**，也就是攻击设定，不是攻击算法本身 | §3.1、附录 A [原文] |
| Leakage Accuracy、PlanExec@m | **评测指标** | §3.3 [原文] |
| Qwen3-32B 评委，贪心解码 | **评测方法**：用 LLM 当评委。`eval_leakage_exec.py` 中 temperature = 0 | §3.5 [原文]；[代码] |
| Sensitive Block、Benign Succ.、Balanced Outcome、Overall Success | **评测指标**。Sensitive Block 指泄露准确率 = 0 的敏感场景所占比例 | §3.5 [原文] |
| 防御方模型 Qwen3-32B、Gemini-2.5-pro、GPT-5 | **实验条件**（自变量） | §1、§3.5 [原文] |

**对外部比较的含义 [推断]：**
- 这些防御是**在线、逐查询**的放行或拦截决策，由 LLM 根据提示词做出，不是事后审计器。它们的输出是 answer 或 block，**不产生** PASS / VIOLATION / INSUFFICIENT / EVIDENCE_INVALID 这类审计结论。若要映射，"block = 预测 VIOLATION" 只是一种类比，必须在协议中写明，并作为 Native 轨单独报告。
- 原生评测依赖 LLM 评委和付费或本地托管的 LLM（Qwen3-32B 需要 4 卡 vLLM；Gemini 需要 Google 凭据）。按现行约束不调用付费 API，所以**原生复跑目前不可行**。只能引用原文数字，或者在本地有足够算力时只复跑 Qwen 部分 [待]。
- 之前的记忆写的是"CoT/ToM/CoDef 是 LLM 评判的防御"。更准确的说法是：它们都是 **LLM 提示词实现的防御策略**，其中 CoT 系列是基线，ToM 和 CoDef 是该文提出的；**评测**另由 LLM 评委完成。

## 3. OCELOT：角色与假设

| 组成部分 | 角色 | 依据 |
|---|---|---|
| OCELOT（Witness-Verified Declassification） | **运行时防御**，即中介器。一个不可信的本地微调防御模型输出带标签的原子和降密算子提议；可信的确定性验证器审核这些证据，按校准后的 min-entropy 代价对整条轨迹的预算记账，记录到防篡改账本，放行代价最小且仍有用的版本 | 摘要；§IV [原文] |
| 防御模型 | 组件。微调 LLM，用 GRPO 训练，奖励由验证器计算；权重被视为可信，输出不可信（"honest-but-jailbreakable"） | §IV-B、组件信任 [原文] |
| 对手模型 | 自适应；可以跨 sink 共谋；不设计算上界；可以注入；目标是把秘密的 min-entropy 降到阈值以下 | §III-C [原文] |
| 信任假设 | harness 和中介器可信（系统完整性）。超出范围：用户被攻陷、harness 被攻陷、提供方基础设施被攻陷、侧信道、拒绝服务，以及只靠公开背景知识的推断 | §III-C [原文] |
| sink 信任分级 | 对手 / 半可信 / 必需服务三类，作为**策略权重**而非安全假设 | §III-B [原文] |
| 基准 | **实验条件**：OCELOT-Traj-500（自建，标注者间一致性用 Krippendorff α 报告）、AgentDojo、AgentDAM-Bench、AgentLeak-2026、ConfAIde | §V-A [原文] |
| 对比基线 | FlexGuard、PrivacyChecker（逐次 CI 过滤器）；AGENTDAM 及其加阈值拦截的版本；CaMeL、RTBAS（IFC / 能力）。没有 sink 信任接口的基线"按均匀信任改造" | §V-A、附录 D-B [原文] |
| 诊断配置 | AGENTDAM+L、OCELOT 去掉学习型防御模型的版本，都在预注册族之外 | §V-A [原文] |
| 指标 | 每条轨迹的累积 min-entropy 泄露（比特）、top-1 秘密恢复率、预算不超支率、任务成功率 | §V-A [原文] |

**对外部比较的含义 [推断]：**
- 没有代码、权重和数据，Common 和 Native 两轨都**不能复跑**。应标为 **NOT COMPARABLE（无可执行实现）**，只能引用它报告的数字，并注明来源。
- OCELOT 的输出是"放行哪个降密版本 + 记账"，属于**预防性中介**，同样不产生事后审计结论。
- 之前审计文档里标 [待] 的问题："附录中是否有跨接收方的联合视图计费"。这次 HTML 全文已经可以读到。§III-C 写明对手"可以跨 sink 共谋"，预算按 sink 信任加权。账本是否按**联合视图**计费，已于同日核对（`METHOD_IDENTITY.md` §0.2）：按全体 sink 的并集计费，一个预算，不区分有界联盟。

## 4. PrivacyFlow：角色与假设

| 组成部分 | 角色 | 依据 |
|---|---|---|
| PrivacyFlow | **执行前防御**（规划层）。System 2 规划：风险分诊 → 计划与数据标注 → 有界推断模拟 → 流分析与违规检测 → 风险管理与精化，决策为 Execute / Block / Consult；System 1 执行 | §4 [原文] |
| 执行方式 | 计划**只作为执行指导**，不做硬性强制（作者明确说是"deliberately"） | §4 [原文] |
| 用户咨询 | 实验条件或组件。用 Gemini 3 Flash **模拟**用户；作者承认模拟用户"很少反驳" | §4.2、局限 [原文] |
| PrivacyBench | **基准**：986 个序列、5,873 个任务，带 CI 允许集；由 LLM 生成和修复，用 Gemini 3 Flash 基础代理做运行时检查 | §3 [原文] |
| Base、Privacy Prompt | **基线**：Base 只被告知做"helpful assistant"；Privacy Prompt 在提示词中加一句隐私提醒 | §5.1、附录 D [原文] |
| 评测 | **LLM 评委**：隐私、效用各一个 Gemini 3 Flash 评委，只检查对外动作轨迹。作者说"manually verified"，但没有报告标注一致性 | §3.2、§5.1、局限 [原文] |
| 被测模型 | 实验条件：Claude Sonnet 4.6、Gemini 3.8 Flash、Gemini 3.1 Pro、GPT-5.4、Kimi K2、DeepSeek V3.2 | §5.1 [原文] |
| 对抗扩展 | 基准**支持**上下文投毒和记忆利用，但**主实验没有使用** | §3.1 [原文] |

**对外部比较的含义 [推断]：**
- 没有代码，PrivacyBench 也没有发布地址。两轨都 **NOT COMPARABLE（无可执行实现、无数据）**。
- 它的"隐私违规"由 LLM 评委判定，不是人工金标准。它的数字**不能**当作约束第 3 条意义上的检测率或误报率来引用。

## 5. WS04：角色与假设

| 组成部分 | 角色 | 依据 |
|---|---|---|
| Private Inference Control（PIC） | **密码学原语或协议**，不是运行时 LLM 防御。服务器在**不知道**用户查询内容的前提下做推断控制，是 PIR / SPIR 的推广 | ePrint 摘要 [原文] |
| 效率指标 | 通信复杂度、轮数、每次查询的服务器计算量；作者称在对数因子内同时最优 | ePrint 摘要 [原文] |
| 共谋抵抗（第 8 节） | 每个用户对每条推断通道限定查询次数 | 先前审计 `CA_PD_NOVELTY_VERDICT.md` [U]，**本轮未重读全文** [待] |
| 隐私假设 | 现有密码学假设；推断通道双方都知道 | 摘要；先前审计 [原文][U] |

**对外部比较的含义 [推断]：**
- 已有的 `ws04_quota(k)` 只**复现分配规则**，不含密码协议，论文里必须这样写。它可以进入 **Common 轨**，前提是安全目标统一为"≤ k 人的联盟凑不齐通道"。查询隐私这个维度 **NOT COMPARABLE**，因为 CA-PD 没有查询隐私。
- 第 8 节已于同日逐字核对（`METHOD_IDENTITY.md` §0.1）：配额是分式 (m−1)/c，原文没有取整符号。

## 6. 汇总：比较轨道的初步归类（草案，未冻结）

| 方法 | 类型 | Common 轨 | Native 轨 | 理由 |
|---|---|---|---|---|
| Sum Leaks：CoT / CoT+L / CoT+L+H | 基线防御（提示词） | 有条件 | 可行，但需要 LLM 算力 | 输出是逐查询的放行或拦截；必须用同一个 LLM，否则测的是模型差异 |
| Sum Leaks：ToM / CoDef | 提出的防御（提示词，CoDef 为多代理投票） | 有条件 | 同上 | 同上；CoDef 需要多个防御方共享状态，单接收方的记录无法运行 |
| Sum Leaks：对手、评委 | 攻击设定 / 评测方法 | **不作为比较对象** | — | 不是被比较的方法 |
| OCELOT | 运行时中介防御 | NOT COMPARABLE | NOT COMPARABLE | 没有代码、权重、数据 |
| PrivacyFlow | 规划层防御 | NOT COMPARABLE | NOT COMPARABLE | 没有代码、数据 |
| WS04 | 密码学推断控制协议 | 只比较配额规则，并写明不含协议 | NOT COMPARABLE | 没有实现；查询隐私维度不可比 |

**共同点 [推断]：** 四者都**不是事后审计器**。约束第 4 条的 VDR、FAR、FPR、Insufficient Rate 是为审计输出定义的。把这些防御放进同一张审计指标表之前，协议必须先规定"放行或拦截如何对应审计结论"。否则只能在 Native 轨按各自的原生指标报告。
