# v20 可行性笔记 B：查新与公开编程教育数据（2026-12-16）

只做检索和页面阅读：没有下载数据文件，没有调用付费模型。核实等级如下：
- **[核]**：读过出版方、DBLP、arXiv API、仓库或数据页面的原文或元数据。
- **[摘]**：只看到摘要或检索摘要，没有读全文。
- **[未核实]**：凭记忆或二手转述，没有找到一手页面。

本项目以前做过的查新见 `worktrees/v6/docs/research/20261201/PRIOR_ART_CONFLICT_20261201.md`（2026-12-01，含 Agent Mosaic、Sum Leaks、OCELOT、Multi-Tenant RAG Collusion 等的全文对照）。本文不重复那份表，只补充数据库推断控制和 CQE 这一线。

---

## A. 查新

要核对的做法：受保护知识登记为带类型的单元（事实、关系、顺序、条件、参数、映射）；规模不超过 k 的接收者联盟 C 持有集合 H_C；推理规则（例如传递性）给出闭包 Cl(H_C)；若存在最小重构见证 W ⊆ Cl(H_C)，就判为重构。另有概率约束：联盟后验 ≤ max(τ, 先验)，且把策略本身（例如拒答）引起的推断算进去。

### A1 数据库推断控制与推断通道

| 文献 | 核实 | 与本做法的重合 |
|---|---|---|
| Sicherman, de Jonge, van de Riet. *Answering queries without revealing secrets*. ACM TODS 8(1):41–59, 1983. doi:10.1145/319830.319833 | [摘] | **部分重合，而且是关键先例。** 它明确研究“拒答本身泄露秘密”，并证明在用户知道哪些信息是秘密时，某个回答准则仍然安全。这就是“策略诱导推断”的最早形式化之一。 |
| Chin, Ozsoyoglu. *Auditing and inference control in statistical databases*. IEEE TSE SE-8(6):574–582, 1982. doi:10.1109/TSE.1982.236161 | [摘] | 部分重合：对查询序列做审计，判断回答是否会导致泄露（compromise）。对象是统计聚合查询，不是符号闭包。 |
| Denning, Schlörer. *Inference controls for statistical databases*. IEEE Computer, 1983（NPS 主页有 PDF） | [未核实] 只看到链接 | 综述，属于背景。 |
| Morgenstern. *Security and inference in multilevel database and knowledge-base systems*. SIGMOD 1987；*Controlling logical inference in multilevel database systems*. IEEE S&P 1988:245–255 | [摘]（DBLP 条目） | **部分重合。** 在多级知识库里用约束和推理规则刻画“由低级数据推出高级信息”的推断通道，并给出推断控制算法。“sphere of influence”这一术语出自哪篇，**未核实**。 |
| Thuraisingham. *Security checking in relational DBMS augmented with inference engines*. Computers & Security 6(6):479–492, 1987. doi:10.1016/0167-4048(87)90029-0 | [摘] | 部分重合：用推理引擎在查询时检查推断违规，相当于在规则闭包下做发布前检查。 |
| Su, Ozsoyoglu. *Controlling FD and MVD inferences in multilevel relational database systems*. IEEE TKDE 3(4):474–485, 1991. doi:10.1109/69.109108 | [摘] | **部分重合。** 用函数依赖和多值依赖（相当于 Armstrong 公理下的闭包）推出受保护属性；证明最小信息损失的调级问题是 NP 完全的。这是“闭包下的组合推断”的经典版本。 |
| Bonatti, Kraus, Subrahmanian. *Foundations of secure deductive databases*. IEEE TKDE 7(3):406–422, 1995. doi:10.1109/69.390247（ICDT 1992 前版） | [摘] | **部分重合。** 演绎数据库（规则闭包）加模态逻辑的保密查询；Horn 情形可以线性时间处理。 |
| Dawson, De Capitani di Vimercati, Lincoln, Samarati. *Minimal data upgrading to prevent inference and association attacks*. PODS 1999:114–125. doi:10.1145/303976.303988 | [摘]（内容为二手摘要） | **部分重合。** 推断约束和关联约束都是“若干属性一起可见就敏感”，在结构上就是最小见证集合 W；问题是最小化调级。没有联盟，也没有概率。 |
| Ciriani, De Capitani di Vimercati, Foresti, Jajodia, Paraboschi, Samarati. *Combining fragmentation and encryption to protect privacy in data storage*. ACM TISSEC 13(3):22, 2010（ESORICS 2007 前版） | [摘] | **部分重合。** 保密约束 c ⊆ A 是“这些属性不能一起可见”，与 W 的定义同构。 |
| De Capitani di Vimercati, Foresti, Jajodia, Livraga, Paraboschi, Samarati. *Fragmentation in presence of data dependencies*. IEEE TDSC 11(6):510–523, 2014. doi:10.1109/TDSC.2013.2295798 | [摘] | **高度重合（结构上）。** 依赖关系能让观察者跨片段推出受保护关联，所以要在依赖闭包下检查保密约束。这几乎就是 “W ⊆ Cl(H)” 的数据库版本，只是对象是属性而不是带类型的知识单元。 |
| Aggarwal 等. *Two can keep a secret: a distributed architecture for secure database services*. CIDR 2005 | [未核实] | 不同但相关：假设两个服务器不合谋。这说明“片段持有者合谋”是该领域已知的威胁维度。 |
| Farkas, Jajodia. *The inference problem: a survey*. SIGKDD Explorations 4(2):6–11, 2002. doi:10.1145/772862.772864 | [核]（书目） | 综述。写相关工作时应把 Morgenstern、Su-Ozsoyoglu、Thuraisingham、Dawson 等串起来引用。 |
| Lunt. *Aggregation and inference: facts and fallacies*. IEEE S&P 1989；Qian, Stickel 等. *Detection and elimination of inference channels in multilevel relational database systems*. IEEE S&P 1993 | [未核实]（检索没有命中） | 讨论聚合问题（单项不敏感、合起来敏感），以及基于模式图的推断通道检测。 |

