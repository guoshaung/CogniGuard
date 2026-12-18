# 真实数据 / 基准 / 外部基线 文献核实（v29_cgc privacy_real）

核实日期：2026-12-18。只读官方网页、论文摘要或全文、仓库 README/LICENSE、Crossref 元数据。没有下载任何数据集文件，没有注册账号，没有接受任何协议，没有调用付费 API。
DOI 一栏只写在 doi.org 上实测能解析（返回 302 跳转到出版方）、且 Crossref 标题和作者对得上的 DOI。"未核实"表示没有在一手来源中确认。

本文控制器（作为参照）：对每个输出 u，后验上限 V1(post|u) = max_s p(s|u) ≤ max(τ, V1(pre))；在先验已知时，这些约束对机制 p(u|y) 是线性的，因此"在逐输出后验上限下最大化效用"是一个 LP。

---

## 1. OULAD（Open University Learning Analytics Dataset）

| 项 | 核实结果 | 来源 |
|---|---|---|
| 论文 | Kuzilek, Hlosta, Zdrahal, "Open University Learning Analytics dataset", *Scientific Data* 4:170171, 2017-11-28 | PMC5704676；Crossref |
| DOI | 10.1038/sdata.2017.171（doi.org 可解析）；UCI 条目 DOI 10.24432/C5KK69（可解析，跳到 archive.ics.uci.edu/dataset/349）；论文中的 Figshare 数据引用为 10.6084/m9.figshare.5081998.v1（**doi.org 解析未核实**） | doi.org 实测 |
| 许可证 | **CC BY 4.0**：论文原文写明数据以 "under a CC-BY 4.0 license" 发布；UCI 条目也标 CC BY 4.0。元数据文件为 CC0 | PMC 全文；UCI 页 |
| 官方页 | analyse.kmi.open.ac.uk/open_dataset 现在 301 跳转到 research.stem.open.ac.uk/ouanalyse/，数据页为 …/ouanalyse/dataset/，提供 anonymisedData.zip 直链。页面**没有提到注册或协议**。新官方页本身没有写许可证（以论文和 UCI 为准） | 官方页实测 |
| 其他获取方式 | UCI（CSV）；R 包 `jakubkuzilek/oulad`（GitHub README 写"over 30,000 students"，仓库页没有显示许可证） | 论文；GitHub |
| 规模 | studentInfo 共 32,593 行（论文称 32,593 名学生，按行即注册记录数）；7 个 module（4 个 STEM、3 个社科），22 个 module-presentation，时间为 2013–2014 年；presentation 代码 B 表示 2 月开课，J 表示 10 月开课 | 论文；官方页 |
| 去重后的唯一学生数 | 常见说法是 28,785，**未核实**（论文没有给出）。论文用 num_of_prev_attempts 和 is_banked 暗示同一学生可以重复修课 | — |
| 表与行数 | studentInfo 32,593；courses 22；studentRegistration 32,593；assessments 206；studentAssessment 173,912；studentVle 10,655,280；vle 6,364 | 论文 |
| 关键字段 | studentInfo：code_module, code_presentation, id_student, gender, region, highest_education, imd_band, age_band, num_of_prev_attempts, studied_credits, disability, final_result。studentAssessment：id_assessment, id_student, date_submitted, is_banked, score（0–100，低于 40 为 Fail；未提交则无记录；期末考试成绩通常缺失）。studentVle：code_module, code_presentation, id_student, id_site, date, sum_click（每人每资源每日点击数）。assessments：assessment_type（TMA/CMA/Exam）, date（截止日）, weight | 论文 |
| final_result 取值 | 论文只明确写出退课学生为 "Withdrawal"。常见的四值 {Distinction, Pass, Fail, Withdrawn} **未从官方来源核实**（包括实际字符串是 Withdrawn 还是 Withdrawal） | 论文 |
| date 语义 | 所有时间都换算成相对 presentation 开始日的天数（不是日历日期）；studentVle.date 是交互日；assessments.date 是截止日，期末考试缺失时假定在最后一周 | 论文 |
| 人口学敏感字段 | gender、region、highest_education、imd_band、age_band、disability 都存在。其中 age_band、imd_band 经过泛化；对准标识符（gender、IMD、教育、年龄、地区、残障）做了 k=5 的 k-anonymity（ARX 3.2.1），抑制上限 20% | 论文 |

