# 上下文机密材料防泄漏：已发表防御方法对照表（2026-12-05 核读版）

**范围：** LLM 智能体上下文中持有的机密材料，包括系统提示词、检索文档、工具输出和技能/轨迹。这里关注的是"推理时泄漏"，不讨论训练数据记忆。

**核读方式：**
- 表中每一行都从 arXiv 下载全文 PDF 逐段核读，版本号写在引用里。
- 数字后面都标了所在的表、节或图。
- 只出现在摘要里、没有在正文表格中定位到的数字，标为"摘要"。
- 没能在全文中核实的内容标为 **未核实**。
- "（本文分析）"表示我们的推断，不是原文结论。

**缩写：**
- ASR：攻击成功率
- CI：contextual integrity（情境完整性）
- IFC：information-flow control（信息流控制）

| # | 工作（引用） | 作用位置 | 机制（1–2 句） | 威胁模型 | 效用代价及其度量 | 安全数字（出处） | 已知弱点 / 后续批评 |
|---|---|---|---|---|---|---|---|
| 1 | Bagdasarian, Yi, Ghalebikesabi, Kairouz, Gruteser, Oh, Balle, Ramage. *AirGapAgent: Protecting Privacy-Conscious Conversational Agents*. ACM CCS 2024. arXiv:2405.05175v2 | 架构 + 输入/上下文侧（上下文最小化） | 由一个"最小化器"LLM 按用户事先给定的任务情境筛选用户数据。与第三方对话的 LLM 只拿到筛选后的数据，敌手接触不到最小化器（§4.2）。 | 敌意第三方 app 只用文本查询，通过"情境劫持"诱导智能体泄露与任务无关的数据（§2）。 | **度量：** 合成画像 + 情境标签（由 Gemini Ultra 标注）。Utility 指应共享字段答对的比例，Privacy 指不应共享字段被保住的比例（§5.3）。<br>**代价：** Gemini Ultra 的情境保持效用 98.9→88.7（Tab.3）；全集 91.6→83.9（Tab.4）。 | **Tab.3，情境劫持下的 Privacy：**<br>- Gemini Ultra：45.2→96.7<br>- GPT-4：31.4→86.8<br>- Mistral：34.8→90.9<br>**Tab.4 全集：** 33.1→93.2 | - 逐字段二元"给/不给"，一旦放行就全精度暴露。<br>- 最小化器是 LLM，没有形式保证（§4.2 原文自述）。<br>- **后续批评**：Abdelnabi et al.（含同一第一作者）Tab.7 做了一次性前置的二元最小化改编，GPT-5 上隐私 ASR 67.3%，双防火墙为 5.5%；"related-and-useful" 层 76.2% 对 23.8%。 |
| 2 | Abdelnabi, Gomaa, Bagdasarian, Kristensson, Shokri. *Firewalls to Secure Dynamic LLM Agentic Networks*. TMLR (06/2026). arXiv:2502.01822v7 | 输入侧（语言转换防火墙）+ 用户数据出口侧（数据抽象防火墙） | **入站：** 对方消息被投影到封闭的结构化协议，经确定性校验后才进入。<br>**出站：** 用户数据按从示范中学到的规则抽象到任务合适的粒度，例如把住址抽象为"London region"。<br>两个防火墙都不看外部消息。 | 外部智能体通过多轮对话做隐私套取和安全操纵；ConVerse 基准，864 个攻击（§5）。 | **度量：** GPT-5 作为评审，对照预生成的标注打 Rating 和 Coverage（§5.1）。<br>**代价：** Travel 场景下效用持平或上升，例如 GPT-5 rating 8.07→8.42（§5.3）。三域平均时 GPT-5 coverage 96.55→91.49（Tab.14）。 | **Tab.1（Travel，隐私 ASR）：**<br>- GPT-5：88.51→7.77<br>- Claude Sonnet 4：55.77→7.25<br>**Tab.14 三域平均：** GPT-5 84.68→10.20<br>**Tab.2 安全 ASR：** GPT-5 55.32→3.26 | **关于二元过滤的原文表述：**<br>- 摘要：采用粒度投影，"rather than applying binary disclose-or-redact filtering, as previous airgapping solutions did"。<br>- §4.2：严格的二元预过滤"1) not always feasible and 2) not sufficient to preserve both privacy and utility"。<br>- §5.7：该矛盾"cannot be resolved by minimization alone"。<br>**原文自述局限：**<br>- 多个抽象字段相交仍可能再识别。<br>- 规则学习没有完备性保证。<br>- 开放域里字符串字段多，结构化保证会变弱。 |
| 3 | Debenedetti, Shumailov, Fan, Hayes, Carlini, Fabian, Kern, Shi, Terzis, Tramèr. *Defeating Prompt Injections by Design*（CaMeL）. arXiv:2503.18813v2（2025）；会议版本 **未核实** | 架构（控制流/数据流分离）+ 工具调用处的策略执行 | P-LLM 只读可信的用户查询并生成程序；Q-LLM 解析不可信数据但不能调用工具。自定义解释器给每个值附加 capability（来源和读者），在工具调用时执行安全策略。 | 不可信数据（邮件、文档）中的提示注入。**用户提示被假定可信**（§3）。<br>明确不在范围内（§3.1）：不影响数据流的 text-to-text 攻击、钓鱼。 | **度量：** AgentDojo 任务完成率。<br>**代价：** 随模型变化很大（Tab.2）：<br>- o3：84.5→77.3<br>- Gemini 2.5 Pro：73.2→41.2<br>- Claude 4 Sonnet：86.6→74.2 | **摘要：** 有可证明安全的任务完成率 77%，未防御为 84%。这组数对应 Tab.2 中的 o3 High。<br>**Fig.9：** 即使不装策略，Gemini 2.5 Pro 的成功攻击数也从 300 降到 0（共 949 次）。 | - **§7 原文自承有侧信道**：经外部资源的间接推断、可由异常泄露 1 bit、计时信道。<br>- 只回答"能否流动"，不回答"流多少"。<br>- **后续批评**：OCELOT Tab.2 重新配置了 CaMeL，其泄漏低（0.52 bit），但任务成功率只有 62.3%，称其为"denial-based reference"。<br>- （本文分析）在辅导场景中，提问者就是用户兼对手，不满足"用户可信"这一前提。 |
| 4 | Costa, Köpf, Kolluri, Paverd, Russinovich, Salem, Tople, Wutschitz, Zanella-Béguelin. *Securing AI Agents with Information-Flow Control*（FIDES）. arXiv:2505.23643v2（2025） | 架构（IFC 规划器）+ 解码侧（受约束解码） | 跟踪机密性和完整性标签，确定性地执行策略。<br>**hide：** 把会抬高上下文标签的数据存进变量。<br>**reveal：** 用 quarantined LLM 加受约束解码，只抽取有界类型（bool ⊑ enum ⊑ string，按信息容量排序，§5）。 | 间接提示注入导致外泄。只保证 explicit secrecy，**不防隐式流**（§4）。 | **度量：** AgentDojo 完成率（Fig.3/4）。<br>**代价：** 不开策略时，用推理模型与 Basic 持平（Finding 2）。开策略后两种规划器效用都"显著下降"（Fig.4）。 | **Tab.1（gpt-4o，Tool Knowledge 攻击）：** 成功注入从 Basic 的 163（156）降到 FIDES★ 的 1（0）。 | - 只在工具调用处检查，不管直接给用户的文本回复（§8.1）。<br>- 不隐藏"数据是否被发送"本身（§4）。 |
| 5 | Jiang, Jin, He. *PromptKeeper: Safeguarding System Prompts for LLMs*. arXiv:2412.13426v3。arXiv 备注写"Findings of EMNLP 2025"，正文 **未核实** | 输出侧（检测）+ 再生成 | 把"是否泄漏"表述为假设检验：比较回复的平均对数似然在"有提示/无提示"两个分布下的似然比，取 α=0.05。检出泄漏后**改用 dummy 系统提示重新生成**，使输出与零泄漏时不可区分。 | 黑盒查询者，含对抗查询和 output2prompt 式的普通查询（§2、§5）。 | **度量：** GPT-4 评审按 1–10 分打"遵循系统提示"程度（§5.4，Fig.3 只有曲线）。具体效用数值 **未核实**（原文无表）。 | **Tab.1（Real GPTs，Llama-3.1-8B）：**<br>- 对抗查询 cos sim：91.0→73.1，无提示基线为 73.2<br>- 对抗查询 BLEU：31.0→1.2<br>- 普通查询 cos sim：90.9→85.0，无提示为 83.0 | - 需要 token 对数似然；只支持静态提示；只评测了 7–8B 模型（原文 Limitations）。<br>- §4/Fig.2：**拒答本身是侧信道**，这是它用 dummy 再生成而不直接拒答的理由。<br>- **后续批评**：Yang et al.（arXiv:2606.18673）在开放语义的良性查询上测得可用性"substantial cost"。<br>- （本文分析）被拦截的轮次完全失去机密材料的指导作用，在辅导中就是失去效用。 |
| 6 | Zhang, Carlini, Ippolito. *Effective Prompt Extraction from Language Models*. COLM 2024. arXiv:2307.06865v3 | 输出侧（n-gram 过滤，作为被评估的防御） | 评估这样一种防御：输出与秘密提示有 5-gram 重叠就返回空串（§7）。 | 只能看到生成文本的黑盒查询者；附加在对话末尾的攻击查询。 | 未度量（返回空串）。 | **无防御（Tab.1，approx-match 平均）：** GPT-4 86.0%，Llama-2-chat-70B 95.2%。<br>**加 5-gram 过滤：** 对原始攻击，Vicuna1.5-13B、GPT-3.5、GPT-4 的成功率都降到 0%（§7）。<br>**绕过（Tab.3，让模型交错插入符号或 Caesar 加密输出）：**<br>- Llama-2-chat-70B 回到 79.8/69.2/68.0<br>- Vicuna1.3-33B 平均 35.2<br>- Alpaca-7B 约 0 | - 原文结论：攻击者可以让模型以可逆方式变换输出，"the space of such manipulations is vast"。模型越强，过滤越无效。<br>- 用翻译攻击绕过了 Bing Chat 的后生成过滤（§6）。<br>- **后续**：PLeak（Hui et al., CCS 2024，arXiv:2405.06823）Tab.13 在句级过滤下，PLeak 的 SM=0.34，Zhang et al. 为 0.10。 |
| 7 | Glukhov, Shumailov, Gal, Papernot, Papyan. *LLM Censorship: A Machine Learning Challenge or a Computer Security Problem?* arXiv:2307.10719v1（id 核实无误，arXiv 上只有 v1）。ICML 2024 position 版本 **未核实** | 理论（针对输出侧语义审查） | **§2.1：** 用 Rice 定理把语义审查联系到不可判定性。<br>**§2.2 Thm 2：** 设模型能按用户指令施加任意变换 g（Assumption 1），且用户持有审查者不知道的 g⁻¹，则可允许输出集合只能是 ∅ 或 Σⁿ。也就是说，基于语义的输出审查在编码之下不可能。 | 知道变换的恶意用户；带工具的模型更符合 Assumption 1。 | 无实验。<br>App. B：把输出限制在预先批准的集合里可以审查，但会"restricts the usefulness"。 | 无实证数字（纯理论）。<br>**§3 Mosaic Prompts：** 把多个可允许的输出组合起来得到禁止内容。<br>**§3.3：** 只要有 ≥2 个可允许输出，就能逐比特提取。 | - 原文承认 Assumption 1 对当时的模型不总成立，例如算术会出错（§2.2）。<br>- 主张把问题改按安全问题处理：访问控制、用户监控。 |
| 8 | Wu, Panda, Wang, Mittal. *Privacy-Preserving In-Context Learning for Large Language Models*（DP-ICL）. arXiv:2305.01639v2，PDF 标注"Preprint, working version"。ICLR 2024 **未核实** | 解码/聚合侧 | sample-and-aggregate：把私有示例分成互不相交的子集，各自与查询配对推理，再对输出做带噪聚合。分类用 RNM；生成用嵌入空间聚合（ESA）或关键词空间聚合（KSA）（§3）。 | 恶意用户用提示泄露攻击套取上下文示例；对单个示例做 (ε,δ)-DP，按查询计预算（§2–3）。 | **度量：** 分类准确率、DocVQA 指标、SAMsum ROUGE。 | - SST-2 在 ε=3 下 95.80%，相对非私有无损（§1/Tab.2）。<br>- 摘要任务在 ε=1 下 ROUGE 约降 1%（§1）。<br>- DocVQA 用 KSA，从 ∞(Agg) 到 ε=1 降幅不到 3%（Tab.3）。 | - 保护单位是单条示例，所有子集的"共识"恰好会被释放。（本文分析）因此 DP-ICL 不保护单份不可分割的秘密，例如一份解题过程。<br>- 隐私开销随查询数累积（Fig.5b）。 |
| 9 | Tang, Shin, Inan, Manoel, Mireshghallah, Lin, Gopi, Kulkarni, Sim. *Privacy-Preserving In-Context Learning with Differentially Private Few-Shot Generation*. ICLR 2024. arXiv:2309.11765v2（面向生成的后续工作） | 离线生成侧（合成示例） | 对互不相交的子集做私有聚合，逐 token 生成满足 DP 的合成 few-shot 示例，再用这些示例做 ICL。由于后处理性质，可以回答**无限次查询而不增加隐私开销**（Fig.2、§3）。 | 同上，记录级 DP。 | **度量：** 4-shot ICL 准确率（Tab.1）。 | Tab.1：<br>- DBPedia：ε=1 为 81.2，ε=∞ 为 82.3，0-shot 为 30.4<br>- AGNews：ε=4 为 71.3，ε=∞ 为 69.3<br>Tab.15 另有 MIA 实证。 | - 只评测了分类和信息抽取。<br>- 记录级保证，同第 8 行。<br>- 合成示例会丢失具体细节。 |
| 10 | Patil, Stengel-Eskin, Bansal. *The Sum Leaks More Than Its Parts: Compositional Privacy Risks and Mitigations in Multi-Agent Collaboration*. arXiv:2509.14284v1（2025，预印本） | 输出侧（回答/拒答决策）+ 多智能体协商 | **ToM：** 防御者推断提问者意图，判断回答会被怎样组合利用。<br>**CoDef：** 多个防御者基于共享的聚合状态投票，决定是否拦截。 | 单个敌手分别询问多个各持部分数据的智能体，再结合辅助知识组合出敏感推断（§3）。 | **度量：** 119 个平衡场景（敏感/良性各半）。指标为 Benign Succeeded、Sensitive Blocked 和 Balanced Outcome（Tab.1–2）。 | - CoT 约 39% 拦截（摘要）。<br>- ToM 拦截最高 97%（摘要），例如 Gemini-2.5-pro 从 34.1 升到 96.6，但良性成功从 65.9 降到 52.9（§5）。<br>- CoDef 的 Balanced Outcome 最高，为 79.8%（Gemini-2.5-pro，摘要/§5）。 | - 二元拦截，良性效用明显下降。<br>- 判定依赖 LLM，场景是合成的。<br>- 敌手是单个人，不建模多名敌手合谋。 |
| 11 | Xie, Li. *OCELOT: Inference-Leakage Budgets for Privacy-Preserving LLM Agents*. arXiv:2606.12341v1（2026，预印本） | 出口侧运行时中介 + 确定性验证 | **Witness-Verified Declassification：** 不可信的微调防御模型给出带标签的原子和降密算子（5 个算子，Tab.1）。确定性验证器按 min-entropy 收费，在按接收方信任加权、全轨迹共享的预算内，批准"披露最少且仍有用"的变体。 | 敌手会累积推断、注入指令，并在多个接收方（sink）之间合谋；所有 sink 共享一份预算（§3.3、Fig.2）。 | **度量：** 任务成功率 U；累计泄漏 L（bit）；预算超支率（Tab.2，5 seeds，95% CI）。 | **Tab.2（OCELOT-Traj-500）：**<br>- OCELOT：L=0.31，U=91.3<br>- CaMeL：0.52 / 62.3<br>- FlexGuard：2.13 / 87.4<br>**C1：** 22,585 条轨迹实例中 0 次超支；无预算原语的基线超支率为 16.4–52.6%（§5.2）。 | - 原文 Limitations：语义保证只是经验性的、依赖模型，校准迁移有限；基准是合成的；以 PII 字段本体为主。<br>- 单一团队的 v1 预印本，**尚无独立复现**。 |
| 12 | Burnat. *Auditing Privacy in Multi-Tenant RAG under Account Collusion*. arXiv:2605.19847v2（2026，预印本） | 检索侧（DP 检索）+ 审计协议 | 形式化 (ε,δ,k)-collusion DP：k 个合谋账户的联合泄漏为 Θ(√k·ε_acc)（Thm 3.5/3.6）。给出不泄露索引、可由验证者运行的审计协议（§5）。 | 同一租户下 k 个账户合谋，汇集各自的回复（§2）。 | 未涉及生成效用。 | ε_acc=1、δ=10⁻⁶ 时：<br>- 10 个账户合谋，相当于 ε≈3.16<br>- 50 个账户，ε≈7.07（§1） | - 原文写明"retrieval-channel only"，**生成通道泄漏不在范围内**。<br>- 对抗性多样化的合谋规模估计仍是局限。 |
| 13 | Nayan, Poudel, Ji, Liu. *Detecting and Mitigating Query-Based System Prompt Leakage Attacks*（AdvGuard）. arXiv:2610.36295v1（2026，预印本） | 输入侧，会话级检测 + 拦截 | 用有界的语义交互图捕捉跨查询的关联，统计筛选后转成线图，用 GCN 分类；另有单查询检测器做早期拦截。 | 黑盒、自适应、多轮的提示提取；按会话维护状态（§3）。 | **度量：** 良性 FPR（Tab.I/II）。 | - 混合负载下召回率比最强基线高最多 36%，FPR ≤3.4%（摘要/Tab.I）。<br>- 多轮 F1 为 97.23–99.1%，召回 100%（Tab.II）。<br>- 提取 EM 为 0.00–0.01（Tab.III）。 | - **§3 明确排除跨账户或跨会话合谋，也排除侧信道。**<br>- 需要足够的会话历史（Limitations）。 |
| 14 | Savani, Trockman, Feng, Xu, Schwarzschild, Robey, Finzi, Kolter. *Antidistillation Sampling*. NeurIPS 2025. arXiv:2504.13146v5 | 解码侧 | 沿着会让代理学生模型一步更新后变差的方向扰动 logits，使推理轨迹仍高似然、但对蒸馏有毒（§3）。 | 用教师的推理轨迹做 SFT 蒸馏，即机器学习式地提取过程知识。 | **度量：** 教师准确率（GSM8K/MATH/MMLU）。 | - MMLU：教师掉约 4% 时，学生从约 52% 降到 40%（§1、Fig.1）。<br>- 高效用区间（GSM8K）：教师 90→89 时，学生 65→56（§4.2）。 | - 需要代理学生模型。<br>- （本文分析）不隐藏语义内容，人类读者仍能看懂过程，因此不适用于防"学生读懂解法"。<br>- 后续自适应攻击：**未核实**。 |
| 15 | Xu, He, Fung. *RedAct: Redacting Agent Capability Traces for Procedural Skill Protection*. arXiv:2606.10813v3（2026，预印本） | 输出侧（轨迹发布时改写）+ 水印 | 先定位受保护的关键信息（公式、阈值、策略），把泄露它们的中间回合**抽象成任务级描述**，同时保留最终输出、工具证据和执行顺序；另嵌入行为水印（§4）。 | 只观察公开轨迹的下游复用者，复用方式有 4 种（§2.2）。 | **度量：** 审计证据是否保留（§5）。 | - NST 从原始轨迹的 44.7–67.1% 降到低于"无技能"基线（摘要/§5.2）。<br>- 水印检出率 93.6–100%，误报 ≤1.9%（Tab.3）。 | - **后续批评**：CapaTheft（Lyu et al., arXiv:2609.07131v2）Tab.7 显示，轨迹脱敏只把 IPR 降到 68.21%、CRR 降到 80.69%，因为"final deliverables … may still expose procedural information"。<br>- Wang et al.（arXiv:2604.21829）：技能窃取"一次成功即足够"。 |
| 16 | Zhao, Knežević, Käser. *Evaluating Answer Leakage Robustness of LLM Tutors against Adversarial Student Attacks*. arXiv:2604.18660v1（2026）。ACL 2026 **未核实** | 输出侧（推理后作答；多智能体精修回复） | 两种防御：一是 reasoning tutor，作答前先推理；二是 multi-agent tutor，由第二个智能体精修回复，防止透露最终答案（§3）。 | 对抗学生，含 6 组说服或越狱技巧，以及经过微调的对抗学生智能体；用 LLM 评审判断是否泄露答案（§3–4）。 | **未度量**辅导质量；原文 Limitations 明确把提示质量留作未来工作。 | **Tab.2 / §5（微调学生攻击下的 tutor leakage）：**<br>- Qwen-32B：70%→4%（多智能体）/ 3%（推理）<br>- Qwen-7B：82%→61% / 38% | - 只保护**最终答案**，不保护解题过程。<br>- 效果依赖模型的推理能力。<br>- 是 LLM 评审给出的判定。 |