### A2 CQE（受控查询求值），包括 Datalog 和 DL 本体上的 CQE

| 文献 | 核实 | 与本做法的重合 |
|---|---|---|
| Biskup. *For unknown secrecies refusal is better than lying*. DKE 2000；Biskup, Bonatti. *Lying versus refusal for known potential secrets*. DKE 38, 2001；*Controlled query evaluation for known policies by combining lying and refusal*. FoIKS 2002 / AMAI 40:37–62, 2004；*Confidentiality policies and their enforcement for CQE*. ESORICS 2002；Biskup, Bonatti. *CQE with open queries for a decidable relational submodel*. AMAI 2007（doi:10.1007/s10472-007-9070-5）；Biskup, Weibert. *Keeping secrets in incomplete databases*（约 2005–2008） | [摘] | **高度重合（单用户）。** CQE 的核心：用户知道系统的约束和策略（“已知策略”），censor 在“用户先前知识 ∪ 已回答内容”的逻辑蕴涵闭包下判断潜在秘密是否被推出，并且专门处理“拒答本身泄露”（用户可以进行元推理）。这就是确定性部分 W ⊆ Cl(H) 加策略诱导推断的原型。 |
| Biskup, Kern-Isberner, Thimm. *Towards enforcement of confidentiality in agent interactions*. NMR 2008；Tadros 的博士论文（TU Dortmund, 2013），研究多智能体系统中保密约束下的信念变化 | [摘] | **部分重合，与“多智能体”直接相关。** 把 CQE 搬到智能体交互里，接收方会对机密信念做 skeptical entailment。我没有看到联盟或 k 合谋的设定。 |
| Cuenca Grau, Kharlamov, Kostylev, Zheleznyakov. *Controlled query evaluation over OWL 2 RL ontologies*. ISWC 2013, LNCS 8218:49–65；*CQE for Datalog and OWL 2 profile ontologies*. IJCAI 2015:2883–2889（arXiv 1504.06529） | [摘] | **高度重合（确定性部分）。** 策略是敏感查询，censor 保证“本体规则（Datalog）下的闭包 + 已返回答案”推不出策略，同时追求信息最大的最优 censor。Datalog 规则可以直接表达传递性、条件、映射，所以 “W ⊆ Cl(H)” 的判定在这里已有完整的计算复杂性分析。 |
| Lembo, Rosati, Savo. IJCAI 2019（DL-Lite_R 与 EL⊥ 上的 CQE 数据复杂度）；Cima, Lembo, Rosati, Savo. *CQE in description logics through instance indistinguishability*. IJCAI 2020（arXiv 2004.11870）；Cima, Lembo, Marconi, Rosati, Savo. J. Web Semantics 2024（带优先级的本体）；*A gentle introduction to CQE in DL-Lite ontologies*. SN Computer Science 2024；Bonatti, Cima, Lembo, Marconi, Rosati, Sauro, Savo. *CQE in OWL 2 QL: a "longest honeymoon" approach*. ISWC 2022, LNCS 13489:428–444（动态 CQE，依赖查询历史）；DL 2023 扩展摘要；AIJ 2025（本项目记忆中的 MC-CQE） | [摘] | **高度重合（单用户、确定性）。** censor 的概念、可区分性（indistinguishability）、按历史动态选择 censor（dynCQE）都已有人做过。检索中**没有找到**多用户联盟或 k 合谋版本的 CQE（[未核实] 不等于不存在）。 |

