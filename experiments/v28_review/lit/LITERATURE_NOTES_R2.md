# LITERATURE_NOTES_R2：后验上限 + 后验/先验放大上限 的文献核实

核实日期：2026-12-18。只读了出版社页、doi.org、Crossref 元数据、arXiv 和作者主页上的官方 PDF。没有调用付费 API，也没有注册账号。
DOI 规则：只有 `https://doi.org/<DOI>` 返回 302 跳转，且 Crossref 返回的题名和作者与本条一致时，才写出 DOI。
标注规则：“原文”指我从 PDF 文本层读到的内容；“本文推导”是我自己写的推导，原文里没有；“未核实”指没读到全文，或者公式字形无法解码。

待比较的约束（下文记为 (★)）：

    P(K=v | O) ≤ cap(p0),  cap(p0) = min{ max(θ, p0), λ·p0 },  p0 = P(K=v)（攻击者初始背景下的先验）

取 λ ≥ 1 时，cap 是分段函数（本文推导）：
- p0 ≤ θ/λ 时，cap = λ·p0，比值约束起作用；
- θ/λ < p0 ≤ θ 时，cap = θ，绝对上限起作用；
- p0 > θ 时，cap = p0，即“不许再升高”。

---

## 1. Evfimievski, Gehrke, Srikant (PODS 2003)

- 引用：A. Evfimievski, J. Gehrke, R. Srikant. Limiting privacy breaches in privacy preserving data mining. PODS 2003, pp. 211–222.
- DOI：10.1145/773153.773174（doi.org 能解析，Crossref 题名和作者一致）
- 读到的版本：作者主页 PDF https://www.cs.cornell.edu/aevf/research/PODS_2003.pdf 。正文可读，但数学符号用的是自定义字体编码，部分字形解码不出来。

**原文定义了什么**
- **Def. 1（ρ1-to-ρ2 breach）**：对某个性质 Q(x)，若存在某个随机化输出 y，使先验 P[Q(X)] ≤ ρ1，且后验 P[Q(X) | Y=y] ≥ ρ2（0<ρ1<ρ2<1，并假设 P[Y=y]>0），则称发生了 breach。
  - 后验这一侧是 ≥ 还是 >，因字形问题无法确认。Rastogi–Suciu–Hong (VLDB 2007) 转述时用的是 “posteriori > ρ2”。
- **Def. 2**：分成两类。
  - 上行 (upward) ρ1-to-ρ2 breach：P[Q1(X)] ≤ ρ1 且 P[Q1(X)|Y=y] ≥ ρ2。
  - 下行 (downward) ρ2-to-ρ1 breach：P[Q2(X)] ≥ ρ2 且 P[Q2(X)|Y=y] ≤ ρ1，等价于把 ¬Q2 代入：先验 ≤ 1−ρ2，后验 ≥ 1−ρ1。
  - 两类都是“逐性质 Q、逐输出 y”的 worst-case 定义。
- **Def. 3（at most γ-amplifying for y）**：对所有 x1, x2，转移概率比 p[x1→y] / p[x2→y] ≤ γ。若对所有 y 都成立，则称该算子 at most γ-amplifying。
- **Statement 1**：若随机化算子对 y 是 γ-amplifying，且条件 (3) 成立，则公开 y 对任何性质都不会造成上行 ρ1-to-ρ2 breach 或下行 ρ2-to-ρ1 breach。这一结论与先验分布无关。
  - 条件 (3) 的字形只能部分解码，可见结构与 (ρ2/ρ1)·((1−ρ1)/(1−ρ2)) > γ 一致。确切写法**未核实**。
- 文中还提出了 “worst-case information”：把互信息里对输出的期望换成最大值，这与下文第 6 节 (b) 相关。

**问题 1 的回答**
“不存在 ρ1-to-ρ2 上行 breach” 等价于：对一切性质 Q 和一切输出 y，只要 P[Q] ≤ ρ1，就有 P[Q|y] < ρ2。这是对 Def. 1 取否定（本文推导，等价关系成立）。所以它是一个**阶跃型**的“先验低则后验不高”条件，不是比值条件。

