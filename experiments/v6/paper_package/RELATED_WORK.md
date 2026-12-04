# RELATED_WORK：外部方法与先行工作（只限已核实的条目）

**核实程度：**
- [原文]：读过原文或 HTML 全文；
- [摘要]：只读过摘要或检索摘要；
- [书目]：只核对了题名和出处，内容未读，**只能作一般性引用**。

来源文件为 `exp/cogniguard-opd-theory` 分支下的 EXT/METHOD_ROLES.md 与 EXT/METHOD_IDENTITY.md。

## 1. 主要外部方法

| 方法 | 文献 | 核实 | 角色 | 本文中的复现类型 |
|---|---|---|---|---|
| Sum Leaks | Patil, Stengel-Eskin, Bansal. *The Sum Leaks More Than Its Parts: Compositional Privacy Risks and Mitigations in Multi-Agent Collaboration*. arXiv 2509.14284, 2025 | [原文] + 代码 | CoT、CoT+L、CoT+L+H 是基线防御（L = 敏感集合，H = 查询历史）；ToM 与 CoDef 是该文提出的防御；对手拿到正确计划 P\*；评测用 LLM 评委 | 有官方代码（没有 LICENSE 文件）。原生复跑需要 Qwen3-32B（4 卡）或付费 API，**本文没有复跑**，只做概念比较 |
| OCELOT | Xie, Li. *OCELOT: Inference-Leakage Budgets for Privacy-Preserving LLM Agents*. arXiv 2606.12341, 2026 | [原文] | 运行时中介：见证验证的降密，按 min-entropy 记账；账本按**全体 sink 的并集**计费，一个预算 | 没有代码，只能做机制代理（V4 中的 OCELOT-FAIR / OCELOT-R，标为我们的代理实现） |
| PrivacyFlow | Staab, Wollschläger, Mirrokni, Shokri. *PrivacyFlow: …*. arXiv 2610.40714, 2026 | [原文] | 执行前规划层防御（Execute / Block / Consult）；计划不做硬性强制；评测用 LLM 评委检查允许集 | 没有代码，只做概念比较 |
| WS04 | Woodruff, Staddon. *Private Inference Control*. ACM CCS 2004, pp. 188–197 | [原文]（第 8 节） | c-共谋抵抗：每个用户对每条记录的查询配额为 (m−1)/c，原文未规定取整；与状态无关，在线 | 没有实现。只做概念比较；配额规则可以忠实重实现，但本文没有做 |

**本文的机制代理（必须写明是代理）：**
- 全局共享账本：sidecar B2；
- 按接收者预算：sidecar B1；
- Exact Enumeration Oracle：只作参照标准，**不**与运行时方法比较耗时。

## 2. 先行工作（定位用，说明哪些不是我们的贡献）

| 文献 | 核实 | 已经覆盖的内容 |
|---|---|---|
| Deutsch, Papakonstantinou. *Privacy in Database Publishing*. ICDT 2005 | [原文] | 共谋 = 对视图并集做检查；概率型零泄露 |
| Agrawal et al. *Auditing Compliance with a Hippocratic Database*. VLDB 2004 | [原文] | 事后审计；带版本和时间的证据重建 |
| Motwani, Nabar, Thomas. *Auditing SQL Queries*. ICDE 2008 | [原文] | 事后批量联合审计 |
| Brodsky, Farkas, Jajodia. *Secure Databases: Constraints, Inference Channels, and Monitoring Disclosures*. IEEE TKDE 2000 | [原文] | 单用户逻辑型累积推断监控 |
| Snodgrass, Yao, Collberg. *Tamper Detection in Audit Logs*. VLDB 2004 | [原文] | 哈希链审计日志 |
| Kenthapadi, Mishra, Nissim. *Simulatable Auditing*. PODS 2005；JCSS 2013 | [书目] | "拒绝本身会泄露"、可模拟审计。命题 L 与 E-C3a 的思想来源，**必须引用** |
| Wong, Fu, Wang, Pei. VLDB 2007 | [原文] | 攻击者知道匿名化算法后可以推断更多信息 |
| Haeberlen, Pierce, Narayan. USENIX Security 2011 | [原文] | 差分隐私系统中的预算、拒绝和时间侧信道 |
| Imieliński, Lipski. *Incomplete Information in Relational Databases*. JACM 1984 | [书目] | 确定答案语义：四值审计的数学来源 |
| Kasiviswanathan, Smith（JPC 2014）；Kifer, Machanavajjhala（Pufferfish, TODS 2014） | [书目] | 后验比语义；ρ 上界**不是**我们的贡献 |
| CalBench（arXiv 2605.09823）；RECONS（arXiv 2610.16039）；AgentLeak（arXiv 2602.11510） | [摘要] | 按接收者的评测或暴露测量；内部通道泄露基准 |

## 3. 能力对比（概念比较，不比较数字）

| 能力 | Sum Leaks | OCELOT | PrivacyFlow | WS04 | CogniGuard V6 |
|---|---|---|---|---|---|
| 跨轮次累计 | 有（H） | 有（账本） | 规划时考虑 | 有（计数） | 有，账本按主体跨会话持久（ACCUM 为 REAL-HOST，n 很小） |
| 多主体联合观察 | CoDef 共享历史 | 全体并集，一个预算 | 按接收者分别处理 | c 个用户配额 | **所有规模 ≤ k 的子集逐一判定**（k = N 时与并集等价） |
| 概率推断 | 无 | 加性 min-entropy | LLM 模拟 | 无 | 精确的逐视图后验阈值（OFFLINE；单主体为 RUNTIME） |
| 选择本身泄露 | 未讨论 | 未找到 | 未讨论 | 不涉及 | 有理论（命题 L / V）和离线证据（E-V1）；运行时 B3 不可模拟，是已知缺口 |
| 验证实际交付 | 无 | 只检查账本是否被篡改 | 无 | 无 | D、H、C 三层证据，策略身份绑定 |
| 独立事后审计 | 无（LLM 评委只用于评测） | 无 | 无（同上） | 无 | 四值审计；在 A1、A2 下不会错放 |

## 4. 不能作为贡献的内容

- 并集式跨接收者状态；
- 事后审计与版本化证据；
- 哈希链日志；
- 按接收者检查；
- 用 MDP / LP 对偶 / 割平面建模；
- "拒绝会泄露"这一现象；
- ρ 后验比上界。