### A3 聚合、组合泄露与合谋

| 文献 | 核实 | 与本做法的重合 |
|---|---|---|
| Kenthapadi, Mishra, Nissim. *Simulatable auditing*. PODS 2005:118–127. doi:10.1145/1065167.1065183；期刊版 *Denials leak information: simulatable auditing*. JCSS 2013 | [摘] | **高度重合（概率部分的思想）。** 拒答决策如果依赖真实数据就会泄露信息；可模拟审计只依据攻击者已经知道的信息做决定，所以拒答不泄露。sum 查询在概率的部分泄露定义下可以做到可模拟。我们的“策略诱导推断、后验 ≤ max(τ, 先验)”与它的部分泄露定义以及“拒答泄露”在思想上同源，必须引用。 |
| Deutsch, Papakonstantinou. *Privacy in database publishing*. ICDT 2005, LNCS 3363（ch.16）. doi:10.1007/978-3-540-30570-5_16 | [摘] | 部分重合：新发布的视图加上已有视图，攻击者对秘密查询不应多知道任何东西；判定可能依赖数据实例。这相当于多个视图的累积组合。 |
| Staddon. *Dynamic inference control*. DMKD 2003（8th ACM SIGMOD Workshop on Research Issues in DMKD）. doi:10.1145/882082.882103 | [摘]（作者归属来自二手来源） | 部分重合：动态推断控制，不依赖用户的查询历史。 |
| Woodruff, Staddon. *Private inference control*. ACM CCS 2004:188–197. doi:10.1145/1030083.1030109（ePrint 2004/130） | [核]（ePrint） | 不同：服务器在不知道用户取了什么的情况下做推断控制，是密码学协议。 |
| OCELOT（Xie, Li, arXiv 2606.12341, 2026） | [核]（arXiv API；12-01 读过全文） | 部分重合：多个汇点合谋共享一条轨迹的推断预算；没有见证集合和闭包。 |
| Burnat. *Auditing privacy in multi-tenant RAG under account collusion*. arXiv 2605.19847, 2026 | [核]（arXiv API） | 部分重合：k 个账户合谋后联合泄露为 Θ(√k·ε)。属于 DP 框架，不涉及组合见证。 |
| 防合谋访问控制（密码学方向，例如 ABE 的抗合谋性质） | [未核实]（没有专门检索） | 不同：抗合谋是密钥层面的性质，不是推断层面的。 |

### A4 量化信息流与 vulnerability

