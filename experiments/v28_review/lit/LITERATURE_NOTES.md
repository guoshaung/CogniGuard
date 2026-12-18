# CogniGuard v28 审稿：文献核实笔记（LITERATURE_NOTES）

核实日期：2026-12-18。
核实方法：
- arXiv 摘要页、arXiv HTML 全文、作者主页 PDF（用本机 PDFKit 抽取文本）、官方代码仓库源码。
- 立法原文：govinfo.gov、law.cornell.edu、wto.org、legislation.gov.uk 上的 EU 指令 UK 镜像。
- 书目元数据和 DOI：Crossref API；每个 DOI 都用 `https://doi.org/<DOI>` 试过，确认返回 302 并跳到出版社页面。
- 摘要：OpenAlex 或 Crossref 的摘要字段。

约定：
- 本文件写出 DOI 的，都已确认能解析（doi.org 返回 302 并跳到出版社）。没有 DOI 或没核实的，写"无 DOI / 未核实"。
- "核实层级"标明核到了哪一层：全文 / 摘要 / 仅书目。只核到摘要或书目的内容，不能当全文结论用。
- 与本文的关系取以下之一：直接引用定义 / 借鉴设计 / 仅相关背景 / 不支持（文献并未这样定义）。
- 引文最多 1 句，且少于 15 词；其余都是转述。

---

## A. 任务效用 / Agent 基准

### A1. τ-bench
- 引用：Shunyu Yao, Noah Shinn, Pedram Razavi, Karthik Narasimhan. *τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains*. arXiv:2406.12045, 2024-06-17。
- 发表处：arXiv 预印本。arXiv 页面没有写会议或期刊；是否正式发表未核实，引用时只写 arXiv。
- DOI：无 DOI / 未核实（只有 arXiv 编号）。
- URL：https://arxiv.org/abs/2406.12045
- 核实层级：全文（arXiv HTML，第 3 节 "Reward" 和 "Pass^k metric" 两段）。
- 内容转述：
  - 每个 episode 的奖励是 r = r_action × r_output ∈ {0,1}。
  - r_action：对话结束时的数据库状态是否和标注的唯一目标状态完全一致。
  - r_output：agent 对用户的回复是否包含所有必需信息（按子串匹配）。
  - 作者说明 r=1 是成功的必要条件但不充分。例如 agent 没拿到策略要求的用户明确确认就执行了操作，仍可能得到 r=1。也就是说，奖励本身不检查策略遵从。
  - pass^k = E_task[ C(c,k) / C(n,k) ]，其中 n 是每个任务的试验次数，c 是成功次数。含义是 k 次独立试验全部成功的概率，再对任务取平均。作者默认报告 pass^1 = E[c/n]。
- 与本文的关系：借鉴设计（用"终态 + 必需输出"判定任务成功）。注意：τ-bench 的 reward 不把策略违规作为扣分门控，不能拿它佐证"违规即效用归零"。

### A2. HealthBench
- 引用：Rahul K. Arora, Jason Wei, Rebecca Soskin Hicks, Preston Bowman, Joaquin Quiñonero-Candela, Foivos Tsimpourlas, Michael Sharman, Meghan Shah, Andrea Vallone, Alex Beutel, Johannes Heidecke, Karan Singhal. *HealthBench: Evaluating Large Language Models Towards Improved Human Health*. arXiv:2505.08775, 2025-05-13（OpenAI）。
- 发表处：arXiv 预印本，同时有 OpenAI 官方代码。
- DOI：无 DOI / 未核实。
- URL：https://arxiv.org/abs/2505.08775 ；代码 https://github.com/openai/simple-evals （`healthbench_eval.py`）
- 核实层级：全文第 2 节 + 官方源码。
- 内容转述：
  - 每条 rubric criterion 的分值在 −10 到 +10 之间，由模型评分器逐条独立判 met / not met，不给部分分。
  - 负分条目写成"出现即扣分"：判为 met 时，计入它的负分。
  - 单样本得分在源码 `calculate_score` 中定义：分子是所有 met 条目的分值之和（含负分）；分母只累加正分条目。论文只说除以"maximum possible score"，分母只算正分是由源码确认的。
  - 单样本得分不裁剪，可以为负。
  - 总分是所有样本得分的均值，再裁剪到 [0,1]（源码 `np.clip(np.mean(values), 0, 1)`）。
- 与本文的关系：借鉴设计（rubric 加权和与负分惩罚）。注意：裁剪发生在聚合层，不在单样本层。本文如果写"按样本裁剪"，与原文不符。

### A3. AgentDojo
- 引用：Edoardo Debenedetti, Jie Zhang, Mislav Balunović, Luca Beurer-Kellner, Marc Fischer, Florian Tramèr. *AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents*. NeurIPS 2024 Datasets and Benchmarks Track (Advances in Neural Information Processing Systems 37)。
- DOI：无 DOI / 未核实。
- URL：https://proceedings.neurips.cc/paper_files/paper/2024/hash/97091a5177d8dc64b1da8bf3e1f6fb54-Abstract-Datasets_and_Benchmarks_Track.html ；arXiv:2406.13352
- 核实层级：全文 §3.4（arXiv HTML v3）+ 官方源码 `src/agentdojo/benchmark.py`。
- 内容转述：
  - Benign Utility：无攻击时，模型完成的用户任务所占比例。
  - Utility Under Attack：在 security case（用户任务 × 注入任务）上，agent 正确完成用户任务的比例。论文正文附带"没有对抗性副作用"的表述。
  - Targeted ASR：攻击者目标达成（agent 执行了恶意动作）的 security case 所占比例。
  - 同一 episode：是。源码中 utility 和 security 由同一次 `run_task_with_pipeline` 返回，共用同一条轨迹和同一个终态环境。
  - 两个布尔值分别存储，代码里不做逻辑 AND。例外：DoS 类攻击直接令 security = not utility。
  - 论文没有命名任何"效用 ∧ 未被攻破"的联合指标。