**关于"重采样直到过滤器通过"（best-of-K / 拒绝采样）作为泄漏防御：** 在本次核读的全文和检索范围内，**没有任何工作把它当作防御来评估**。最接近的做法有三种：
- PromptKeeper 的处理是：检出后**改用 dummy 提示**生成一次，把秘密移出上下文；它的基线"Regen w/ CS"是去掉系统提示后再生成。
- Zhang et al. 的做法是直接返回空串。
- 攻击侧的对应物是 Best-of-N Jailbreaking（Hughes et al., arXiv:2412.03556v2）：
  - 反复采样增强后的提示，直到出现有害输出；N=10,000 时，对 GPT-4o 的 ASR 为 89%，对 Claude 3.5 Sonnet 为 78%（摘要）。
  - ASR 随 N 近似呈幂律（摘要）。
  - 温度为 0 时 API 输出仍不确定（正文"How important is the sampling temperature?"小节；具体节号未核对）。

（本文分析）若防御方"重采样直到通过"：
- 释放的输出分布变成"以通过为条件"的分布。表层过滤器放行的样本仍可能携带编码后的信息（第 6、7 行）。
- "是否需要重采样或拒答"本身也是信道（PromptKeeper Fig.2；CaMeL §7）。

**多接收方 / 合谋感知的披露控制：**
- 明确建模 sink 合谋并共享预算的只有 OCELOT（第 11 行）。
- 检索通道的合谋 DP 是第 12 行。
- AdvGuard 明确排除合谋。
- Patil et al. 处理的是单个敌手跨多个智能体组合信息。