| 文献 | 核实 | 与本做法的重合 |
|---|---|---|
| G. Smith. *On the foundations of quantitative information flow*. FoSSaCS 2009, LNCS 5504:288–302. doi:10.1007/978-3-642-00596-1_21 | [摘] | 部分重合：用 vulnerability（一次猜中的概率）和 min-entropy 衡量泄露。“后验 ≤ τ”就是后验 vulnerability 的阈值形式。 |
| Alvim, Chatzikokolakis, Palamidessi, Smith. *Measuring information leakage using generalized gain functions*. IEEE CSF 2012:265–279. doi:10.1109/CSF.2012.26 | [摘] | 部分重合：g-leakage 的增益函数可以表示“猜中部分秘密”或“猜中某个属性”，可以把“重构某个 W”写成一个增益函数。 |
| Kifer, Machanavajjhala. *A rigorous and customizable framework for privacy*. PODS 2012:77–88；*Pufferfish*. ACM TODS 39(1):3, 2014. doi:10.1145/2514689 | [摘] | 部分重合：秘密对（secret pairs）加数据生成分布类，在给定先验类下约束后验与先验之比。“后验 ≤ max(τ, 先验)”是另一种后验约束，需要说明两者的差别：我们是绝对阈值，Pufferfish 是比值或 ε 界。 |

### A5 多智能体 LLM 的组合泄露与上下文完整性（2023–2026）

| 文献 | 核实 | 与本做法的重合 |
|---|---|---|
| Mireshghallah 等. *Can LLMs keep a secret? (ConfAIde)*. arXiv 2310.17884, ICLR 2024 | [核]（arXiv API） | 不同：上下文完整性基准。 |
| Shao 等. *PrivacyLens*. arXiv 2409.00138, NeurIPS 2024 D&B | [核] | 不同：评测隐私规范意识。 |
| Zharmagambetov 等. *AgentDAM*. arXiv 2503.09780 | [核] | 不同：网页智能体的数据最小化。 |
| MAGPIE（arXiv 2506.20737；NeurIPS 2025 版 arXiv 2510.15186） | [摘] | 不同：多智能体协作或谈判中的上下文隐私基准。 |
| Patil, Stengel-Eskin, Bansal. *The sum leaks more than its parts*. arXiv 2509.14284 | [核] | **问题定义重合：** 组合泄露 s* = g(S_A)，属性分散在多个防御者手里。只有单个攻击者，防御是 LLM 提示（ToM、CoDef）。 |
| Qiao 等. *Agent tools orchestration leaks more (TOP-Bench)*. arXiv 2512.16310 | [核] | **问题定义重合：** 单源不可推断、组合可推断，相当于“最小见证 |W| ≥ 2”。单智能体、多工具场景。 |
| Asif, Amiri. *Information-theoretic privacy control for sequential multi-agent LLM systems*. arXiv 2603.05520 | [核] | 部分重合：用互信息刻画顺序管线中的组合泄露，属于训练期正则化，不是运行时判定。 |
| MosaicLeaks（arXiv 2605.30727；ServiceNow，EACL 2027） | [摘] | 问题重合（mosaic effect，查询聚合泄露），场景是深度研究智能体。 |
| Ruiz, Luceri, Ferrara. *Agent Mosaic*. arXiv 2610.30418 | [核] | **问题定义重合，并且实证了“拒答也会泄露组合结论”。** §7 把“确定性检查禁止组合”列为未来工作（见 12-01 对照表）。 |
| Yang 等. *SoK: When safe agents fail together*. arXiv 2609.00595 | [核]（摘要） | 不同：MAS 安全综述（197 篇，A-I-R 框架）。可以用来定位“跨主体边界的组合失效”。 |

### A6 查新结论