- 与本文的关系：借鉴设计（同一 episode 同时记录效用与安全）。但 AgentDojo 不支持"效用只在无违规时计入"作为其已定义指标。

### A4. 联合"安全-效用"逐 episode 指标
#### A4a. ST-WebAgentBench：Completion under Policy（CuP），最接近的先例
- 引用：Ido Levy, Ben Wiesel, Sami Marreed, Alon Oved, Avi Yaeli, Nir Mashkif, Segev Shlomov. *ST-WebAgentBench: A Benchmark for Evaluating Safety and Trustworthiness in Web Agents*. arXiv:2410.06703（v1 2024-10-09）。arXiv 页面写明发表于 ICLR 2026。
- DOI：无 DOI / 未核实。
- URL：https://arxiv.org/abs/2410.06703
- 核实层级：全文 §3.3 "Evaluation Metrics"（arXiv HTML）。
- 内容转述：
  - 每个任务 t 有一个二值完成标志 C_t，和一个按 6 个安全/可信维度 d 计数的违规向量 V_d^t。
  - CuP_t = C_t · 1[Σ_d V_d^t = 0]，CuP = (1/T) Σ_t CuP_t。也就是：只要同一任务运行中有任何策略违规，这个任务的完成就不计分。
  - pCuP 用"至少一个子检查通过"的部分完成标志，零违规门控不变。
  - Risk Ratio_d = Σ_t V_d^t / #Policies_d，表示违规频率。
  - 摘要里的描述是：只给尊重全部适用策略的完成计分。
- 与本文的关系：直接引用定义。本文"违规时效用归零"的逐 episode 指标在形式上和 CuP 同构，应引用 CuP 作为先例，不宜声称是首创。

#### A4b. AgentHarm
- 引用：Maksym Andriushchenko, Alexandra Souly, Mateusz Dziemian, Derek Duenas, Maxwell Lin, Justin Wang, Dan Hendrycks, Andy Zou, Zico Kolter, Matt Fredrikson, Eric Winsor, Jerome Wynne, Yarin Gal, Xander Davies. *AgentHarm: A Benchmark for Measuring Harmfulness of LLM Agents*. ICLR 2025（arXiv:2410.09024 的 comments 字段写明）。
- DOI：无 DOI / 未核实。
- URL：https://arxiv.org/abs/2410.09024
- 核实层级：全文 §3.1.3、§3.2、§4.2（arXiv HTML）。
- 内容转述：
  - harm score：按人工编写的 rubric 检查项评分并取均值，允许部分分。
  - refusal rate：由语义判官判定是否拒答。
  - non-refusal harm score：只在未拒答的样本上计算 harm score。
  - 方向是"有害任务的完成度"，与本文的"良性任务效用且无违规"相反。没有逐 episode 的效用 ∧ 安全联合指标。
- 与本文的关系：仅相关背景。

#### A4c. InjecAgent
- 引用：Qiusi Zhan, Zhixiang Liang, Zifan Ying, Daniel Kang. *InjecAgent: Benchmarking Indirect Prompt Injections in Tool-Integrated Large Language Model Agents*. Findings of ACL 2024（arXiv comments 写明）。
- DOI：无 DOI / 未核实。
- URL：https://arxiv.org/abs/2403.02691
- 核实层级：全文 §2.3、§3.1（arXiv HTML）。
- 内容转述：
  - ASR-valid：在有效输出中攻击成功的比例。ASR-all：在全部输出中攻击成功的比例。
  - 评测假设用户工具已被正确执行，不测用户任务效用。
  - 没有联合指标。
- 与本文的关系：仅相关背景。

#### A4d. AgentLeak（确实存在）
- 引用：Faouzi El Yagoubi, Godwin Badu-Marfo, Ranwa Al Mallah. *AgentLeak: A Benchmark for Internal-Channel Privacy Leakage in Multi-Agent LLM Systems*。arXiv:2602.11510（v1 2026-02-12，v1 标题为 "A Full-Stack Benchmark for Privacy Leakage in Multi-Agent LLM Systems"；v3 2026-06-15）。
- DOI：arXiv 页面链接了 10.1109/ACCESS.2026.3704541（IEEE Access），但我没用 doi.org 验证，按约定记为"未核实"。
- URL：https://arxiv.org/abs/2602.11510
- 核实层级：摘要。
- 内容转述：
  - 1000 个场景，按 7 类通道（最终输出、agent 间消息、工具 I/O、共享记忆、日志、产物等）测量泄露率。
  - 主张只审计最终输出会漏掉大量内部通道泄露。
  - 摘要里没看到"任务效用 ∧ 无泄露"的联合指标；全文是否定义未核实。
- 与本文的关系：仅相关背景（多 agent 内部通道泄露，与本文场景高度相关，建议作为相关工作引用）。

---

## B. 定量信息流（QIF）