**γ-amplification 如何蕴含比值界（本文推导）**
由 Bayes 公式，
P(x|y)/P(x) = p[x→y] / Σ_x' P(x') p[x'→y] ≤ p[x→y] / min_x' p[x'→y] ≤ γ。
因此 γ-amplification 对任意先验、任意性质都给出“后验/先验 ≤ γ”。这就是 (★) 里 λ 那一项的机制级（与先验无关的）充分条件。

**与 (★) 的对应：部分对应**
- (★) 的 θ 项对应 “ρ1 = ρ2 = θ” 的阶跃条件（先验 ≤ θ 时后验 ≤ θ）。
- (★) 的 λ 项可以看作一族 (ρ1 = p0, ρ2 = λp0) 条件的并。
- Evfimievski 等没有把“绝对上限”和“比值上限”取 min 组合起来，作为对单个固定先验的约束。

---

## 2. Kasiviswanathan & Smith，“On the ‘Semantics’ of Differential Privacy: A Bayesian Formulation”

- 引用：S. P. Kasiviswanathan, A. Smith. Journal of Privacy and Confidentiality 6(1), 2014；arXiv:0803.3946（读的是 v4，2023-01-23）。
- DOI：10.29012/jpc.v6i1.634（能解析，Crossref 一致）；arXiv DOI 10.48550/arXiv.0803.3946（能解析）。

**原文定义了什么**
- **Def. 2.1（ε-semantic privacy）**：对一切信念分布 b、一切 transcript t、一切 i，要求
  SD( b̄0[·|t], b̄i[·|t] ) ≤ ε。
  - b̄0 是真实世界的后验；b̄i 是把第 i 人数据替换掉之后那个世界的后验。
  - SD 是统计距离（statistical difference）。
- **Theorem 2.2**：ε-DP 蕴含 ε′-semantic privacy，其中 ε′ = e^ε − 1。反过来，在 ε ≤ 0.45 时，ε/2-semantic 蕴含 3ε-DP。
- **Def. 2.3**：(ε,δ) 版本，允许以 1−δ 的概率（对 t 取）满足。

**问题 2 的回答**
- 比较的是**后验对后验**（有我 vs 没有我），不是后验对先验。
- 用的是统计距离（加性），不是比值界。
- 原文明确说明了原因：Dwork–Naor 和 Kifer–Machanavajjhala 的不可能性结果意味着，任何给出非平凡信息的机制，都不可能对所有分布满足 prior-to-posterior 定义。这正是他们改用 posterior-to-posterior 的动机。

**与 (★) 的对应：不对应**
但这条对本文有提醒作用：(★) 是 prior-to-posterior 约束，只能对**一个建模好的先验**（或一个受限的先验类）成立，不能声称对任意背景知识都成立。

---

## 3. Kifer & Machanavajjhala，Pufferfish (ACM TODS 2014)

- 引用：D. Kifer, A. Machanavajjhala. Pufferfish: A Framework for Mathematical Privacy Definitions. ACM TODS 39(1): 3:1–3:36, 2014。
- DOI：10.1145/2514689（能解析，Crossref 一致）。
- 读到的版本：https://users.cs.duke.edu/~ashwin/pubs/pufferfish_TODS.pdf

**原文定义了什么**
- **Def. 3.4，式 (1)(2)**：对所有 (s_i, s_j) ∈ S_pairs、所有满足 P(s_i|θ)≠0 且 P(s_j|θ)≠0 的 θ ∈ D、所有输出 ω，要求
  P(M(Data)=ω | s_i, θ) ≤ e^ε · P(M(Data)=ω | s_j, θ)，并且 i、j 对调后也成立。
- **Sec. 3.1**：上式等价于赔率比条件
  e^{−ε} ≤ [P(s_i | M=ω, θ) / P(s_j | M=ω, θ)] / [P(s_i|θ) / P(s_j|θ)] ≤ e^ε。
  - 这里的赔率是**一对互斥秘密 s_i 与 s_j 之间**的相对赔率，不是 “v 对 ¬v” 的赔率。
- 是逐输出 ω 的 worst-case 条件，并且对 D 中每个攻击者先验都要成立。
- 没有绝对后验上限。

**是否蕴含后验/先验比值界（本文推导）**
如果对 s_i，S_pairs 包含 (s_i, s_j) 对所有互斥且穷尽的 s_j，那么
P(s_i|ω)/P(s_i) = L_i / Σ_j P(s_j) L_j ≤ e^ε，
其中 L_j = P(ω|s_j)，并用到 L_j ≥ e^{−ε} L_i。所以在“与所有替代值配对”的 S_pairs 下，Pufferfish 蕴含 P(s_i|ω) ≤ e^ε·P(s_i)。如果 S_pairs 只包含部分配对，则不一定蕴含。

**与 (★) 的对应：部分对应**
- 只覆盖 λ 项，并且是在先验类 D 上统一成立。
- 不含 θ 项。

---

## 4. Clarkson, Myers, Schneider，“Quantifying information flow with beliefs”（JCS 2009）

- 引用：M. R. Clarkson, A. C. Myers, F. B. Schneider. Journal of Computer Security 17(5): 655–701, 2009。
- DOI：10.3233/JCS-2009-0353（能解析，Crossref 一致）。
- 读到的版本：**JCS 正式版全文没读到**（sagepub 连接失败）。读的是：
  - 前身会议版 “Belief in Information Flow”（CSFW 2005），PDF 来自 https://www.cs.purdue.edu/homes/xyzhang/spring07/Papers/myers2.pdf ；
  - Cornell eCommons 上 TR2007-2075（同题技术报告）的摘要页 https://ecommons.cornell.edu/handle/1813/5766 。

**原文（CSFW 2005 版）定义了什么**
- 单次实验 (experiment) 的信息流定义为
  Q(⟨E, b′_H⟩) = D(b_H → σ̇_H) − D(b′_H → σ̇_H)，
  即攻击者先验信念与后验信念相对于真实高状态（点质量）的相对熵距离之差。度量的是**准确度的提升**，不是不确定度的减少。
- 是逐实验、逐观察的量，可以为负（误导信息，misinformation）。期望流是在此基础上另外定义的（Sec. 4.4）。

**本文推导**
真实状态是点质量时，D(b → σ̇_H) = −log2 b(σ_H)。因此
Q = log2( b′(σ_H) / b(σ_H) )，
即“**真实秘密取值**的后验/先验比值的对数”。这与原文的数值例一致：先验 0.02、后验 1，对应 5.6439 bit = −lg 0.02。

**与 (★) 的对应：部分对应**
- Clarkson 等给出的是逐观察的对数比值**度量**，只针对真实取值，不是对所有 v 的约束。
- 没有绝对上限，也没有阈值执行机制。
- JCS 2009 正式版里的具体编号和措辞**未核实**。

---

## 5. Mardziel, Magill, Hicks, Srivatsa (JCS 2013)

- 引用：P. Mardziel, S. Magill, M. Hicks, M. Srivatsa. Dynamic enforcement of knowledge-based security policies using probabilistic abstract interpretation. Journal of Computer Security 21(4): 463–532, 2013。
- DOI：10.3233/JCS-130469（能解析，Crossref 一致）。
- 读到的版本：作者主页扩展版 https://www.cs.umd.edu/~mwh/papers/beliefpol-extended.pdf （2013-01-24）。

**原文定义了什么**
- **Def. 3（Knowledge Threshold Security）**：令 δ′ = [[S]]δ。查询 S 是 threshold secure，当且仅当对所有可能的低输出 σ_L（在 δ′ 支撑上）和所有高状态 σ′_H，都有 (δ′|σ_L ↾ H)(σ′_H) ≤ t。
  - 也就是：**每个可能输出**下，每个秘密取值的后验都不超过**绝对阈值 t**。
  - 策略可以对不同的秘密子集分别设阈值（例如生日 t=0.2，生日+年份 t=0.05）。
- 原文把它与 Smith 的期望型条件脆弱性（Def. 37，对输出取期望）对比，指出自己的 V* 取 max over σ_L，因此更强。原文说法：“considers each output individually”。
- 采用 worst-case 的理由：拒绝决策本身不能泄露秘密，即可模拟性 (simulatable)。
- 原文提到 worst-case 度量此前已被 Köpf & Basin (CCS 2007) 简要讨论过。
- 信念是在线、按查询序列更新的，即多轮。
- **Sec. 8.1** 讨论了：
  - 先验估计不准时，可维护一组信念 Δ，要求每个 δ ∈ Δ 都满足阈值；
  - 合谋 (collusion) 时，可用全局信念，或同时检查全局信念和各个查询者的信念。

**问题 5 的回答**
策略形式**只有绝对阈值 t**。正文中没有读到“相对先验”（比值或增量）的策略形式。

**与 (★) 的对应：部分对应**
- 是 (★) 中 θ 项的直接先例：逐输出、固定建模先验、多轮在线、拒答。
- 缺少 λ·p0 比值项和 max(θ, p0) 的回退。
- 合谋和多信念只停留在讨论层面，没有形式化，也没有 LP 化。

---

## 6. Alvim et al. (CSF 2014) 与 Braun, Chatzikokolakis, Palamidessi (MFPS 2009 / ENTCS 249)

### 6a. Alvim, Chatzikokolakis, McIver, Morgan, Palamidessi, Smith

- 引用：Additive and Multiplicative Notions of Leakage, and Their Capacities. CSF 2014, pp. 308–322。
- DOI：10.1109/CSF.2014.29（能解析，Crossref 一致）。
- 读到的版本：https://www.trustworthy.systems/publications/nicta_full_text/8277.pdf

**原文定义了什么**
- 先验脆弱性 V[π] = max_x π_x。
- 后验脆弱性 V[π,C] = Σ_y p(y)·V[p_{X|y}]，**是对输出取期望**。
- min-entropy 泄露 L(π,C) = lg( V[π,C] / V[π] )，即乘性泄露的对数形式。
- g-vulnerability 和 g-leakage 的定义方式相同（后验也取期望）。加性版本是两者之差。
- min-capacity = 对所有先验取 max 的乘性泄露，在均匀先验处取到，等于 lg Σ_y max_x C_{x,y}。
- **Theorem 10**：取增益函数 g_π(x,x′) = a/π_x（当 x=x′ 时，否则为 0，a = min_x π_x），对任意 C 都有 L_{g_π}(π,C) = ML(C)。

**本文推导**
在 g_π 下，单个输出 y 的后验 g-脆弱性正比于 max_x p(x|y)/π_x，也就是“逐输出的最大后验/先验比值”。但 L_{g_π} 是把它按 p(y) **加权平均**后再除以先验项，所以仍然是期望型量。

### 6b. Braun, Chatzikokolakis, Palamidessi

- 引用：Quantitative Notions of Leakage for One-try Attacks. ENTCS 249: 75–91, 2009（MFPS XXV）。
- DOI：10.1016/j.entcs.2009.07.085（能解析，Crossref 一致）。
- **原文全文未读到**：HAL、CORE、ScienceDirect 均返回 403。
- 二手来源：Andrés 的博士论文 arXiv:1111.2760（Sec. 3.2.3、Def. 3.6.1）把 BCP09 记为：
  - 加性泄露 V(X|Y) − V(X)；
  - 乘性泄露 V(X|Y)/V(X)；
  - 其中 V(X|Y) = Σ_y max_x P(y|x)P(x)，是期望型；
  - 以及对先验取 max 的 “maximum leakage” ML×、ML+。

**问题 6 的回答**
- 乘性 Bayes 泄露和 Bayes/min-capacity 都是**期望型**（对 y 平均），capacity 是对先验取 sup，但不是对输出取 sup。
- 在 6a、6b 中没有读到“逐输出 worst-case”的版本。
- 逐输出版本在其它文献里有：
  - Mardziel 等的 V*（绝对值）；
  - Evfimievski 等的 worst-case information；
  - Saeidian 等的 pointwise maximal leakage（见补充 B，比值）。

**与 (★) 的对应：不对应**
它们是期望型度量，不能直接给出逐输出的约束。

---

## 7. 统计披露控制中的 (p,q) / prior–posterior 规则

- 书目（只核实了 DOI 和元数据，**书的正文未读**）：
  - A. Hundepool, J. Domingo-Ferrer, L. Franconi, S. Giessing, E. S. Nordholt 等，Statistical Disclosure Control. Wiley, 2012。DOI：10.1002/9781118348239（能解析，Crossref 一致）。
  - L. Willenborg, T. de Waal，Elements of Statistical Disclosure Control. Lecture Notes in Statistics, Springer, 2001。DOI：10.1007/978-1-4613-0121-9（能解析，Crossref 一致）。
- ESSnet 版 SDC Handbook（https://research.cbs.nl/casc/SDC_Handbook.pdf ）已下载，但文本层编码无法提取，**未核实**。
- 实际读到的官方来源：
  - NIST 术语表 “p,q rule” 条目（https://csrc.nist.gov/glossary/term/p_q_rule ，来源 NIST SP 800-188）：外部人员在发布前能把某个贡献者的值估计到 q% 以内，发布后能估计到 p% 以内。原文说法：“the ratio p/q represents the information gain”。
  - BLS 论文 O’Malley & Ernst (2007)，“Practical Considerations in Applying the pq-Rule for Primary Disclosure Suppressions”（https://www.bls.gov/osmr/research-papers/2007/pdf/st070080.pdf ）。
    - 当 (p/q)·x1 > T − x1 − x2 时（等价于 Σ_{i≥3} x_i < (p/q)·x1），单元格应抑制，其中 p < q。
    - 直观解释：第二大贡献者 x2 已知其余部分在 q% 以内，问它能否把最大贡献 x1 估计到 p% 以内。
    - 原始出处（Cox 1980/1981，FCSM Working Paper 22）**未读**。

**与 (★) 的对应：不对应（只有概念类比）**
- pq 规则约束的是数值估计**区间精度**从 q% 收紧到 p% 的程度，是确定性的区间推理，不涉及后验概率。
- 它与 (★) 只有“限制相对于先验知识的增益”这一层概念上的相似。

---

## 8. Machanavajjhala–Gehrke–Götz ε-privacy (PVLDB 2009) 与 Rastogi 等

### 8a. ε-privacy

- 引用：A. Machanavajjhala, J. Gehrke, M. Götz. Data Publishing against Realistic Adversaries. PVLDB 2(1): 790–801, 2009。
- DOI：10.14778/1687627.1687717（能解析，Crossref 一致）。
- 读到的版本：https://www.cs.cornell.edu/~goetz/pdf/e_privacy.pdf

**原文定义了什么**
- **Def. 4（ε-Privacy）**：若对某个输出 T_pub、某个个体 u、某个敏感谓词 φ(u)，下面任一式成立，则违反 ε-privacy：
  - p_in / p_out > ε；
  - (1 − p_out) / (1 − p_in) > ε。
- p_in 是含 u 的发布下的后验；p_out 是从数据中移除 u 后的后验（式 (2)(3)）。先验是 Dirichlet D(σ)，σ 是“固执度 (stubbornness)”。

**问题 8 的回答：不是**
- ε-privacy 是“**后验对后验**（有 u / 无 u）”的比值，外加补事件的比值。
- 不是“后验/先验 ≤ e^ε 加绝对后验”的组合。
- ε 本身就是比值上界，不是 e^ε 的指数形式。
- 原文相关工作一节把 (ρ1,ρ2)-privacy 和 γ-amplification 描述为对先验与后验之间“point-wise distance”的约束。

### 8b. Rastogi, Hay, Miklau, Suciu (PODS 2009)

- 引用：Relationship Privacy: Output Perturbation for Queries with Joins. PODS 2009, pp. 107–116。
- DOI：10.1145/1559795.1559812（能解析，Crossref 一致）。
- 读到的版本：https://people.cs.umass.edu/~miklau/assets/pubs/pods09/rastogi09relationship.pdf

**原文定义了什么**
- **Def. 2.3（(ε,γ)-adversarial privacy）**：对所有输出 O、所有元组 t、所有先验 P ∈ 𝒫，有
  P(t|O) ≤ e^ε·P(t) + γ。
  - 原文强调这是逐输出的，原文说法：“is not an average-case guarantee”。
  - 不防负向泄露。
- **Def. 2.4**：(ρ,k)-bounded 攻击者，指边际概率要么等于 1（最多 k 个元组），要么小于 ρ。

**与 (★) 的对应：部分对应**
- 它是“乘性 + 加性”的**和式**放宽：e^ε·p0 + γ，比 max 更宽。
- (★) 是两者的 **min（交集）**，更严格。
- (★) 在单个先验上蕴含 (ln λ, 0)-adversarial privacy（本文推导）。

### 8c. 补充 A：Rastogi, Suciu, Hong (VLDB 2007) 的 (d,γ)-privacy（检索中发现，是与 (★) 最接近的一篇）

- 引用：V. Rastogi, D. Suciu, S. Hong. The Boundary Between Privacy and Utility in Data Publishing. VLDB 2007, pp. 531–542。
- PDF：https://www.vldb.org/conf/2007/papers/research/p531-rastogi.pdf （另有 arXiv:cs/0612103）。
- DOI：**未核实**。我没有找到这篇 VLDB 2007 论文的 DOI，所以不写。

**原文定义了什么**
- **Def. 2.3**：对所有 d-independent 攻击者、所有视图 V、所有满足 Pr1[t] ≤ d 的元组 t，要求同时满足
  - d/γ ≤ Pr12[t|V] / Pr1[t]（负向泄露的比值下界）；
  - Pr12[t|V] ≤ γ（正向泄露的**绝对后验上界**）。
- 原文说明：
  - 正向部分正是 Evfimievski 的 (ρ1=d, ρ2=γ) breach；
  - 负向部分改为相对形式，即后验下降不超过 d/γ 倍。

**与 (★) 的对应：部分对应（是已知文献中“绝对后验上限 + 后验/先验比值”同时出现的最接近形式）**
差异在于：
1. (d,γ) 的比值界是**下界**（防止后验下降），而 (★) 的比值界是**上界**；
2. (d,γ) 只对先验 ≤ d 的元组施加约束，没有 max(θ, p0) 回退；
3. (d,γ) 是对先验类（d-independent）统一成立，不是对单个建模先验。

### 8d. 补充 B：逐输出比值界的现成形式（检索中发现）

- **Saeidian, Cervia, Oechtering, Skoglund，Pointwise Maximal Leakage**，IEEE Trans. Inf. Theory 69(12): 8054–8080, 2023。
  - DOI：10.1109/TIT.2023.3304378（能解析，Crossref 一致）；arXiv:2205.04935（读的是 v2）。
  - **原文 Theorem 1**：ℓ(X→y) = log max_x P_{X|Y=y}(x) / P_X(x)。
  - 即在**固定先验**下，对**单个输出 y** 取最大后验/先验比值。ε-PML 就是要求 ℓ(X→y) ≤ ε。
  - 文中证明互信息 ≤ E_y[ℓ(X→Y)]，把逐输出量和期望量联系起来。
  - **与 (★) 的对应**：λ 项（λ = e^ε，固定先验、逐输出）**与 ε-PML 相同**，但 PML 没有 θ 项。
- **Jiang, Li, Tandon，Local Information Privacy (LIP)**，arXiv:2001.02385。
  - 是否正式发表，以及发表的 DOI，**未核实**。
  - LIP 的定义是从 PML 论文的 Def. 15 转引的（二手）：对所有 y、x，e^{−ε} ≤ P(x|y)/P(x) ≤ e^ε。
  - LIP 原文 PDF 已下载，但文本还没提取完，**原文定义未核实**。
  - 摘要（原文）说明 LIP 显式建模攻击者的先验，并提出了在 LIP 约束下最小化 MSE 的**优化框架**。
  - **与 (★) 的对应**：λ 项对应 LIP 的上界一侧。

---

## 结论（≤15 行）

(a) 在已核实的文献里，**没有找到与 (★) 完全相同的 min{max(θ,p0), λ·p0} 形式**。但它的两个组成部分都已有先例：
- 绝对上限 θ：Mardziel 等的阈值 t（逐输出、固定先验、多轮）；Evfimievski 的 ρ2；(d,γ) 中的 γ。
- 比值上限 λ：ε-PML / LIP 上界（逐输出、固定先验）；adversarial privacy 的 e^ε（叠加 +γ）；γ-amplification；配对完整时的 Pufferfish。

最接近的一篇是 Rastogi–Suciu–Hong 2007 的 (d,γ)-privacy：它同时用了“后验 ≤ γ 的绝对上界”和“后验/先验 ≥ d/γ 的比值下界”。与 (★) 的差别在于比值的方向、适用范围（只管先验 ≤ d 的元组），以及先验类和单一先验之别。

(b) 逐输出比值界（PML、LIP、Mardziel 的 V*、Evfimievski、adversarial privacy）要求每个可能的 y 都满足约束，因此可以作为拒答或执行条件，且拒答本身不泄露秘密（Mardziel 的可模拟性论证）。乘性 Bayes 泄露和 capacity（Braun 2009、Alvim 2014）是 Σ_y p(y)·(…) 的期望量：低概率输出可以有很大的比值，但仍然“平均合格”。数值上，期望量 ≤ 逐输出的最大值（PML 文中已证明互信息 ≤ E_y[ℓ]）。

(c) 本文如果采用 (★)，以下几点只能写成“沿用或借鉴”，并应引用对应文献：
- 后验绝对阈值：Mardziel 2013；
- 后验/先验比值：PML、LIP、Evfimievski 2003；
- 逐输出 worst-case 判定：Mardziel、Evfimievski；
- prior-to-posterior 只对给定或受限的先验有意义：Kasiviswanathan–Smith、Kifer–Machanavajjhala。

可能的增量需要谨慎表述，前提是本文确实做到了：
- max(θ, p0) 的回退分支，即先验已高的取值“不准再升高”，在已读文献中没有见到；
- 在多轮、多联盟（合谋）信念下的联合执行：Mardziel 只是讨论了合谋，没有形式化；
- 在结构化资产取值上写成 LP 可解的形式。注意：LIP 已有在比值约束下做优化设计的框架，所以“LP 化”本身不宜单独称为创新，应强调结构化取值和多联盟这些具体约束。

## 未核实条目汇总

1. Evfimievski 2003 Statement 1 条件 (3) 的确切写法，以及 Def. 1 后验一侧是 ≥ 还是 >（PDF 数学字形无法完全解码）。
2. Clarkson 等 JCS 2009 正式版全文（只读了 CSFW 2005 前身版和 2007 TR 摘要）。
3. Braun 等 2009 原文全文（HAL、CORE、ScienceDirect 均 403；定义来自 Andrés 论文转述）。
4. Hundepool 等 2012、Willenborg & de Waal 2001 的书中正文（只核实了 DOI 和元数据）；ESSnet SDC Handbook 文本无法提取；pq 规则的原始出处 Cox 未读。
5. Rastogi–Suciu–Hong VLDB 2007 的 DOI（没有找到，所以不写）。
6. LIP（Jiang–Li–Tandon）原文定义（目前是二手转引），以及它的正式发表信息和 DOI。