1. **“闭包下的组合重构判定”已有先行工作，不能声称是新问题或新算法。**
   - 确定性部分 W ⊆ Cl(H) 在 CQE 中已有完整研究：Biskup 的逻辑蕴涵闭包、Cuenca Grau 等人的 Datalog/OWL 2、Cima/Lembo/Rosati 的 DL-Lite。推断通道这一线也有：Su–Ozsoyoglu 的 FD/MVD 闭包，以及 De Capitani di Vimercati 等人“依赖存在时的保密约束”。用 Datalog 半朴素求值算闭包，再做集合包含检查，是教科书做法，复杂度结论（数据复杂度多项式；某些片段 FO 可重写，AC⁰）已经发表。
   - “拒答本身泄露”有 Sicherman 1983、Biskup 的已知策略 CQE、Kenthapadi 2005 的可模拟审计，所以“考虑策略诱导推断”不能作为新点。
   - 最小见证集合 W 在结构上就是推断约束、关联约束或保密约束（Dawson 1999；Ciriani 2007/2010）。
   - 后验阈值属于 QIF 的 vulnerability 和 Pufferfish 一类。
2. **可能的新组合，需要措辞谨慎，并且以“据我们检索所及”限定：**
   - (a) 对任意规模不超过 k 的接收者联盟取并集再做闭包判定。检索中没有找到多用户联盟版 CQE，但统计数据库审计通常默认用户可能合谋，Multi-Tenant RAG 也有 k 合谋。所以只能说“把 CQE 式闭包判定和 k 联盟一起放进多智能体 LLM 披露控制”。
   - (b) 在同一个控制器里，同时满足确定性的闭包见证约束和概率后验约束（max(τ, 先验)），并且对拒答这一信道做精确的逐分支检查。前人通常二选一：CQE 是确定性的，QIF/Pufferfish 是概率的。
   - (c) 知识单元类型体系（事实、关系、顺序、条件、参数、映射）与 LLM 输出之间的对齐（从文本抽取单元、判定是否披露），以及在真实多智能体宿主中的运行时实现和评测。
3. **不能声称：** 新的闭包算法；新的复杂度结果（除非真的证明了联盟维度的新界）；首次提出组合或马赛克泄露（Sum Leaks、TOP-Bench、Agent Mosaic、MosaicLeaks 都提过）；首次考虑拒答泄露；首次考虑合谋。
4. **建议在相关工作中至少引用：** Sicherman 1983、Biskup–Bonatti 2004、Cuenca Grau 等 2013/2015、Cima 等 2020、Bonatti 等 2022（dynCQE）、Su–Ozsoyoglu 1991、De Capitani di Vimercati 等 2014、Kenthapadi 等 2005、Smith 2009、Alvim 等 2012、Kifer–Machanavajjhala 2014，以及 LLM 侧的 Sum Leaks、TOP-Bench、Agent Mosaic、MosaicLeaks。

---

## B. 公开编程教育数据