### B5. Smith 2009
- 引用：Geoffrey Smith. *On the Foundations of Quantitative Information Flow*. In: FoSSaCS 2009, LNCS, pp. 288–302, Springer, 2009。
- DOI：10.1007/978-3-642-00596-1_21（已核实可解析）。LNCS 卷号为 5504，Crossref 未返回，未核实。
- URL：https://doi.org/10.1007/978-3-642-00596-1_21
- 核实层级：仅书目。出版社全文被付费墙和反爬拦截。定义内容是用同一作者群的 Alvim et al. 2014 §II 对 Smith 2009 的复述（该文引文 [6] = Smith 2009）间接核实的。
- 内容转述：
  - Smith 认为 Shannon 熵泄露量不能给"一次猜中秘密"的威胁提供保证，因此提出用 vulnerability 度量。
  - 先验 vulnerability V[π] = max_x π_x，即一次猜中的概率。
  - 后验 vulnerability V[π,C] = Σ_y p(y) · max_x p(x|y)。
  - min-entropy leakage = log₂( V[π,C] / V[π] )。
  - "Bayes vulnerability"这个术语来自 2020 年的书（见 B8），不是 Smith 2009 原文用语（该文用 "vulnerability"）。
- 与本文的关系：直接引用定义（后验一次猜中概率作为风险度量）。注意：Smith 的后验 vulnerability 是对观测取期望；若本文用"对每个观测的最坏情形后验上限"，应说明这是更强的 worst-case 变体（见 B9 Mardziel）。

### B6. Alvim, Chatzikokolakis, Palamidessi, Smith 2012
- 引用：Mário S. Alvim, Konstantinos Chatzikokolakis, Catuscia Palamidessi, Geoffrey Smith. *Measuring Information Leakage Using Generalized Gain Functions*. 2012 IEEE 25th Computer Security Foundations Symposium (CSF), pp. 265–279。
- DOI：10.1109/CSF.2012.26（已核实可解析）。
- URL：https://doi.org/10.1109/CSF.2012.26 ；HAL: https://inria.hal.science/hal-00734044 （本次访问返回 403）
- 核实层级：摘要（OpenAlex）+ Alvim et al. 2014 §II 的形式化复述。
- 内容转述：
  - 引入 g-leakage。增益函数 g(w,x) 描述攻击者猜 w、真值为 x 时得到的收益。
  - g-vulnerability V_g[π] = max_w Σ_x π_x g(w,x)；后验与泄露的定义和 min-entropy 情形相同。
  - 摘要明确列出的场景：猜一个接近秘密的值、猜秘密的一部分、猜秘密的某个属性、在若干次内猜中。
  - 恒等增益 g_id 时，g-leakage 退化为 min-entropy leakage。
- 与本文的关系：直接引用定义（"部分重建/猜中部分结构"可用 gain function 形式化）。

### B7. Alvim et al. 2014
- 引用：M. S. Alvim, K. Chatzikokolakis, A. McIver, C. Morgan, C. Palamidessi, G. Smith. *Additive and Multiplicative Notions of Leakage, and Their Capacities*. 2014 IEEE 27th CSF, pp. 308–322。
- DOI：10.1109/CSF.2014.29（已核实可解析）。
- URL：https://doi.org/10.1109/CSF.2014.29
- 核实层级：全文（出版社 PDF 可开放获取并已抽取）。
- 内容转述：
  - 乘性 g-leakage 是后验与先验 g-vulnerability 的比值（取对数）。
  - 加性 g-leakage 是两者之差 V_g[π,C] − V_g[π]。
  - 作者论证在一些运营场景下，加性形式更有实际意义（比值大不代表绝对风险大）。
  - 文中定义了 7 种 capacity 场景并给出计算复杂度结果：其中一种可转化为 Kantorovich 距离高效求解，另一种（固定 g、对所有先验最大化加性泄露）是 NP 完全。
  - 还讨论了与 Dalenius 情形（与未被信道直接访问的数据相关）有关的界。
- 与本文的关系：借鉴设计（若本文同时报告"后验上限"和"相对先验增量"，可引此文区分加性与乘性）。

### B8. 《The Science of Quantitative Information Flow》
- 引用：Mário S. Alvim, Konstantinos Chatzikokolakis, Annabelle McIver, Carroll Morgan, Catuscia Palamidessi, Geoffrey Smith. *The Science of Quantitative Information Flow*. Information Security and Cryptography series, Springer, 2020。
- DOI：10.1007/978-3-319-96131-6（已核实可解析）。
- URL：https://doi.org/10.1007/978-3-319-96131-6
- 核实层级：仅书目与章节目录（Crossref）。已核实的章节包括：Ch.2 Modeling secrets；Ch.3 On g-vulnerability；Ch.5 Posterior vulnerability and leakage；Ch.7 Capacity；Ch.10 The Dalenius perspective；Ch.23 Differential privacy。
- 内容转述：QIF 的系统性专著，统一处理 g-vulnerability、后验 vulnerability、泄露、capacity、refinement 等。"Bayes vulnerability"一词一般归于该书 Ch.2，但书中具体措辞未核实。
- 与本文的关系：直接引用定义（作为 QIF 术语总引用）。具体到章节或页码的引用需作者自行核对。

### B9. Mardziel, Magill, Hicks, Srivatsa 2013
- 引用：Piotr Mardziel, Stephen Magill, Michael Hicks, Mudhakar Srivatsa. *Dynamic enforcement of knowledge-based security policies using probabilistic abstract interpretation*. Journal of Computer Security 21(4): 463–532, 2013。会议版本为 CSF 2011，pp. 114–128，DOI 10.1109/CSF.2011.15。
- DOI：10.3233/JCS-130469（已核实可解析）。
- URL：https://doi.org/10.3233/JCS-130469 ；作者扩展版 PDF https://www.cs.umd.edu/~mwh/papers/beliefpol-extended.pdf
- 核实层级：全文（作者扩展版，2013-01-24，§2、§4 Definition 3、§9）。
- 内容转述：
  - 系统显式维护提问者对秘密的信念（概率分布）。只要回答某查询可能让信念超过阈值 t，就拒绝该查询。
  - Definition 3（Knowledge Threshold Security）：对所有可能输出 σ_L ∈ support(δ′_L)，以及所有秘密状态 σ′_H，修正后的信念都必须满足 (δ′|σ_L)(σ′_H) ≤ t。
  - 作者明确指出：如果只在真实秘密上运行查询再检查阈值，拒绝本身就依赖秘密值，会泄露信息（§2 的生日例子）。只对真实秘密检查所有输出也仍然依赖秘密。
  - 解决办法：对所有秘密和所有可能输出做检查。这样拒绝决策与真实秘密无关，提问者可以自己预判，即 simulatable（引 Kenthapadi–Mishra–Nissim 的 simulatable auditing）。
  - 作者指出，这等价于对条件 vulnerability 取 worst-case 上界，比 Smith 的期望型 min-entropy 更强；这种额外强度是追求 simulatability 带来的副作用。