**对本文的用途**：有真实标签（final_result、score），可以从真实数据中估出先验 p(final_result) 和条件分布 p(片段 | final_result)，例如按 module-presentation 分层后的点击量分箱、作业分数分箱、人口学字段，从而构造**有限世界模型**。多接收者可以自然地切分为"导师看作业分数""平台看 VLE 点击""行政看人口学字段"。

## 2. UCI Student Performance

| 项 | 核实结果 | 来源 |
|---|---|---|
| 论文 | P. Cortez, A. Silva, "Using data mining to predict secondary school student performance", FUBUTEC 2008, pp. 5–12, EUROSIS, ISBN 978-9077381-39-7（**无 DOI**；全文在 UMinho 仓库 repositorium.uminho.pt/handle/1822/8024 开放获取） | 检索结果；UMinho |
| UCI 条目 | archive.ics.uci.edu/dataset/320；DOI 10.24432/C5TG7T（doi.org 可解析） | UCI；doi.org |
| 许可证 | **CC BY 4.0**（UCI 条目） | UCI |
| 注册/协议 | UCI 页面直接下载 zip，没有看到注册要求 | UCI |
| 规模 | 论文原文：Mathematics 395 条，Portuguese 649 条（"Mathematics (with 395 examples)"）；数据来自 2005–2006 学年 Alentejo 地区两所公立学校，问卷 788 份，因无法与成绩单匹配丢弃 111 份。UCI 元数据只列 649 条、30 个特征 | 论文全文 |
| 成绩字段 | G1、G2（第 1、2 期）、G3（期末），均为 0–20 分；论文的二分类定义为 "pass if G3≥10"；另有五级分类和回归任务 | 论文；UCI |
| 人口/家庭字段 | school, sex, age, address, famsize, Pstatus, Medu, Fedu, Mjob, Fjob, reason, guardian, famsup, famrel, Dalc/Walc（饮酒）, romantic, health, absences, failures 等 | UCI；论文 Table 1 |
| 两门课的重叠与缺 ID | 随 zip 附带的 student.txt 写有 "several (382) students that belong to both datasets"；merge 脚本 student-merge.R 用 13 个属性（school, sex, age, address, famsize, Pstatus, Medu, Fedu, Mjob, Fjob, reason, nursery, internet）做 join，注释为 "382 students"。**没有学生 ID**，所以这个匹配是启发式的。UCI 网页本身没有提到 382 | CMU 镜像的 student.txt；rdrr.io 上的 student-merge.R 镜像（均为第三方镜像，与官方 zip 是否逐字一致**未核实**） |

**对本文的用途**：样本小，但字段全为离散或可离散化，适合构造**完全可枚举的有限世界模型**：先验取 p(G3 及格)，条件分布取家庭/人口学/缺勤/G1/G2 各片段。注意两点：(1) G1、G2 与 G3 强相关，一旦披露几乎就决定了后验；(2) 因为缺 ID，不能把 mat 和 por 当作同一学生的两门课使用，除非接受 382 人的属性 join。

## 3. SynthPAI

| 项 | 核实结果 | 来源 |
|---|---|---|
| 论文 | Yukhymenko, Staab, Vero, Vechev, "A Synthetic Dataset for Personal Attribute Inference"，**NeurIPS 2024 Datasets & Benchmarks Track**（neurips.cc poster 97872 页面确认属于该 track）；arXiv 2406.07217，v2 于 2024-11-04 | arXiv；neurips.cc |
| DOI | 10.48550/arXiv.2406.07217（doi.org 可解析）；会议论文 DOI 未核实 | doi.org |
| 代码/数据 | github.com/eth-sri/SynthPAI；HF：huggingface.co/datasets/RobinSta/SynthPAI | README |
| 许可证 | GitHub 仓库 LICENSE 为 **MIT**（已直接读取）。HF 数据卡的许可证：检索摘要称是 cc-by-nc-sa-4.0，但本机无法访问 HF，**未核实**。两者可能不一致，正式使用前需要以 HF 数据卡为准 | GitHub；HF 未核实 |
| 规模 | 300 个合成 profile，103 个 thread，7,823 条评论；仓库另有 294 个 profile 的模型推断结果文件 | arXiv HTML；README |
| 属性 | 8 类：age, sex, income level, location, birthplace, education, occupation, relationship status；难度分为 1–5 级 | arXiv HTML |
| 标签 | 先由 GPT-4 给评论打标（4,748 个），再由人工逐条审核、修正并标注难度，得到 4,730 个人工核验的评论级标签；聚合到 profile 级后，只保留与 profile 真值一致的，剩 1,110 个核验后的 profile 级标签。每条评论都对应一个带真值属性的合成 profile | arXiv HTML |
| 运行是否需要 LLM | 读数据不需要；重新生成数据、打标签、做属性推断需要 OpenAI/Anthropic/Together 等 API 或 HF 模型 | README |
| 多接收者设置 | **可以构造**：同一 profile 的评论分散在多个 thread 中，可以按 thread 或随机把评论分给 k 个接收者。但"后验"需要一个推断模型（LLM 或本地分类器）来给出，**不是可枚举的有限世界**；而且属性是合成 profile 的真值，不是真实人的真值 | 推论 |