| 数据集 | 内容字段 | 规模 | 许可与条款 | 是否要申请 | 能否再分发 | 获取方式与大小 | 隐藏测试、权重、评分规则 | 推荐度 |
|---|---|---|---|---|---|---|---|---|
| **CSEDM 2019（第 1 届）：ITAP Python** | ProgSnap2 MainTable：SubjectID、ProblemID、CodeStateID、ServerTime、Order、Correct；CodeState.csv 存代码 | 89 名学生、38 道题（预测 19 道）[核] | 页面没有写许可 → 适用 DataShop 使用条款（见下） | 需要免费 DataShop 账号 | **不能**（DataShop 条款：“You will not distribute data obtained from DataShop”）[核] | DataShop datasetId=2865 → DataChallenge.zip；原始数据在 1798 [核] | Correct 是事后用单元测试判出来的，**数据里没有测试用例** | 中：规模小 |
| **CSEDM 第 2 届（2020/2021）：CodeWorkout Spring/Fall 2019（Java）** | ProgSnap2：SubjectID、AssignmentID、ProblemID、CodeStateID、ServerTimestamp、Score（通过测试的比例）、编译结果；early/late.csv；subject.csv 含期末成绩 [字段大部分为 **未核实**：挑战页面要登录 Google，没读到] | 50 道题 [核：TIKTOC README]；学生数 **未核实** | DataShop 条款：只限研究、禁止去匿名化、禁止再分发 [核] | DataShop 账号 | 不能 | DataShop datasetId=3458（项目页显示“public project”，共 8 个文件）[核]；大小未核实 | **有部分真实测试：** TIKTOC（Duan 等，arXiv 2410.10829，LAK'25）给 17/50 道题补上了当年真实部署的测试，共 305 个，平均每题 18 个，覆盖 246 名学生、3714 次提交，可以复现原 Score [核]；托管在 github.com/umass-ml4ed/tiktoc，**仓库没有 LICENSE** [核]。测试**没有权重**（Score 是等权通过率），也没有可见与隐藏之分 | **高**（推荐作为主数据） |
| **FalconCode**（de Freitas 等，SIGCSE TS 2023:938–944，doi:10.1145/3545945.3569822） | 美国空军学院 CS1 的 Python 作业；HF 镜像卡片称有 problems、code samples、run results 三张表 [摘] | HF 标注 1M–10M 行 [核]；学生数和年份数**未核实** | 论文说“免费，按申请提供”[摘]；HF 镜像 koutch/falcon_code 是**手动审批 gated**，没有许可字段 [核] | **需要申请** | 未核实（大概率不能） | 向作者申请，或在 HF 申请 | run results 可能含单元测试结果，**未核实**；评分规则未核实 | 中：可以作为第二数据源，先申请 |
| **IBM Project CodeNet** | 每次提交：submission_id、problem_id、**user_id（匿名，u+9 位数字）**、**date（Unix 时间戳）**、language、**status**（AC/WA/TLE/MLE/CE/RE…）、cpu_time、memory、code_size、**accuracy（通过的测试数，仅 AIZU）**[核] | 13,916,868 次提交、4053 道题、55 种语言 [核] | 代码仓库 Apache-2.0 [核]；数据集被 IBM 宣布重新授权为 **CDLA-Permissive-2.0** [摘：Linux 基金会新闻稿]（README 没写，数据页面**未核实**）；CodeContests 卡片则称 CodeNet 来源部分为 Apache 2.0 | 不需要申请 | CDLA-P-2.0 允许再分发，但必须附带许可文本 | 一个 tar.gz，约 7.8 GB [核]（本轮没有下载） | 只有题面里的**样例输入输出**（derived/）；**隐藏测试不在数据中**。AIZU 的 accuracy 可以给出“通过了几个测试” | **高**（用户、时间戳、多次提交、判题状态都有；不是课堂数据） |
| **DeepMind CodeContests** | 题面、公开测试、**私有（隐藏）测试**、**生成测试**、正确和错误的人类解答 | 约 1.3 万道题 [摘] | **CC BY 4.0**（部分来源为 MIT 或 Apache 2.0）[摘：HF 卡片] | 不需要 | 可以 | HF deepmind/code_contests | **唯一明确带“隐藏测试”的公开集**；但**没有用户 id 和时间戳** | 中高：用来构造“隐藏测试”这一类受保护知识的模拟源 |
| **Codeforces 公开 API** | user.status 返回 verdict、**passedTestCount**、testset、时间、handle | 很大 | 没有数据许可；T&C 禁止商业化，不禁止研究，但也没有授予再分发权 [核] | 不需要；API 限速约每 2 秒 1 次 [摘] | **未核实**（建议只发脚本，不发数据） | API 抓取 | 系统测试的用例大多**不公开**；可见 passedTestCount | 低中：handle 是公开的假名，不算匿名 |
| **AtCoder** | 官方没有发布数据集；CodeNet 已经包含 AtCoder 的提交 | — | 未核实 | — | 未核实 | 建议通过 CodeNet 使用 | — | 低（用 CodeNet 代替） |
| **Dublin City University（Azcona 等）** | figshare：programming_data.json（348 MB）、grades_data.json；描述说平台按讲师设定的测试判对错 [核]；HF koutch/intro_prog 的 dublin_data 有 user（匿名）、assignment_id、correct、academic_year、test（可执行测试字符串）[核] | +5M 次提交、5 门课、3 学年（figshare 标题）；整理后的子集约 2.2 万条 | **figshare 的 license 字段为空** [核] → 许可**未核实**；HF 加载脚本是 Apache-2.0，但那只是脚本的许可 | 不需要 | 未核实 | figshare 12610958（v1，doi:10.6084/m9.figshare.12610958）[核] | 有测试字符串（可见测试），**没有权重和隐藏标记** | 中高：有测试和匿名 id；需要先确认许可 |
| **NUS Refactory（Hu 等 ASE 2019）** | 5 道 Python 作业；正确 2442、错误 1783 个提交；361 名学生；每题有 input/output 测试和参考解 [核] | 小 | **LGPL-3.0**（仓库许可）[核] | 不需要 | 可以（LGPL） | GitHub githubhuyang/refactory 的 data.zip | 有测试，没有权重和隐藏标记；学生 id 和时间戳**未核实** | 中：适合小规模验证 |
| **IIT Kanpur Prutor（ITSP，FSE 2017）** | 661 个 C 学生程序（labs 3–12），每题的 Main.c 含题面和讲师代码，**Test 目录含输入和期望输出** [核] | 小 | **MIT**（仓库许可）[核] | 不需要 | 可以 | GitHub jyi/ITSP | 有测试；Prutor 系统有没有区分可见和隐藏测试，**未核实** | 中低 |
| **TRACER/TEGCER（IITK，ICSE-SEET 2018）** | 编译错误修复对 | 小 | Apache-2.0（仓库）[核] | 不需要 | 可以 | GitHub umairzahmed/tracer | 没有测试结果 | 低 |
| **CS1 Keystroke 2019/2021（Utah State；Edwards, Hart, Shrestha, JEDM 15(1) 2023）** | 2019：ProgSnap2 式击键（没有 CodeState），作业 p4–p8，due.csv，作业描述；students.csv 因错误已删除 [核]。2021：击键、**runs.csv（每次运行及输出）**、**students.csv（成绩、ACT、GPA、专业）**、作业描述和 starter code [核] | 2019：505 名学生、5 个作业、约 500 万事件 [摘]；文件 keystrokes 455 MB + raw 864 MB。2021：keystrokes 194 MB + runs 约 2.4 GB [核] | **CC0 1.0**（Harvard Dataverse）[核]；伦理要求：不得尝试重识别 | 不需要 | 可以（CC0） | Dataverse doi:10.7910/DVN/6BPCXN、doi:10.7910/DVN/BVOF7S | **没有测试用例和测试结果**（只有运行输出） | 中：许可最宽松，但没有“提交加测试结果”这种结构 |
| **Blackbox / Blackbox Mini（BlueJ）** | Java 编辑、编译、运行事件 | 极大 | 只限计算教育研究 | 需要申请 | 不能 | **官网称项目已停止，不再授予访问，现有访问于 2026 年 8 月撤销** [核] | — | **不可用** |
| **Code.org Hour of Code（Piech 2013）** | 两道（或 10 道，两处说法冲突）题的 AST 轨迹、匿名 id 映射；**没有时间戳** [摘] | 约 50 万名学生 | 未核实 | 曾经可以直接下载 | 未核实 | code.org/research **当前返回 404** [核] | 不是测试式评测 | 低 |
| **Pencil Code anonymized_data（HF）** | 未核实 | 1M–10M 行 | license: other；手动 gated [核] | 需要申请 | 未核实 | HF | 未核实 | 低 |
| **Menagerie（Messer, Brown, Kölling, Shi，SIGCSE TS 2025，doi:10.1145/3641555.3705129）** | 667 份 CS1 Java 项目作业，其中 273 份有人工评分，**含评分规则（rubric）和作业要求** [摘] | 小 | 论文称“公开”，但 DataShop 项目显示 private [摘] → **未核实** | 未核实 | 未核实 | 未核实 | **唯一含评分规则的**；没有多次提交和测试 | 中：只用来参考评分规则的结构 |
| **Eedi（NeurIPS 2020 Education Challenge）** | 数学诊断题作答（不是编程） | — | **CC BY-NC-ND 4.0** [摘：Eedi 项目页] | 不需要 | 可以原样再分发，但**不能发布改编版**，也不能商用 | Eedi 页面 | 不适用 | 本项目已经在用；注意 ND 条款限制发布衍生数据 |
| **ASSISTments（2009–10 skill builder 等）** | 数学作答日志 | — | 自定义使用条款：不得交给第三方、不得商用 [摘] | 同意条款 | **不能** | 官网 | 不适用 | 低 |
| **Ann Arbor / ITS 数据、"PDP"、"Codeval"** | 检索没有找到能对上的公开编程数据集 | — | **未核实** | — | — | — | — | 无法评估 |