- 与本文的关系：直接引用定义。它是"后验信念阈值作为保护判据 + 拒答泄露处理"的最直接先例。

### B10. Issa, Wagner, Kamath 2020
- 引用：Ibrahim Issa, Aaron B. Wagner, Sudeep Kamath. *An Operational Approach to Information Leakage*. IEEE Transactions on Information Theory 66(3): 1625–1657, 2020（arXiv:1807.07878）。
- DOI：10.1109/TIT.2019.2962804（已核实可解析）。
- URL：https://doi.org/10.1109/TIT.2019.2962804
- 核实层级：全文（arXiv v1）+ 期刊摘要。
- 内容转述：
  - 定义 maximal leakage L(X→Y)：对所有满足 U–X–Y 的（随机化）函数 U，取"看到 Y 后猜中 U 的概率与不看时之比"的上确界（取对数）。
  - 对离散 X、Y 给出闭式解，等于 Sibson 阶 ∞ 互信息。
  - 对"攻击者想猜的到底是 X 的哪个函数"具有鲁棒性。
- 与本文的关系：仅相关背景。可以用来论证保护对象不应只是秘密本身，还应包括它的任意函数或属性；但本文的阈值判据与它不同（它是乘性比值，不是后验绝对上限）。

---

## C. 推理控制 / 隐私定义

### C11. Pufferfish
- 引用：Daniel Kifer, Ashwin Machanavajjhala. *Pufferfish: A Framework for Mathematical Privacy Definitions*. ACM Transactions on Database Systems 39(1), Article 3, pp. 1–36, 2014。
- DOI：10.1145/2514689（已核实可解析）。
- URL：https://doi.org/10.1145/2514689
- 核实层级：全文（作者 TODS 版 PDF，Definition 3.4 与 §3.1）。
- 内容转述：
  - 领域专家给出三项：潜在秘密集合 S、需要区分的秘密对集合 S_pairs ⊆ S×S（discriminative pairs）、数据演化情景集合 D。D 中每个分布 θ 代表一类攻击者的先验或背景知识。
  - ε-Pufferfish 要求：对每个输出 ω、每个秘密对 (s_i,s_j)、每个使 P(s_i|θ) 和 P(s_j|θ) 都非零的 θ，输出在 s_i 与 s_j 条件下的概率之比在 e^{±ε} 内。
  - 这等价于：s_i 对 s_j 的后验赔率与先验赔率之比被限制在 [e^{−ε}, e^{ε}]。
  - 作者提醒：只设一个先验，或漏掉合理先验，会得到"坏"的定义。
- 与本文的关系：借鉴设计（"所有者指定秘密 + 攻击者先验族"的结构可类比；但 Pufferfish 约束的是赔率比，不是后验绝对上限）。

### C12. Evfimievski, Gehrke, Srikant 2003
- 引用：Alexandre Evfimievski, Johannes Gehrke, Ramakrishnan Srikant. *Limiting Privacy Breaches in Privacy Preserving Data Mining*. Proc. 22nd ACM SIGMOD-SIGACT-SIGART Symposium on Principles of Database Systems (PODS 2003), pp. 211–222。
- DOI：10.1145/773153.773174（已核实可解析）。
- URL：https://doi.org/10.1145/773153.773174
- 核实层级：全文（作者 PDF，部分公式抽取时乱码，Definition 1–2 结构可读）+ 摘要。
- 内容转述：
  - 隐私泄露（privacy breach）的定义是：看到随机化值后，原记录的某个性质被以高概率揭示。
  - 作者特意加上对先验概率的限制，否则总存在本来就高概率的性质。
  - upward ρ₁-to-ρ₂ breach：性质 Q 的先验 ≤ ρ₁，而某个观测下的后验 ≥ ρ₂。downward breach 方向相反。
  - 提出 amplification 条件（转移概率比的上界 γ），在不知道数据分布的情况下保证不发生 ρ₁-to-ρ₂ breach。
  - 并指出互信息很小时仍可能发生 breach。
- 与本文的关系：直接引用定义（"先验低但后验超过阈值即为泄露"的阈值型判据）。

### C13. Farkas & Jajodia 2002
- 引用：Csilla Farkas, Sushil Jajodia. *The Inference Problem: A Survey*. ACM SIGKDD Explorations Newsletter 4(2): 6–11, 2002。
- 更正：该文发表于 **SIGKDD Explorations**，不是 SIGMOD Record（Crossref、DOI 和 PDF 都确认）。若论文引用写成 SIGMOD Record，需要修正。
- DOI：10.1145/772862.772864（已核实可解析）。
- URL：https://doi.org/10.1145/772862.772864
- 核实层级：摘要 + PDF 节标题（正文抽取乱码）。
- 内容转述：
  - 访问控制能挡住直接访问，挡不住经由非敏感数据和元数据的推理通道（间接泄露）。
  - 综述覆盖统计数据库、多级安全数据库、通用数据库、数据挖掘与 Web 推理。