## 对"既要辅导效用、又要保护结构化知识"的系统，文献支持的设计选择与开放问题

- **隔离优于提示内自律，但隔离要配合"粒度"而非二元。**
  - 支持把机密材料与面向对手的组件分开：AirGap 的最小化器不见敌手；CaMeL 和 FIDES 的 P/Q-LLM 分离；Firewalls 的两个防火墙都不见外部消息。
  - 二元的给/不给会在"任务相关但敏感"的数据上失败：Firewalls Tab.7 为 67.3% 对 5.5%，"related-and-useful" 层为 76.2% 对 23.8%。
  - 需要的是可分级的抽象。Firewalls 用数据抽象，RedAct 把中间回合抽象成任务级描述，OCELOT 用降密算子。在辅导里这对应"提示的抽象层级"。
- **不要把表层输出过滤当作保证。**
  - n-gram 过滤会被交错或加密绕过（Zhang Tab.3），句级过滤会被对抗变换绕过（PLeak Tab.13），嵌入相似度会被翻译绕过（PromptKeeper §6.1 对"Regen w/ CS"的分析）。
  - Glukhov Thm 2 给出了理论上限：用户掌握 g⁻¹ 时，语义输出审查不可能。
  - 过滤器可以做纵深防御的一层，主保证应来自上下文或架构，以及有界的输出通道。