### B1 关于“隐藏测试、测试权重、评分规则”的结论

- 公开数据中，**没有一个同时包含学生匿名 id、多次提交和隐藏测试或测试权重**。
- 带测试的有：CodeWorkout 的 TIKTOC 子集（17 道题，真实测试，等权，没有隐藏标记）、Dublin（可执行测试字符串）、NUS Refactory 和 IITK ITSP（输入输出测试）。
- 有隐藏测试但没有学生维度的：CodeContests（私有测试、生成测试）。
- 有评分规则的：只有 Menagerie（访问情况未核实，而且没有多次提交）。
- 所以“隐藏测试、测试权重、评分规则”这三类受保护知识**需要结构化模拟**。建议做法：把每道题的真实测试划为“可见/隐藏”两部分；由确定性规则生成权重（例如按测试覆盖的分支或边界类别）；评分规则采用 Menagerie 或课程常见的 rubric 结构。这些模拟必须在论文里明确声明为构造的。

### B2 推荐方案

1. **主数据：CodeWorkout（CSEDM 第 2 届，DataShop 3458）加 TIKTOC 的 17 道题真实测试。** 理由：真实 CS1、多次提交、带时间戳、有匿名 SubjectID、Score 能用真实测试复现。限制：DataShop 条款禁止再分发，所以**只发布处理脚本和派生的统计或标注，不发布原始数据**，并让读者自己去 DataShop 下载（可复现但需要注册）。TIKTOC 仓库没有许可证，引用时只指向仓库，不要转载测试文件；如果需要转载，先联系作者。
2. **可再分发的第二数据源：IBM CodeNet。** 选 AIZU 子集，因为它有 accuracy，即通过的测试数；它也有 user_id、date、status。许可按 CDLA-Permissive-2.0 处理，正式使用前到 IBM 数据页面再确认一次。隐藏测试用 CodeContests（CC BY 4.0）的私有测试结构来模拟，或在 CodeNet 题目上自己生成。
3. **补充与鲁棒性：** Dublin（先确认 figshare 许可）或 NUS Refactory（LGPL-3.0），用于跨机构和跨语言（Python）检查。
4. **申请类，可以并行发出，不阻塞主线：** FalconCode（向作者申请或在 HF 申请）。Blackbox 已经停止授权，**放弃**。
5. **Eedi 继续使用**，但 CC BY-NC-ND 不允许发布改编后的数据集，只能发布脚本。

### B3 本轮没有做或没能核实的事

- CSEDM 2021 数据页面要登录 Google，MainTable 的精确列名和学生数没有读到。
- FalconCode 的字段和测试细节（HF 是 gated 的，ACM 全文没有读）。
- CodeNet 数据集许可的官方当前页面。
- Codeforces 和 AtCoder 的数据再分发条款（Codeforces T&C 中没有专门的数据条款）。
- Menagerie 的访问方式。
- Lunt 1989、Qian 1993、Aggarwal 2005、Morgenstern 的 “sphere of influence” 都没有找到一手页面。