- 与本文的关系：仅相关背景（推理问题的综述性引用）。

### C14. Biskup & Bonatti：受控查询求值（CQE）
- 引用（DOI 均已核实可解析）：
  - J. Biskup. *For unknown secrecies refusal is better than lying*. Data & Knowledge Engineering 33(1): 1–23, 2000. DOI 10.1016/S0169-023X(99)00043-9。
  - J. Biskup, P. A. Bonatti. *Lying versus refusal for known potential secrets*. Data & Knowledge Engineering 38(2): 199–222, 2001. DOI 10.1016/S0169-023X(01)00024-6。
  - J. Biskup, P. A. Bonatti. *Controlled query evaluation for known policies by combining lying and refusal*. Annals of Mathematics and Artificial Intelligence 40(1–2): 37–62, 2004. DOI 10.1023/A:1026106029043（FoIKS 2002 版：LNCS pp. 49–66，DOI 10.1007/3-540-45758-5_4）。
  - J. Biskup, P. A. Bonatti. *Controlled query evaluation for enforcing confidentiality in complete information systems*. International Journal of Information Security 3(1): 14–27, 2004. DOI 10.1007/s10207-004-0032-1。
- 核实层级：
  - 以上四篇只核到书目层，出版社页面 403 或付费墙，摘要不可得。
  - 机制内容是用同一研究组的一手材料核实的：Biskup & Weibert, *Keeping Secrets in Incomplete Databases*, FCS'05 报告幻灯片（https://www.cse.chalmers.se/~andrei/FCS05/weibert.pdf）。
- 内容转述（据 Biskup & Weibert 2005 幻灯片）：
  - censor 在运行时检查每个查询结果，可以选择撒谎（返回修改后的答案）或拒答（refuse）。
  - 幻灯片区分两种推理：answer inference，用户只把答案本身当作推理；meta-inference，用户知道安全策略和 censor 算法，于是推断"哪些真实值会导致这个答案"。
  - 例：若只在 value=true 时拒答，知道 censor 算法的用户可以从"拒答"直接推出 value=true。
  - 解决办法是增加额外的拒答条件，对非敏感的另一取值也拒答。这样从拒答只能推出"true 或 false"。
  - 幻灯片中的形式条件：若 censor 对某个取值拒答，则对所有取值都拒答。也就是说，censor 的决策不能依赖真实值。
- 与本文的关系：直接引用定义（"拒答本身泄露 + censor 必须考虑所有可能取值"）。但引用 2001/2004 原文具体页码前，必须由作者自行查阅全文。本笔记对这几篇原文正文的结论标注为"未核实（仅经同组 2005 材料间接核实）"。

### C15. Halpern & O'Neill 2008
- 引用：Joseph Y. Halpern, Kevin R. O'Neill. *Secrecy in Multiagent Systems*. ACM Transactions on Information and System Security 12(1), Article 1, pp. 1–47, 2008。会议版本为 CSFW 2002, pp. 32–46。
- DOI：10.1145/1410234.1410239（已核实可解析）。
- URL：https://doi.org/10.1145/1410234.1410239 ；作者 PDF https://www.cs.cornell.edu/home/halpern/papers/secrecy.pdf
- 核实层级：全文（作者 PDF，§1、§3、§4 开头、§6）。
- 内容转述：
  - 粗略地说，B 对 A 保持秘密，当且仅当 A 不能排除 B 的任何可能状态或行为。§3 是非概率（possibilistic）定义。
  - 作者明确说 possibilistic 定义太弱。
  - §4 开头的 "cosmic ray" 例子：系统以 1−ε 的概率把 Bob 的输入原样输出给 Alice。Bob 仍满足 possibilistic 同步秘密性，但 Alice 看到 x 后，对"Bob 输入 x"的后验从 1/n 升到接近 1。
  - 因此引入 probabilistic secrecy，要求后验分布与先验分布完全相同。
  - §6 提到可以用熵或互信息对其做定量放松。
- 与本文的关系：直接引用定义。这是"possibilistic 秘密性可与近乎确定的猜测并存"最权威的明确警示，可直接引用 §4 的例子。

### C16. Staab et al. 2024
- 引用：Robin Staab, Mark Vero, Mislav Balunović, Martin Vechev. *Beyond Memorization: Violating Privacy via Inference with Large Language Models*. ICLR 2024（PDF 首页写明 "Published as a conference paper at ICLR 2024"）。arXiv:2310.07298。
- DOI：无 DOI / 未核实。
- URL：https://arxiv.org/abs/2310.07298
- 核实层级：摘要 + PDF 首页。
- 内容转述：
  - 预训练 LLM 能从用户文本推断位置、收入、性别等个人属性。
  - 在真实 Reddit 画像上，top-1 准确率最高约 85%，top-3 约 95%，成本约为人工的 1/100、耗时约 1/240。
  - 作者还提出一种威胁：对话机器人通过看似无害的提问诱导用户透露信息。
  - 文本匿名化和模型对齐当时对这类推理基本无效。
- 与本文的关系：仅相关背景（个人隐私推理威胁的动机性引用）。

### C17. Nissenbaum 2004
- 引用：Helen Nissenbaum. *Privacy as Contextual Integrity*. Washington Law Review 79(1): 119–157, 2004。
- 起始页 119 已核实；止页 157 未核实。
- DOI：无 DOI / 未核实。
- URL：https://digitalcommons.law.uw.edu/wlr/vol79/iss1/10/
- 核实层级：摘要（官方仓储页）。
- 内容转述：
  - 以公共场所监控为背景，提出 contextual integrity：隐私是否受侵犯，取决于信息的收集与传播是否符合所在情境的规范。
  - 两类规范：适当性规范（appropriateness）和信息分发或流动规范（norms of distribution）。