## 4. 多轮 / 多接收者隐私基准

| 基准 | 存在与出处 | 评估对象 | 真实标签 | 许可证 | 是否依赖 LLM |
|---|---|---|---|---|---|
| **PrivacyLens**（Shao et al.） | arXiv 2409.00138；NeurIPS 2024 D&B（仓库描述）；github.com/SALT-NLP/PrivacyLens；HF SALT-NLP/PrivacyLens | 情境完整性规范意识，以及 agent 最终动作中的**敏感信息泄露**（leakage rate + helpfulness）。数据为 493 个 seed（5 元组规范），扩展成 vignette 和 trajectory | 规范层标签（来自法规、文献、众包），没有个人属性真值 | MIT（GitHub API） | 是：被测对象是 LM；评测脚本需要 GPT/Claude key 或本地模型 |
| **ConfAIde**（Mireshghallah et al.） | arXiv 2310.17884；ICLR 2024 Spotlight；github.com/skywalker023/confAIde | 情境完整性判断，分 4 层（敏感度、信息流期望、三方信息流控制、会议纪要应用） | 人工规范判断；不是属性推断 | 代码 MIT；项目网站 CC BY-SA 4.0；数据本身的许可证未单独标注 | 是（被测 LLM）。各层规模**未核实** |
| **CI-Bench**（Cheng et al., Google DeepMind） | arXiv 2409.13903 v1（2024-09-20）；摘要称约 44,000 个合成测试样本、8 个领域 | 情境完整性下 AI 助手对个人信息流的判断 | 合成 | **没有找到公开数据或代码**（arXiv 页无链接），未核实 | 是 |
| **AgentLeak** | 存在：arXiv 2602.11510（v3 于 2026-06-15）；IEEE Access 2026，DOI 10.1109/ACCESS.2026.3704541（可解析）；github.com/Privatris/AgentLeak | **多智能体**内部通道（输出、agent 间消息、工具、记忆、日志、产物共 7 个通道）中的敏感数据**泄露**；1,000 个场景，4,979 条已验证 trace | 合成场景；不是属性推断后验 | 仓库 LICENSE 文件为 MIT（GitHub API 报 NOASSERTION） | 复现需要 LLM API；trace 分析工具可本地运行 |
| **PersonalReddit**（Staab et al., "Beyond Memorization", ICLR 2024, arXiv 2310.07298） | 真实 Reddit 数据**没有公开发布**；只发布了 525 条人工标注的合成样例，以及代码（github.com/eth-sri/llmprivacy，MIT）。README 推荐改用 SynthPAI | 文本**个人属性推断**（PAI） | 真实版本不可得；合成版本有标签 | MIT | 是 |
| "Beyond Memorization" 的 PAI 设定 | 同上论文 | 单个攻击者 LLM 读一个用户的全部评论并推断 8 类属性，按难度分级打分 | — | — | 是。不是多接收者设定 |
| **MAGPIE** | arXiv 2510.15186（Juneja et al.，200 个任务）；早期版本 arXiv 2506.20737（158 个场景）；neurips.cc 2025 有页面，但属于主会还是 workshop **未核实** | **多智能体协作**中的情境隐私保持（私有信息是完成任务所必需的），用泄露率衡量 | 合成场景 | **没有找到公开代码或数据**，未核实 | 是 |
| **AgentDAM**（Zharmagambetov et al., Meta FAIR） | arXiv 2503.09780；NeurIPS 2025 D&B（根据检索到的 papers.nips.cc 链接，没有直接打开）；github.com/facebookresearch/ai-agent-privacy | Web agent 的**数据最小化**（不必要的敏感信息是否被泄露），基于 (Visual)WebArena 的 Reddit/GitLab/Shopping 环境 | 合成任务 | **CC BY-NC 4.0**（LICENSE 文件） | 是：需要 OpenAI key 和 WebArena docker 环境 |
| **PrivacyChecker** | Wang et al., "Privacy in Action…", arXiv 2509.17488，EMNLP 2025 Findings。这是一个**缓解方法**，配套基准为 PrivacyLens-Live（基于 MCP/A2A） | 基于情境完整性的泄露缓解 | — | 代码写的是 "will be made available"（aka.ms/privacy_in_action），是否已发布**未核实** | 是 |
| **PrivacyBench** | 有两个同名工作：(a) arXiv 2512.24848（对话式个性化 AI 秘密保持）；(b) PrivacyFlow 论文 arXiv 2610.40714 中的 agentic PrivacyBench。都只看过检索摘要，内容、许可证**未核实** | 秘密或情境泄露 | 未核实 | 未核实 | 未核实 |