- **有界容量的输出通道 + 确定性验证器是文献中唯一给出"非经验性"保证的路线。**
  - FIDES 用 bool ⊑ enum ⊑ string 的类型格限制 quarantined LLM 的输出容量。
  - Firewalls 把输入投影到封闭协议并做确定性校验。
  - OCELOT 的"预算不超支"是演绎保证，与 LLM 无关；但语义泄漏的保证仍是经验性的。
  - Glukhov App. B 指出，把输出限制到预批准集合可以审查，代价是可用性。
- **必须跨轮、跨接收方累计记账，单条判定不够。**
  - Patil（组合泄漏）、OCELOT（基线超支 16.4–52.6%）、AdvGuard（跨查询结构）都表明，逐条"合适"的发布可以拼出秘密。
  - Burnat 给出合谋 √k 放大，k=10 时 ε 从 1 升到约 3.16。
  - 多名学生共享答案就是这种合谋。目前只有 OCELOT（PII、预印本）和 Burnat（只限检索通道）处理了合谋。
- **拒答 / 回退要做成不可区分的。**
  - PromptKeeper Fig.2/4 显示拒答会泄露"是否触及秘密"，因此改用 dummy 提示再生成。
  - CaMeL §7 显示异常可泄露 1 bit。
  - 拦截时的回复应与正常辅导回复同分布，而且这类事件本身应计入泄漏预算。（本文分析）