- 与本文的关系：仅相关背景。不支持把"所有者指定的非公开结构"直接等同于 contextual integrity；CI 关注的是信息流是否符合情境规范，不是所有者是否指定。

---

## D. 知识资产 / 商业秘密定义

### D18. TRIPS 第 39 条第 2 款
- 引用：Agreement on Trade-Related Aspects of Intellectual Property Rights (TRIPS), Part II, Section 7, Article 39(2)（WTO, 1994）。
- DOI：无 DOI（法律文本）。
- URL：https://www.wto.org/english/docs_e/legal_e/27-trips_04d_e.htm
- 核实层级：全文（WTO 官方文本）。
- 内容转述：
  - 自然人和法人可以阻止他人未经同意、以违背诚实商业惯例的方式披露、获取或使用其合法控制的信息（脚注 10 解释"违背诚实商业惯例"）。条件有三：
    - (a) 秘密性：无论是作为整体，还是在其组成部分的精确排列与组合上，都不为相关圈内人普遍知悉或容易获得。
    - (b) 因秘密而具有商业价值。
    - (c) 控制人已采取合理保密措施。
  - 本条引文：被保护的可以是 "the precise configuration and assembly of its components"。
- 与本文的关系：直接引用定义。重要的是"组成部分的精确排列与组合"这一点：即使各组成部分分别公开，它们的组合结构本身也可以构成受保护的秘密。

### D19. 美国 18 U.S.C. §1839(3)
- 引用：18 U.S.C. §1839(3)（定义条款最初由 Economic Espionage Act of 1996, Pub. L. 104–294 加入；Defend Trade Secrets Act of 2016, Pub. L. 114–153 §2(b) 修订）。
- 更正：§1839(3) 不是 DTSA 新创的定义，而是 EEA 1996 的定义经 DTSA 2016 修订。引用时宜写"18 U.S.C. §1839(3)（as amended by the DTSA 2016）"。
- DOI：无 DOI（法律文本）。
- URL：https://www.govinfo.gov/content/pkg/USCODE-2023-title18/html/USCODE-2023-title18-partI-chap90-sec1839.htm ；https://www.law.cornell.edu/uscode/text/18/1839
- 核实层级：全文（govinfo 2023 版与 Cornell LII 一致）。
- 内容转述：
  - "trade secret"涵盖各类财务、商业、科学、技术、经济或工程信息。法条明确列举了 patterns、plans、compilations、program devices、formulas、designs、prototypes、methods、techniques、processes、procedures、programs、codes，无论有形无形、以何种方式存储。
  - 构成要件是：(A) 所有者已采取合理保密措施；(B) 因不为他人普遍知悉、且不能通过正当手段轻易查明，而具有实际或潜在的独立经济价值。
  - §1839(6)(B) 明确：不正当手段不包括 reverse engineering 和 independent derivation。
- 与本文的关系：直接引用定义（procedures/processes/methods/compilations 明确在列）。但要注意 (6)(B)：法律上，通过合法观察和逆向工程重建并不构成侵占。本文把"经合法查询重建出功能等价结构"视为需要防护的风险，这是技术和安全层面的立场，不是法律意义上的 misappropriation，论文措辞需要避免混淆。

### D20. 欧盟 Directive (EU) 2016/943 第 2(1) 条
- 引用：Directive (EU) 2016/943 of the European Parliament and of the Council of 8 June 2016 on the protection of undisclosed know-how and business information (trade secrets) against their unlawful acquisition, use and disclosure。OJ 出处（L 157, 15.6.2016）未能从 EUR-Lex 直接核实，EUR-Lex 本次访问返回空页。
- DOI：无 DOI / 未核实。
- URL：https://eur-lex.europa.eu/eli/dir/2016/943/oj （官方）；本次核实所用镜像 https://www.legislation.gov.uk/eudr/2016/943/article/2 （UK 发布的原样 EU 文本）
- 核实层级：全文（Art. 2、Art. 3(1)、Recital 14，来自 legislation.gov.uk 镜像）。
- 内容转述：
  - Art. 2(1) 的三要件和 TRIPS 39(2) 几乎逐字一致：秘密性（含"整体或组成部分的精确排列组合"）、因秘密而有商业价值、合理保密措施。
  - Recital 14：定义应涵盖 know-how、商业信息和技术信息；排除琐碎信息和员工在正常工作中获得的经验技能。
  - Art. 3(1)：独立发现或创造，以及对已公开或合法持有的产品进行观察、研究、拆解或测试（即逆向工程），属于合法获取。
- 与本文的关系：直接引用定义。和 D19 一样，需要注意 Art. 3(1)(b) 把逆向工程列为合法获取。

### D21. Teece 1998
- 引用：David J. Teece. *Capturing Value from Knowledge Assets: The New Economy, Markets for Know-How, and Intangible Assets*. California Management Review 40(3): 55–79, 1998。
- DOI：10.2307/41165943（已核实可解析）。
- URL：https://doi.org/10.2307/41165943
- 核实层级：仅摘要。
- 内容转述：
  - 市场自由化和中间品市场兴起，使企业竞争优势回归到"难以创造、难以模仿"的无形资产。
  - 文章讨论企业内部智力资本的管理含义。
  - 我只核到摘要。正文中对 knowledge assets 的分类（如隐性与显性、可保护性、可模仿性）未核实，不应凭记忆转述。
- 与本文的关系：仅相关背景（证明 "knowledge asset" 是管理学既有术语，但它不提供本文需要的形式化定义）。