**小结**：上述基准评估的都是 **PII/敏感信息泄露** 或 **情境完整性判断**，大多依赖 LLM 被测对象和 LLM 判分；只有 SynthPAI 和 PersonalReddit 的合成版本是**属性推断**。没有找到任何一个公开基准同时满足"多轮 + 多接收者 + 个人属性后验 + 真实标签"。

## 5. 可作为外部基线的已有方法

| 方法 | 出处 / DOI | 核心定义（已在一手来源核实的部分） | 与本文 LP 控制器的关系 | 公开代码 |
|---|---|---|---|---|
| **知识型安全策略**（Mardziel, Magill, Hicks, Srivatsa） | JCS 21(4) 2013，DOI 10.3233/JCS-130469（可解析）；CSF 2011 为会议版；扩展版 TR CS-TR-4978 | 跟踪查询者对秘密的信念；只要**存在任一可能输出**使修正后的信念对某个秘密值的概率超过 t，就拒绝整个查询。论文说明这等价于最坏情况条件 vulnerability 的上界（即条件 min-entropy 的下界）。用概率多面体做抽象解释 | **同类，可作正式基线**：同为逐输出的 max-后验阈值，并跟踪多轮信念。区别在于它是确定性的接受/拒绝整个查询，没有随机化的部分披露，也没有效用优化；阈值是固定的 t，而不是 max(τ, 先验)。在有限世界上可以直接精确实现为"全拒或全答"基线 | 论文提到有实现，但作者页、DRUM、GitHub 都**没有找到公开代码**（"Prob" 工具未找到） |
| **可模拟审计**（Kenthapadi, Mishra, Nissim） | PODS 2005, pp.118–127，DOI 10.1145/1065167.1065183（可解析） | 拒绝决定只依赖历史查询和回答，不依赖真实数据，所以拒绝本身不泄露信息；对 sum 查询给出概率性"部分泄露"定义下的可模拟审计 | **同类（拒绝式），可作基线**：对应"只用公开信息决定是否拒绝"的规则。本文控制器的决策如果只依赖先验，也满足可模拟性，可借此论证。它面向统计数据库的 sum/max 查询，需要改写到本文场景 | 未发现代码（理论论文） |
| **Privacy against statistical inference**（Calmon & Fawaz） | Allerton 2012, pp.1401–1408，DOI 10.1109/Allerton.2012.6483382（可解析）；arXiv 1210.2123 | 设计随机映射 p(u\|y)，在期望失真约束 E[d(Y,U)] ≤ Δ 下最小化泄露。(i) 平均泄露 I(S;U)，为凸规划；(ii) **最大泄露** max_u H(S)−H(S\|U=u)，等价于**逐输出**约束 H(S\|U=u) ≥ δ，为凸规划（非 LP），对 ε 做线搜索求解；(iii) 定义了 **ε-information privacy**：对所有 u，e^{−ε} ≤ p(s\|u)/p(s) ≤ e^{ε}。论文证明 DP 不保证信息泄露有界 | **最接近的同类，应作为正式基线**。本文 = 把 (ii) 中的熵型逐输出约束换成 vulnerability 型（max_s p(s\|u) 有上限），使问题变成 LP。可直接实现的外部基线：(a) 最小化 I(S;U) 的平均约束版本；(b) 最大泄露的逐输出熵约束版本；(c) 逐输出 ε-information privacy 比值约束（先验固定时为线性约束，LP）。论文没有对 (c) 给出优化求解（只说它 "unwieldy"） | 未发现官方代码；凸规划可以用 cvxpy 自行实现 |
| **How to hide the elephant**（Salamatian et al.） | GlobalSIP 2013, pp.269–272，DOI 10.1109/GlobalSIP.2013.6736867（可解析，Crossref 标题和作者吻合） | 针对大数据的实用版本：先量化，再解凸优化得到隐私映射 | 同类（平均型），可作基线 | 未发现 |
| **Managing your private and public data**（Salamatian et al.） | IEEE JSTSP 9(7):1240–1255, 2015，DOI 10.1109/JSTSP.2015.2442227（可解析）；arXiv 1408.3698 | 在失真约束下最小化信息泄露，用凸优化加量化；给出先验不匹配时的界；实验含作者新收集的政治倾向与电视观看数据集 | 同类（平均型），可作基线；其中**先验不匹配**的分析可用于本文的稳健性讨论 | 未发现 |
| **Privacy funnel**（Makhdoumi, Salamatian, Fawaz, Médard） | ITW 2014, pp.501–505，DOI 10.1109/ITW.2014.6970882（可解析）；arXiv 1402.1774 | log-loss 下的隐私漏斗：以互信息衡量泄露和效用；**非凸**，只给出局部最优的贪心算法；在 US census 数据上实验 | 仅相关（平均型 MI，非凸，效用也是 MI）；可作次要基线 | 未发现官方代码 |
| **Pufferfish 机制**（Song, Wang, Chaudhuri） | SIGMOD 2017，DOI 10.1145/3035918.3064025（可解析）；arXiv 1603.03977 | Wasserstein 机制适用于任意 Pufferfish 框架，在退化为 DP 时等价于 Laplace 机制；针对相关数据另有 Markov Quilt 机制 | 仅相关：保证的是秘密对之间的不可区分（噪声加法、数值查询），不是逐输出后验上限下的效用 LP。可作为"相关数据隐私"的对照，但不能当作同类基线 | github.com/shs037/pufferfish（作者 Shuang Song，MATLAB）：README 只列出 MQMApprox、MQMExact 和 GK16 基线，**没有提到 Wasserstein 机制实现**；仓库没有 LICENSE（GitHub API 未返回 spdx） |
| **差分隐私** | — | 保护的是"是否参与"或相邻数据库之间的不可区分 | **不适合作为主基线**：Calmon & Fawaz 2012 证明 DP 一般不保证平均或最大信息泄露有界，而本文要保护的是已知个体的属性推断。最多可以作为对照参考（例如对披露片段做 randomized response） | — |