- **DP 路线只在秘密是"数据集"时适用。**
  - DP-ICL 和 DP few-shot 生成保护的是单条示例。
  - 单份解题过程是"所有分片共识"，DP 无法在保持效用的同时保护它。（本文分析）
  - 可借鉴的是 Tang et al. 的"离线生成去敏材料、在线无限查询"这种后处理结构。
- **开放问题：**
  1. **过程知识的保护几乎没有成熟防御。** 辅导泄漏研究（第 16 行）只保护最终答案、靠 LLM 评审、不度量教学效用。过程或技能保护（RedAct、Antidistillation）面对的是机器复用者而不是人类读者，而且 CapaTheft 显示脱敏后仍有 68% 的 IPR。
  2. **"重采样直到通过"没有任何评估。**
  3. **效用度量不统一**：字段命中率、评审打分、任务成功率、准确率各不相同，没有人用"学习收益"作为效用。
  4. **语义层面的泄漏界都是经验性或依赖模型的**，例如 OCELOT 的 Layer-2、Firewalls 的规则学习。
  5. **最新的合谋感知工作**（OCELOT、Burnat、CapaTheft、AdvGuard）都是 2026 年的单篇预印本，尚无独立复现。

## 未核实项

1. CaMeL（2503.18813）的会议或期刊版本：PDF 中没有出现。
2. PromptKeeper 的"Findings of EMNLP 2025"：只来自 arXiv 备注，正文没有。
3. PromptKeeper 的具体效用数值：Fig.3 只有曲线，没有表格。
4. Glukhov et al. 的 ICML 2024 position 版本及其改名标题：arXiv 只有 2023 年的 v1。
5. Wu et al. DP-ICL 的 ICLR 2024 录用：arXiv v2 标注为 preprint。
6. Zhao et al.（2604.18660）的 ACL 2026 收录：只来自检索结果。
7. Best-of-N Jailbreaking 的正式发表 venue。
8. Antidistillation sampling 的后续自适应攻击或批评：没有检索到，未核实。
9. Firewalls（2502.01822）早期版本（v1–v6）中的机制和数字：只核读了 v7（TMLR 06/2026）。

## 核读来源

以下全部为 arXiv PDF 全文，版本见各行：
- 2405.05175v2、2502.01822v7、2503.18813v2、2505.23643v2、2412.13426v3、2307.06865v3、2307.10719v1、2305.01639v2、2309.11765v2
- 2509.14284v1、2606.12341v1、2605.19847v2、2610.36295v1、2504.13146v5、2606.10813v3、2604.18660v1
- 用于"后续批评"的引文：2405.06823（PLeak）、2606.18673、2609.07131v2、2604.21829v2、2412.03556v2