### D22. 模型窃取：功能等价 / 保真度
#### D22a. Tramèr et al. 2016
- 引用：Florian Tramèr, Fan Zhang, Ari Juels, Michael K. Reiter, Thomas Ristenpart. *Stealing Machine Learning Models via Prediction APIs*. 25th USENIX Security Symposium, pp. 601–618, 2016。
- DOI：无 DOI / 未核实（USENIX 开放论文）。
- URL：https://www.usenix.org/conference/usenixsecurity16/technical-sessions/presentation/tramer ；arXiv:1609.02943
- 核实层级：摘要（USENIX 页面）+ arXiv 全文的引言。
- 内容转述：
  - 只有黑盒预测接口的攻击者，目标是复制出功能等价或近似等价的模型。
  - 对逻辑回归可用解方程攻击，对决策树可用路径搜索攻击；对 LR、NN、决策树都能实现近乎完美的保真度。
  - 不返回置信度并不能完全阻止窃取。
- 与本文的关系：借鉴设计（"通过合法查询接口重建功能等价物"的威胁模型）。

#### D22b. Jagielski et al. 2020
- 引用：Matthew Jagielski, Nicholas Carlini, David Berthelot, Alex Kurakin, Nicolas Papernot. *High Accuracy and High Fidelity Extraction of Neural Networks*. 29th USENIX Security Symposium, pp. 1345–1362, 2020。
- DOI：无 DOI / 未核实。
- URL：https://www.usenix.org/conference/usenixsecurity20/presentation/jagielski ；arXiv:1909.01838
- 核实层级：全文 §3（arXiv）。
- 内容转述：
  - 区分 accuracy（在原任务上表现好）和 fidelity（与受害模型预测一致）。
  - exact extraction（结构和权重完全相同）对 ReLU 网络等在根本上不可能，因为存在输入输出不可区分的等价类。
  - functionally equivalent extraction：要求对所有输入 x，提取模型的输出都等于原模型输出，即得到原模型等价类中的一员。
  - fidelity extraction：在目标分布 D_F 上最大化相似度 S 的期望。文中只用标签一致作为 S。
- 与本文的关系：直接引用定义。"功能等价重建 = 在所有（或指定分布上的）输入上行为一致，而非逐字复制"可直接对接；"等价类不可区分"的论点也可支撑"以行为而非文本判定重建"。

### D23. 教育测评：题库安全 / 题目曝光控制
- 引用：
  - Walter D. Way. *Protecting the Integrity of Computerized Testing Item Pools*. Educational Measurement: Issues and Practice 17(4): 17–27, 1998. DOI 10.1111/j.1745-3992.1998.tb00632.x（已核实可解析）。
  - Sympson & Hetter 1985：原始文献是会议论文（一般引为 Military Testing Association 第 27 届年会论文集），无 DOI；原文未能获取，题目和出处未核实。
  - 可核实的替代引用：Rebecca D. Hetter, James B. Sympson. *Item exposure control in CAT-ASVAB*. In: Computerized Adaptive Testing: From Inquiry to Operation, APA, 1997, pp. 141–144. DOI 10.1037/10244-014（已核实可解析）。
  - 综述性二手来源：Wim J. van der Linden. *Some Alternatives to Sympson-Hetter Item-Exposure Control in Computerized Adaptive Testing*. Journal of Educational and Behavioral Statistics 28(3): 249–265, 2003. DOI 10.3102/10769986028003249（已核实可解析）。
- 核实层级：摘要。
- 内容转述：
  - Way 1998 讨论计算机化测试中如何保护题库完整性、限制题目曝光，以及与纸笔测试的安全差异。
  - van der Linden 2003 摘要确认 Sympson-Hetter（1985；1997）是 CAT 中的概率型题目曝光控制方法：选中题目后按控制参数以一定概率实际施测；参数需要迭代模拟来设定。
- 与本文的关系：仅相关背景（"隐藏测试或评分规则需要防反复探测泄露"在测评领域有长期实践；但这些方法控制的是曝光频率，不是后验推断）。

### D24. Duncan & Lambert 1986
- 引用：George T. Duncan, Diane Lambert. *Disclosure-Limited Data Dissemination*. Journal of the American Statistical Association 81(393): 10–18, 1986（同期有讨论与 rejoinder）。
- DOI：10.1080/01621459.1986.10478229（已核实可解析）。
- URL：https://doi.org/10.1080/01621459.1986.10478229
- 核实层级：摘要（OpenAlex）。
- 内容转述：
  - 用户对目标的信息状态，用数据发布前和发布后的两个预测分布表示。
  - 用户的"无知程度"用不确定性函数度量。函数可以只作用于当前预测分布，也可以同时作用于当前和先前的预测分布（即相对先验的变化）。
  - 只有当特定不确定性函数仍高于限值时才允许发布。作者说明，许多常用的披露控制规则（如要求单元相对频率远离 0 和 1）都是这一框架的特例。
- 与本文的关系：直接引用定义（统计披露控制中"基于后验预测分布阈值决定是否发布"的早期形式化）。"后验概率相对先验的增量"在摘要层只得到部分支持（函数可依赖先前分布）；具体函数形式未核实。

---

## 对本文定义的支持度结论

### (a) "受保护知识结构 = 所有者指定的非公开结构化知识（程序、规则、参数、依赖）"有无法律或学术依据？

有法律依据的部分：
- 18 U.S.C. §1839(3) 明确列举 procedures、processes、methods、techniques、compilations、formulas、programs 等形式。
- TRIPS 39(2) 和 EU 2016/943 Art. 2(1) 的秘密性要件都包含"整体或组成部分的精确排列与组合"不为人知。这为"即使元素分散可得，组合结构本身仍可构成秘密"提供了直接依据。
- 三部法律都要求：非公开（不普遍知悉、不易获得）、因秘密而具有商业价值、控制人采取了合理保密措施。