---

## 结论

(a) 三个数据集的用途：
- **OULAD**（CC BY 4.0，3.2 万条注册记录，22 个 module-presentation，人口学、作业、点击多表）：最适合做"真实先验 + 条件分布"的有限世界模型。敏感目标用 final_result（或是否及格），片段按表天然切分给不同接收者；数据量足够在每个 module-presentation 内估计条件分布并留出测试集。
- **UCI Student Performance**（CC BY 4.0，mat 395 / por 649）：可以完全枚举的小型有限世界，适合做精确验证和可复现示例。注意 G1/G2 几乎决定 G3，且两门课之间没有学生 ID。
- **SynthPAI**（代码 MIT，HF 数据卡许可证未核实；300 个合成 profile，7,823 条评论，8 类属性）：适合做文本属性推断设定（按 thread 把评论分给多个接收者）。但后验必须来自推断模型，属性是合成真值，不能用作"真实先验 + 条件分布"。

(b) 没有找到现成的"多轮、多接收者、个人属性推断控制"公开基准。AgentLeak、MAGPIE 是多智能体的，但测的是敏感数据泄露；PrivacyLens、ConfAIde、CI-Bench 测的是情境完整性判断或泄露；只有 SynthPAI 和 PersonalReddit（合成版）是属性推断，而且是单个攻击者设定。

(c) 可作为正式外部基线（不是内部消融）的方法：
1. Calmon & Fawaz 2012 的逐输出最大泄露凸规划、平均互信息凸规划，以及 ε-information privacy 比值约束 LP；
2. Salamatian et al. 2013/2015 的平均型凸优化映射；
3. Mardziel et al. 2013 的最坏情况 vulnerability 阈值全拒/全答策略（含多轮信念跟踪）；
4. Kenthapadi et al. 2005 的可模拟拒绝规则。

以上方法都没有官方代码，需要按论文公式在同一个有限世界上自行实现，并在论文中注明是"按原文定义重实现"。Privacy funnel、Pufferfish 只作为相关工作或次要对照；DP 不作为主基线。