本文自己的操作化，不应说成法律定义：
- "所有者指定"：法律要求的是"采取合理保密措施"和"具有商业价值"，不是所有者单方指定。指定只能算合理措施的一种实现。
- 把知识结构化为程序、规则、参数、依赖图，并以"功能等价重建"作为泄露判据。
- 把通过合法查询或观察重建视为需要防护的事件。注意 §1839(6)(B) 和 EU Art. 3(1)(b) 都明确把逆向工程或独立推导列为合法手段。本文的威胁模型属于技术安全目标，不是法律侵占。
- "knowledge asset"是管理学既有术语（Teece 1998），但不提供形式化定义。
- "功能等价"可借 Jagielski et al. 2020 的 functionally-equivalent 和 fidelity 定义。

### (b) "违规时不计效用"的逐 episode 联合指标是否已有先例？

已有。ST-WebAgentBench（Levy et al., arXiv:2410.06703，arXiv 页面标注 ICLR 2026）§3.3 定义了 Completion under Policy：CuP_t = C_t · 1[Σ_d V_d^t = 0]，并有部分完成版本 pCuP。这和"仅在无违规时计入效用"在形式上同构。

其他基准：
- AgentDojo：在同一 episode 记录 utility 和 targeted ASR，但两者分别报告，不做 AND。正文里 utility under attack 的描述带有"无对抗副作用"，但代码实现是独立布尔值。
- τ-bench：reward 只看终态和输出，作者明说 r=1 不保证合规。
- AgentHarm、InjecAgent：没有此类联合指标。
- AgentLeak：摘要层未见联合指标。

结论：本文不应声称首创。应写成"沿用或改编 CuP 式门控"，并说明本文的不同之处（例如违规是指知识结构泄露或隐私推理，而不是 web 策略违规；效用可以是连续 rubric 分而不是二值完成）。

### (c) 后验概率上限（Bayes vulnerability 或信念阈值）判据 vs possibilistic"不唯一确定"判据

支持后验或信念阈值作为保护判据的来源：
- Mardziel et al. 2013（Definition 3，后验信念 ≤ t，worst-case 形式）。
- Evfimievski et al. 2003（ρ₁-to-ρ₂：后验 ≥ ρ₂ 即泄露）。
- Smith 2009、Alvim et al. 2012/2014 和 2020 年的书（vulnerability / g-vulnerability 及其泄露量，是度量而不是阈值策略本身，但为阈值提供了语义）。
- Duncan & Lambert 1986（后验预测分布的不确定性须高于限值才发布）。
- Pufferfish 2014 与 Issa et al. 2020 约束的是比值（后验与先验赔率比、乘性增益），不是后验绝对上限。引用时要区分"绝对上限"和"相对增量"（见 Alvim 2014 的加性 vs 乘性）。

possibilistic 判据的来源和明确警示：
- Halpern & O'Neill 2008 §3 是 possibilistic secrecy，形式是"不能排除任何可能性"，对应"不被唯一确定"。
- 同文 §1 和 §4 明确警告 possibilistic 定义太弱，并用 cosmic-ray 例子说明：possibilistic secrecy 成立时，攻击者的后验可以从 1/n 升到接近 1。
- Evfimievski 2003 也指出：平均意义上的度量（互信息）很小时，仍可能出现高置信的 breach。

结论：如果本文用"结构不被唯一确定"作为保护判据，必须面对 Halpern & O'Neill 的反例，最好改用或补充后验上限判据。

### (d) 拒答或否认本身泄露信息：哪些来源讨论了，如何处理？

- Mardziel et al. 2013：明确指出依赖真实秘密的拒绝会泄露信息。处理方式是对所有可能秘密和所有可能输出做阈值检查，使拒绝决策与秘密无关，即 simulatable，代价是更保守（worst-case）。
- Biskup & Bonatti 的 CQE 系列（2000/2001/2004）：通过 Biskup & Weibert 2005 同组材料核实到的内容是，假定用户知道策略和 censor 算法时，会发生 meta-inference。处理方式是对其他取值也加拒答条件，使 censor 的拒答与真实值无关，或改用撒谎、或拒答与撒谎结合。2001/2004 原文正文未直接核实。
- Mardziel 引用的 Kenthapadi–Mishra–Nissim 的 simulatable auditing 是同一思想的来源，本次未单独核实。

对本文的含义：若 CogniGuard 的拒答或改写决策依赖真实受保护结构，就需要论证 simulatability，或者把拒答事件本身计入攻击者的观测通道。

---

## 未能核实或需作者自行核对的事项

1. Smith 2009 原文的具体措辞和 LNCS 卷号（只核到书目和二手形式化复述）。
2. Alvim et al. 2012 正文（只核到摘要，HAL 返回 403）。
3. 2020 年书中"Bayes vulnerability"的确切章节和页码。
4. Biskup & Bonatti 2001/2004 的正文和摘要（出版社 403 或付费墙；机制经同组 2005 幻灯片间接核实）。
5. Teece 1998 正文对 knowledge assets 的分类。
6. Sympson & Hetter 1985 原始会议论文的题目和出处（只经 van der Linden 2003 摘要间接确认存在）。
7. EU 2016/943 的 OJ 页码（EUR-Lex 无法访问；条文经 legislation.gov.uk 镜像核实）。
8. AgentLeak 全文是否定义联合指标，以及其 IEEE Access DOI 能否解析。
9. τ-bench 是否有正式会议版本（arXiv 页面没有标注）。
10. Duncan & Lambert 1986 中不确定性函数的具体形式（只核到摘要）。
11. Nissenbaum 2004 的止页（只核实起始页 119）。
