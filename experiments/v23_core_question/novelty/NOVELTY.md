# v23 查新：知识资产保护与隐私保护融合后的先行工作对照（2026-12-16）

**性质：** 只做网页检索、原文阅读和仓库只读核对。没有修改任何文件（本目录除外），没有调用付费模型，没有 git 操作。

**与已有查新的关系：** 本文在 `experiments/v20_feasibility_20261216/notes/notes_B_literature_data.md`（下称 notes_B）的基础上深化，不重复其中的书目表。notes_B 已经判定：闭包判定、拒答泄露、合谋、组合泄露都有先行工作。本文要回答的是：**两类保护叠加之后**，哪些问题和解法已经被前人处理过，具体的数学差异在哪里。

**核实等级：**
- [核]：读到原文正文或定义所在章节，会注明节号或式号；
- [核-转]：读到作者本人或可靠后续文献对同一定义的原文转述；
- [摘]：只读到摘要或元数据；
- [未核实]：凭记忆或二手资料。

---

## 0. 比较基准：CogniGuard 的数学对象

下面的记号与 `structure/STRUCTURE.md` §7a、`opd-theory/.../THEORY.md` §1 一致。

- **世界与先验：** 世界 y ∈ Y 有限，先验为 π0；秘密映射 s: Y → S；知识单元 u 的取值为 val(u, y)。
- **接收者与视图：**
  - 接收者集合为 N，受保护视图族 𝒞_k = {c ⊆ N : 1 ≤ |c| ≤ k}。
  - 视图 c 的观察为 obs_c(y, h) = (c 成员初始知识所在的格, h 中发给 c 成员的输出)。
- **（KC）组合约束：** 对所有 c ∈ 𝒞_k 和所有可达历史 h，不存在 w ∈ W 使得 w ⊆ Hold_c(h)。
  - Hold_c(h) = ∪_{i∈c}(K0_i ∪ {以 R 交付给 i 的单元})。
  - W 是规则闭包编译后的最小重构见证族（v21_closure 已验证编译等价）。
  - **KC 约束的是"交付了哪些带标签的单元"（持有），而不是视图能推断出什么（认知）。**
- **（PC）概率约束：** 对所有 c ∈ 𝒞_k 和每个正概率观察 ω，max_s P(s | ω) ≤ θ_c，其中 θ_c = max(τ, V1(π0 | c 的初始格))。
  - 逐步相对阈值等价于固定 θ_c，见 STRUCTURE.md §7a。
  - 检查对象是**实际执行的联合信道**；拒绝、降级本身都是观察。
- **（SIM，可选）可模拟性：** 第 t 步的决策只依赖请求者 i_t 的信息集（`ma.py` 的 key_(i,)）。
- **动作：** R（放行，效用 1，进入持有）、D（固定粗化类，效用 β）、X（拒绝）、LP_u（单步联合信道 LP，KC 只体现为删掉 R 列）。
- **目标：**
  - OPD 选择 argmax_a [eu(a) + E φ(x′)]；
  - 全局合成是实现计划上的 LP，见 STRUCTURE.md §7a；
  - K-OPD 在生存核内选择，有 1/β 竞争比保证（`opd-theory/.../kopd.py`、`KOPD_RESULT.md`）。

下文说"融合"，指 KC 与 PC 同时作用在同一个动作菜单和同一条执行信道上。

---

## 1. 数据库推断控制与 CQE

### 1.1 Biskup–Bonatti 的"撒谎 + 拒答"组合 censor：两种机制组合的直接先例

- **书目：** J. Biskup, P. A. Bonatti, *Controlled query evaluation for known policies by combining lying and refusal*, FoIKS 2002（LNCS 2284:49–66）；期刊版 AMAI 40:37–62, 2004，doi:10.1023/A:1026106029043 [摘]。
- **精确定义** [核]：读自 T. Weibert 的博士论文 *A Framework for Inference Control in Incomplete Logic Databases*（TU Dortmund 2008，导师 Biskup）§6.4、Def. 6.25、Fig. 6.4。这是不完全数据库版本，完全数据库版本出自 Biskup–Bonatti 原文，Weibert §8.1 称两者对应。
  - **安全配置：** C_i = { V ⊆ {true, false, undef} : log_{i−1} ∪ {□(Φ_i, V)} ⊨_S5 某个潜在秘密 ψ }。
  - **安全组合 censor** 满足三条：
    - (a) 答案安全：{censor(C, v)} ∉ C；
    - (b) 只在必要时撒谎：{v} ∉ C ⇒ censor(C, v) = v；
    - (c) 拒答安全：只要对某个 v 拒答，就对所有 v 拒答。
  - 只有"绝望配置" C_hopeless = {{true}, {false}, {undef}} 才拒答。拒答时日志只追加重言式。
  - 原文指出，条件 (c) 保证用户从拒答中得不到任何非空的元推断。
- **为什么要组合，组合又带来什么问题：**
  - 只撒谎时必须保护"全部秘密的析取"，否则可能出现每个答案都违规的绝望局面，代价是过度保守。
  - 组合方法允许逐个秘密保护，遇到绝望配置就拒答，因此比两种单一方法都更合作（摘要原意）。
  - **负面结论** [核]（Weibert §7.3）：在未知策略下组合撒谎与拒答，用朴素启发式构造不出保密的方法。拒答会引出元推断："存在某个秘密，而且它在真实库中为真"。
- **保密语义：** 纯可能性语义。对每个 ψ，存在 db′ 使 ψ 在 db′ 中为假，并且 db′ 给出相同的答案序列。
- **与 CogniGuard 的数学差异：**

| 维度 | Biskup–Bonatti 组合 censor | CogniGuard 融合 |
|---|---|---|
| 组合的对象 | 两种**失真机制**（撒谎、拒答），服务**同一个**可能性约束 | 两种**约束**（KC 持有约束、PC 后验约束），保护**不同对象**（见证单元集合、秘密 s），共享同一菜单 |
| 语义 | 可能性（⊨_S5） | KC 是语法持有；PC 是贝叶斯后验阈值 |
| 主体 | 单用户 | 规模 ≤ k 的所有联盟 |
| 是否撒谎 | 允许撒谎 | 不撒谎：D 是真实粗化，LP 只在真值、粗化、X 之间随机 |
| 效用 | 只有"必要时才失真"的偏序 | 定量效用 + 机会保留 |
| 时间 | 按查询逐个处理 | 有限时域，决策会影响将来的可行域 |

- **已被覆盖：**
  - "拒答决策只能依赖配置，不能依赖真值"这一原则，即条件 (c)，等同于 CogniGuard 的引理 G / SIM；
  - "组合时某种机制必须更保守，否则另一种机制会泄露"这一现象。
- **未被覆盖：**
  - 两种**不同语义**的约束叠加；
  - 联盟；
  - 组合对未来可服务性的影响。

### 1.2 概率 CQE：同一秘密的确定性安全与概率安全不同

- **书目：** J. Biskup, P. A. Bonatti, C. Galdi, L. Sauro, *Inference-proof data filtering for a probabilistic setting*, PrivOn@ISWC 2017, CEUR-WS 1951。DBLP 条目 conf/semweb/BiskupBGS17 [摘]：只核到书目，正文没有读到。
- **内容** [摘，经检索摘要转述]：
  - 指出确定性 CQE 可能返回让秘密以高概率为真的答案；
  - 改为要求 Pr(秘密为真) < ε；
  - 基于拒答的贪心过滤器安全，并且在一类方法中最合作；
  - 撒谎的自然推广不再安全。
- **前序：** 同一组作者的 *Optimality and complexity of inference-proof data filtering and CQE*，ESORICS 2014 [摘]。
- **与 CogniGuard 的差异：**
  - 两种语义作用在**同一个**秘密上，CogniGuard 作用在两类资产上；
  - 单用户；
  - 阈值是绝对的 ε，不是 max(τ, 先验)；
  - 没有见证结构，也没有联盟。
- **已被覆盖：** "满足确定性推断控制 ≠ 满足概率约束"这一警示。

### 1.3 多级数据库的关联约束（Dawson 等 1999）

- **书目：** S. Dawson, S. De Capitani di Vimercati, P. Lincoln, P. Samarati, *Minimal data upgrading to prevent inference and association attacks*, PODS 1999:114–125 [核]。
- **定义：**
  - 约束形式（Def. 2.1）：lub{λ(A1), …, λ(An)} ⪰ X；
  - 目标：求关于约束集最小的分级 λ: A → L；
  - 复杂度：格上多项式；一般偏序上求最小分级是 NP-complete（§1 末）。
- **差异：**
  - 关联约束在结构上就是 KC 的见证 w，但它是**静态分级**；
  - 联盟只能通过主体密级间接表达，没有"任意 ≤ k 个接收者取并集"；
  - 没有概率，也没有时序。
- **已被覆盖：** 见证型约束的可计算性与最小化。

### 1.4 Sicherman–de Jonge–van de Riet 1983

- **书目：** ACM TODS 8(1):41–59 [摘]。
- **内容：** 研究拒答本身会泄露，并给出在用户不知道秘密集合时安全的回答准则。精确定理没有读到 [未核实]。
- **已被覆盖：** 拒答泄露。

**本节结论：** 组合 censor 的核心教训已经发表，即"拒答必须与真值无关"和"单一机制要么过保守、要么不安全"，CogniGuard 不能声称首次发现。可以说是新的只有一点：**两种语义不同、保护对象不同的约束**叠加，并且叠加发生在 ≤ k 联盟上。

---

## 2. 量化信息流（QIF）

### 2.1 后验阈值就是 max-case 脆弱度

- **Smith, FoSSaCS 2009（LNCS 5504:288–302）** [核-转]（转述来源：Kawamoto 等 LMCS 2017 Def. 2.4）
  - V(π) = max_x π[x]；V(π, C) = Σ_y max_x π[x]C[x, y]；I_∞ = log V(π, C)/V(π)。
- **Alvim–Chatzikokolakis–Palamidessi–Smith, CSF 2012:265–279** [核-转]
  - V_g(π) = max_w Σ_x π[x]g(w, x)。
- **Chatzikokolakis–Fernandes–Palamidessi, CSF 2019；期刊版 *Refinement orders for QIF and DP*, J. Cybersecurity & Privacy 1(1):40–77, 2021** [核]
  - max-case 脆弱度：V^max[π, C] = max_y V(δ_y)，即对所有正概率输出取最坏后验（Eq. 7）。
  - A ⊑_max B 当且仅当 B 的每个后验都落在 A 的后验凸包内（Thm 1）。
  - Thm 7：ε·d-privacy 当且仅当 max-case 加性 d-leakage 容量 ≤ ε。
- **对应关系：** PC 在单视图上就是 "V^max ≤ θ_c"。所以 PC 对后处理和粗化单调（Thm 1 的直接推论），这一性质不是新的。
- **数学差异（本文推论，未见于文献）：** KC **不能**写成超分布（hyper-distribution）的泛函。
  - QIF 中两个信道等价，当且仅当诱导出相同的超分布。QIF 的所有脆弱度都在这个等价下不变。
  - KC 依赖输出的**标签**，即"这是单元 u 的 R 输出"。两个诱导相同后验的信道，可以一个违反 KC、一个不违反。
    - 例：降级类恰好是单点时，它与 R 输出的后验相同，但只有 R 计入持有。
  - 所以 KC 与 PC 不是同一个 QIF 框架里两种增益函数的关系，而是"标签约束"与"信息约束"的关系。
  - 这正是融合风险 F1 的数学根源（见 §9）。
- **g-leakage 能否表达 KC：** 可以用增益函数 g_W("猜出见证 w 的全部取值", y) 表达**认知版** KC，但不能表达持有版 KC。CogniGuard 目前用的是持有版。

### 2.2 带合谋讨论的逐输出后验阈值（最接近 PC 的先行工作）

- **书目：** P. Mardziel, S. Magill, M. Hicks, M. Srivatsa, *Dynamic enforcement of knowledge-based security policies using probabilistic abstract interpretation*, JCS 2013（CSF 2011 扩展版）[核]（UMD 扩展版 PDF）。
- **Def. 3（知识阈值安全）：** δ′ = [[S]]δ；查询安全，当且仅当对所有 σ_L ∈ supp(δ′↾L) 和所有 σ′_H，有 (δ′|σ_L↾H)(σ′_H) ≤ t。原文说明它等价于最坏情况条件脆弱度的上界。
- **§2：** 是否拒答如果取决于真实秘密，拒答就会泄露；所以只要"任一可能秘密"会诱导超阈值输出就拒答，这就是可模拟。
- **§8.1 合谋：**
  - 各自维护信念会被合谋击破；
  - 改用全局信念可以防住，但效用受损；
  - 含概率分支时，全局信念会**低估**未合谋方的知识；
  - 折中做法：同时跟踪全局信念和个体信念，任一超阈值就拒答。
- **差异：**
  - 没有 KC；
  - 合谋只作讨论，没有 ≤ k 视图族的形式化，也没有逐视图的精确约束；
  - 只有"回答 / 拒答"两种动作，没有 D 和 LP；
  - 不考虑未来可服务性。
- **已被覆盖：** PC 的定义形式、可模拟拒答，以及"按接收者分账本会被合谋击破"（与 D1 的 I_ONLY_IMM 0.327 一致）。

### 2.3 信道组合的泄露界

- **Espinoza & Smith, *Min-entropy as a resource*, Inf. & Comput. 226:57–75, 2013** [核-转]：经 Kawamoto Cor. 16 转述，共享输入的并行组合满足 C_∞(C1 ∥ C2) ≤ C_∞(C1) + C_∞(C2)。ES13 原文没有读到。
- **Barthe & Köpf, CSF 2011** [核-转]：不同输入的乘积信道，容量可加。
- **Kawamoto, Chatzikokolakis, Palamidessi, *On the compositionality of quantitative information flow*, LMCS 13(3:11), 2017, arXiv 1611.00455** [核]
  - Thm 6、Thm 9：给出 g-leakage 的组合上下界；
  - Prop. 30：自适应组合下 Shannon 互信息可能不可组合；
  - 文中没有找到"hybrid composition"这一名称（任务书中的说法 [未核实]）。
- **差异：**
  - 这些都是**容量或期望**层面的界，没有对逐输出 max-case 阈值的组合界；
  - CogniGuard 不用组合界，直接在执行信道的历史树上逐分支精确检查，代价是状态随步数指数增长（见方向 C）。
- **已被覆盖：** "多信道组合后泄露可能累加"的一般结论。

### 2.4 本节没有找到的东西

QIF 文献中没有"确定性标签约束 + 概率约束"的联合结果。确定性信道在 QIF 里只是 0/1 矩阵的特例，仍然是信息约束。

---

## 3. 安全或隐私机制的组合

### 3.1 组合攻击：Ganta–Kasiviswanathan–Smith，KDD 2008

- **书目：** *Composition attacks and auxiliary information in data privacy*，arXiv 0803.0032 [核]。
- **攻击（§2.1 Alg. 1）：**
  - 对 n 个独立发布 R_j，取 S_i = ∩_j SensitiveValueSet(EquivClass(R_j, i))；
  - 依赖两个性质：敏感值精确披露，以及可定位性；
  - 对 k-匿名、ℓ-多样性、t-closeness 都有效（§3.4）。
- **正结论：**
  - Def. 12 ε-semantic privacy：比较的是"有个体 i / 无个体 i"两个后验之间的距离；
  - Prop. 14：ε-DP ⇒ (e^ε − 1)-semantic；
  - Thm 15 给出 (ε, δ) 版本；
  - 用全变差替代乘性距离的松弛不具备抗组合性。
- **与 CogniGuard 的差异：**
  - Ganta 组合的是**两个独立发布者、同一类约束**；
  - CogniGuard 的融合风险是**同一系统内两个不同类型的守门检查**：一个守门方读了另一个守门方模型之外的状态（E1b 第五类、E2 账本失同步），或者两者对"知道"的定义不同（F1）。
  - 结构上同源：都是"各自安全 ≠ 合起来安全"。但 CogniGuard 的情形是跨约束类型的，Ganta 没有涉及。
- **已被覆盖：** 划分型发布在多次组合下会失效；随机化、乘性约束更稳健。

### 3.2 Pufferfish（后验型约束）的不可组合性

- **Kifer & Machanavajjhala, TODS 39(1):3, 2014** [核]
  - §9.2 Def. 9.2 定义线性自组合；
  - §9.2.1 明确说并非所有 Pufferfish 实例都能线性自组合；
  - Thm 9.1 刻画"万能可组合"的演化场景。
- **Bai, He, Gu, Kifer, Maeng, *Composition for Pufferfish privacy*, PVLDB 19(10), 2026, arXiv 2602.02718** [核]（摘要读自 arXiv 页面，定理号经文献代理读正文）
  - 存在单次零泄露、重复运行若干次就揭示全部数据的机制（摘要原意）；
  - Thm 1 给出线性组合的必要条件（NfC），形式为 DP 型不等式；
  - Thm 2：NfC 在后处理下不变，当且仅当退化为 DP 型。
- **与 CogniGuard 的关系：**
  - PC 是绝对阈值的后验型约束，属于同一类，**不能自组合**。
  - CogniGuard 在设计上规避了这一点：每一步都在**累积的执行信道**上逐分支检查，而不是对每步机制分别认证。
  - 代价是必须保存完整的历史树或其充分统计量。这一点应在论文里明说，并引用 Bai 等 2026 作为"为什么不能逐步认证"的依据。
- **已被覆盖：** 后验型约束不可组合，必须跟踪累积状态。

### 3.3 DP 组合与多次发布

- DP 组合定理：Kairouz–Oh–Viswanath ICML 2015（arXiv 1311.0776）给出紧的组合 [摘]；Dwork–Rothblum–Vadhan FOCS 2010 的高级组合 [未核实，凭记忆]。
- 多次发布：Xiao–Tao 的 m-invariance（SIGMOD 2007）[摘]；Wang–Fung *Anonymizing sequential releases*（KDD 2006）[摘]。
- **差异：** 都是单一约束类型的自组合。

**本节结论：**
- "单个机制各自安全、组合后不安全"是成熟主题，不能作为新点。
- CogniGuard 能主张的增量很窄：**不同类型约束的守门方之间**的组合失效，以及它们的精确判定条件（引理 G/G\*、E1b、E2）。
- 引理 G\* 与 KMN 可模拟审计高度重合，V22_SUMMARY 已经承认这一点。

---

## 4. 隐私信道的 LP 与凸优化设计

| 文献 | 核实 | 精确形式 | 与 CogniGuard 的差异 |
|---|---|---|---|
| Ghosh–Roughgarden–Sundararajan, STOC 2009 / SICOMP 2012, arXiv 0811.2841 | [摘] | 计数查询、DP 约束下，几何机制对所有贝叶斯用户同时最优 | 约束是 DP（似然比），不是后验阈值；单查询 |
| Kairouz–Oh–Viswanath, *Extremal mechanisms for LDP*, JMLR 2016, arXiv 1407.1338 | [摘] | 效用最大化化为有限维 LP，最优解是 staircase | LDP 约束 |
| du Pin Calmon & Fawaz, *Privacy against statistical inference*, Allerton 2012, arXiv 1210.2123 | [核] | Def. 4 最大泄露 max_u H(S) − H(S \| U = u)；式 (27)–(28) 是 min max_u 泄露，约束 E[d(U, Y)] ≤ Δ，凸规划（Thm 2）；Def. 6 ε-information privacy：e^{−ε} ≤ p(s \| u)/p(s) ≤ e^{ε}，对所有 u；Thm 3：它推出 2ε-DP，反之不成立 | **最接近 CogniGuard 的单步 LP**：逐输出后验约束下设计信道。差异：乘性双边比值而不是绝对 max(τ, 先验)；单接收者、单步；没有标签型 KC 删列 |
| Rassouli & Gündüz, *On perfect privacy*, arXiv 1712.08500 | [摘] | 完美隐私下最大化 I(Y; U)，有限字母表时化为 LP | 同上 |
| Makhdoumi 等, privacy funnel, arXiv 1402.1774 | [摘] | 互信息形式，非凸，用贪心求解 | 平均意义 |
| Taylor, Vippathalla, Coon, *Adaptive privacy of sequential data releases under collusion*, arXiv 2601.21859 | [摘] | 多方顺序请求，最坏情形是全体汇聚，互信息度量，修改版 Blahut–Arimoto | **合谋 + 顺序**，但只有平均互信息，没有逐输出阈值、≤ k 视图族或确定性约束 |

**本节结论：**
- CogniGuard 的单步 `Ctx.lp`（dual.py:119–155）就是"逐输出后验约束下的信道 LP"，属于 Calmon–Fawaz 一类，**不能声称是新的机制设计方法**。
- 差异只在两处：KC 通过**历史相关的删列**进入；约束对 𝒞_k 中每个视图、每个初始格分别成立。
- 对未归一化信念 g，约束 Σ_y g(y)M(o|y)(1[s(y) = s] − θ) ≤ 0 是线性的。这是该领域的标准写法。

---

## 5. 约束决策过程

| 文献 | 核实 | 精确形式 | 与 CogniGuard 的差异 | 已覆盖 |
|---|---|---|---|---|
| Altman, *Constrained Markov Decision Processes*, 1999 | [摘]（经 CALP 转述） | 占用测度 LP：Σ y(b, a)C_k(b, a) ≤ c_k，约束在**期望**上 | KC 和 PC 都是逐路径、逐输出的硬约束，不是期望约束（THEORY.md §1 已写明"这不是 CMDP"） | 随机化策略的必要性 |
| Poupart 等, *Approximate LP for constrained POMDPs*, AAAI 2015:3342–3348 | [核]（§2 式 (3)(4)，§3 式 (8)(9)） | 信念 MDP 上的占用 LP；π(a \| b) = y(b, a)/Σ y；§2 指出约束实际代价"常不可行或过保守" | 同上 | 信念状态上的约束规划 |
| Alshiekh 等, *Safe RL via shielding*, AAAI 2018, arXiv 1708.08611 | [核]（§4–§6） | 安全博弈的获胜区域 W；前置 shield 只给出能保持在 W 中的动作；§6.1 说明不会死锁，前瞻已内建在 W 中 | shield 只管安全，不管效用。若 X 总是安全，W 可以退化为"全拒"。CogniGuard 的 X 在 PC 下也是观察 | **"只在安全动作里选 + 靠获胜区域前瞻避免死锁"**，对应 K-OPD 的生存核 |
| Koller–Megiddo–von Stengel, sequence form, STOC 1994 / GEB 14, 1996 | [核-转]（经 Farina 等 arXiv 1611.05011） | 实现计划：r(∅) = 1，r(q) = Σ_{a∈ρ(h)} r(qa)，r ≥ 0 | 没有后验约束。但 PC 在 r 上线性（STRUCTURE §7a），可以直接叠加 | 全局合成的 LP 形式 |
| Koller & Megiddo 1992（不完美回忆下求最优策略 NP-难） | [未核实]（STRUCTURE.md 已引用，原文本轮没有读） | — | 对应 SIM 引入的不完美回忆 | — |
| Kalagnanam | — | 检索没有找到相关工作 | — | — |

### 5.1 离散事件系统的不透明性（opacity）：本轮新发现的近邻线

- **Xie, Yin, Li, *Opacity enforcing supervisory control using non-deterministic supervisors*, arXiv 2010.10149（据检索为 IEEE TAC 2022）** [核]
  - 不透明性定义（§II.C）：任何到达秘密状态的串，都存在观察相同、到达非秘密状态的串。
  - 入侵者知道控制策略（A3），对应 CogniGuard 的"策略公开"。
  - 非确定性（随机）监督器**严格强于**确定性监督器，对应 OPD 的 LP 随机化。
  - Problem 1 不要求非阻塞。
- **Saboori & Hadjicostis, *Current-state opacity formulations in probabilistic finite automata*, IEEE TAC 59(1):120–133, 2014** [摘]：给出概率不透明性的几种形式。
- **综述 arXiv 2602.22713** [核]：区分两种概率不透明性。
  - 一种是泄露总概率 ≤ 阈值；
  - 另一种是对每个观察，处于秘密状态的似然都 ≤ 阈值。后者更难，常常不可判定。**后者就是单视图 PC。**
  - §6 把多站点、信息互不可比的不透明性列为开放问题。
- **Yin & Lafortune, IEEE TAC 61(8), 2016** [摘，二手]：合成最大宽容、安全、非阻塞的监督器，可用于不透明性。
- **Tai, Lin, Zhu, Su, arXiv 2104.14919** [摘]：协同合成掩码、编辑函数和监督器，同时满足不透明性、安全和非阻塞。
- **Xie, Yin, Li, arXiv 2102.01402** [摘]：定性不透明性太保守时，改为最优地推迟泄露。
- **与 CogniGuard 的差异：**
  - 秘密是状态集合，不是"联盟持有并集的闭包包含某个见证"；
  - 现有工作要么是可能性不透明性，要么是概率不透明性，没有两者合取；
  - "非阻塞"指能到达标记状态，不是效用意义的服务锁死，也没有竞争比；
  - 多入侵者联盟是公开的开放问题。
- **已被覆盖：**
  - 随机化监督严格更强；
  - 不透明性与非阻塞可以同时合成，这是方向 D 的最近先例，必须引用；
  - 逐观察后验阈值型不透明性的难度。

---

## 6. 多主体信息设计（贝叶斯说服）

| 文献 | 核实 | 精确形式 | 与 CogniGuard 的差异 |
|---|---|---|---|
| Kamenica & Gentzkow, AER 101(6), 2011 | [未核实]（细节凭记忆） | 后验分裂与凹化 | 发送方效用只依赖后验；CogniGuard 的效用依赖**信号标签**（R/D/X），所以凹化不能直接用 |
| Bergemann & Morris, *Information design: a unified perspective*, JEL 57(1):44–95, 2019 | [摘] | BCE 是联合分布上的线性服从约束 | 多接收者联合分布上的 LP 结构与 CogniGuard 的全局 LP 同类 |
| Doval & Skreta, *Constrained information design*, MOR, doi:10.1287/moor.2022.1346, arXiv 1811.03588 | [核]（§2、Cor. 3.1–3.2） | [CID]：sup_τ E_τ[f(μ)]，约束 E_τ[ḡ_I] ≥ γ_I 和等式约束 E_τ[ḡ_E] = γ_E，都是**事前**约束；支撑 ≤ N + I + E | 事前约束；PC 是事后约束 |
| Babichenko, Talgam-Cohen, Zabarnyi, *Bayesian persuasion under ex ante and ex post constraints*, AAAI 2021:5127–5134, arXiv 2012.03272 | [核]（Def. 2.4–2.5，Thm 3.3） | 事后约束：支撑中每个后验都要满足；Thm 3.3：要么不可行，要么存在支撑 ≤ 状态数的最优方案；§2.3 的隐私例子是对 KL(后验 ‖ 先验) 设阈值；单接收者 | **PC 的单视图静态版本已被覆盖。** 差异：多视图（同一信号对不同联盟是不同粗化）、标签型 KC、跨期延续价值 |
| Arieli & Babichenko, *Private Bayesian persuasion*, JET 182:185–217, 2019 | [摘] | 二元状态、多接收者私有信号、接收者之间没有外部性 | 没有后验上限，没有联盟 |
| *Differentially private Bayesian persuasion*, arXiv 2402.15872 | [摘] | 把后验限制在满足 DP 的区域内 | 单接收者 |

**本节结论：**
- "后验有上限的最优信号"在单接收者、静态情形下已被覆盖（Babichenko 等 2021）。
- CogniGuard 的单步 LP 可以看成"带标签效用的事后约束说服"。
- 支撑界不能直接搬用。原因有二：效用依赖标签；每个联盟看到的是同一信号的不同粗化。若要用，需要对多视图重新证明。

---

## 7. 查询审计与可模拟审计

- **Kenthapadi, Mishra, Nissim, *Simulatable auditing*, PODS 2005:118–127** [摘]，定义经 Nabar 2006 原文转述 [核-转]：
  - 概率泄露：对所有 i 和每个区间 I（共 γ 个等分区间），有 (1 − λ) ≤ Pr(x_i ∈ I | q, a)/Pr(x_i ∈ I) ≤ 1/(1 − λ)；
  - 审计器 (λ, δ, γ, T)-private：攻击者在 T 轮内获胜的概率 ≤ δ；
  - 可模拟：审计器不看当前答案，攻击者可以自己预测哪些查询会被拒。
- **Nabar, Marthi, Kenthapadi, Mishra, Motwani, *Towards robustness in query auditing*, VLDB 2006:151–162** [核]（全文）
  - §7 承认方案隐含假设"所有用户的查询当作同一个用户"，合谋是开放问题；
  - §7 还提出：**可以比必要的多拒一些，以便将来回答更多查询**，用来抵御诱导拒答的攻击。这只作为开放问题，没有给算法；
  - §2.1 引用 Dobkin–Jones–Lipton 的结论：限制查询规模和重叠的方案，在常数个查询之后必须拒绝一切。这是最早的"服务锁死"例子（DJL 原文没有读，[核-转]）。
- **Kleinberg, Papadimitriou, Raghavan, *Auditing Boolean attributes*, JCSS 2003（PODS 2000）** [摘]：离线布尔求和审计，一般为 coNP-hard。
- **Chin, J. ACM 33(3):451–464, 1986** [摘]：sum 与 max 混合审计为 NP-hard。
- **与 CogniGuard 的差异：**
  - 审计只有一种约束（经典泄露或概率泄露）；
  - 所有用户合为一个，相当于 k = |N|，没有 ≤ k 参数；
  - 没有标签型持有约束；
  - "为将来少拒"只作为开放问题提出。
- **已被覆盖：**
  - 可模拟原则（引理 G\* 的核心）；
  - 服务锁死现象本身；
  - "现在多拒、将来多答"的**想法**。
- **未被覆盖：** 对这个想法给出带保证的算法。K-OPD 的 1/β 保证可以作为对 Nabar §7 开放问题在有限菜单模型中的一个回答，但必须限定模型。

---

## 8. 多主体 / 智能体 LLM 的披露控制（2024–2026）

下表只读了 arXiv 摘要页 [摘]，PrivGate 摘要已由本文另行核对 [核]。所有经验型工作都**没有形式保证**，也没有"确定性 + 概率"双约束。

| 工作 | 设定 | 威胁模型 | 防御方式 | 两类约束 |
|---|---|---|---|---|
| PrivacyLens（arXiv 2409.00138，NeurIPS'24 D&B） | 上下文完整性规范 → 智能体轨迹，测量泄露 | 非对抗 | 不做运行时防御 | 无 |
| AgentDAM（2503.09780） | 网页智能体的数据最小化 | 非对抗 | 提示 | 无 |
| MAGPIE（2506.20737 / 2510.15186） | 多智能体协作，任务需要私密信息 | 非对抗 | 只做评测 | 无 |
| Sum Leaks（2509.14284） | 组合泄露 s\* = g(S_A)，属性分散在多个防御者手里 | 单攻击者，分别询问 | ToM、CoDef 投票 | 只有组合 |
| TOP-Bench（2512.16310） | 单源不可推断、组合可推断 | 未明确 | SFT + DPO | 只有组合 |
| MosaicLeaks（2605.30727） | 深度研究智能体的查询聚合 | 单对手 | 训练期 RL | 只有组合 |
| Agent Mosaic（2610.30418） | 可访问文档拼合出被禁止的复合结论；实证了拒答也泄露 | 混合密级的良性用户 | 分类头 + 聚合规则 | 只有组合 |
| SoK *When safe agents fail together*（2609.00595） | MAS 安全综述，A-I-R 框架 | — | — | — |
| AirGapAgent（2405.05175，CCS'24） | 基于上下文完整性的数据最小化 | 第三方上下文劫持 | 运行时 | 无 |
| Firewalls（2502.01822） | 智能体间通信的数据防火墙 | — | 运行时 | 无 |
| FIDES（2505.23643）、CaMeL（2503.18813）、RTBAS（2502.08966） | 智能体信息流控制：标签或能力 | 注入 | 运行时，FIDES 与 CaMeL 有形式模型 | 只有确定性标签，没有推理闭包和后验 |
| **PrivGate（2612.23838，2026-12-15）** | 设备端披露控制；维护已发布内容台账，按可识别性和危害打分，最小化或拦截 | 单个云端观察者的多轮累积 | 运行时 | 有累积台账，但不是联盟，不是后验阈值（只读了摘要） |

**结论：**
- 问题定义（组合泄露、累积泄露、拒答泄露）在 LLM 侧都已有人提出。
- 没有工作同时做"≤ k 联盟 + 标签型组合约束 + 逐分支后验约束 + 可验证交付"。
- PrivGate 是最新的近邻，需要在相关工作中加入，并读全文确认它的台账是否概率化 [未核实]。

---

## 9. 融合问题清单：哪些已被前人处理，哪些可能是新的

编号沿用仓库中的证据位置。v23 `fusion_risks/` 由另一会话进行中，本文只引用它的设计，不引用结果。

| # | 融合后出现的问题 | 仓库证据 | 先行工作 | 判断 |
|---|---|---|---|---|
| F1 | **"知道"的定义不一致**：KC 计持有，PC 计后验。单点降级类、LP 中依世界随机的 R，可以在不进入持有的情况下钉死单元取值，于是联盟在**认知上**凑齐见证，KC 却看不到 | `fusion_risks/fengine.py` 的 "x1" 计量与 closure（信息语义）审计；P2a "二值降级 = 完全披露"；v20 能力矩阵第 6 行"取值相关的提前确定会被漏掉" | QIF：KC 不是超分布泛函（§2.1，本文推论）。CQE 全部是认知语义，Dawson 是可见性语义，没有人混用两者 | **可能是新的问题**。解法（改用认知计量）会引出 D1 命题中的锁死（见 DIRECTIONS §D） |
| F2 | **组合闸门读了概率模型之外的状态**（实际持有），拒绝本身泄露 | E1b 第五类；引理 G / G\*；V22 中 2/16,140 | KMN 2005 可模拟审计；Mardziel 2013 §2；Biskup 条件 (c) | **原则已被覆盖**。增量只在联盟视图、相对阈值区和广播条件 |
| F3 | **账本失同步**：概率合成后被组合否决，信念账本仍按否决前的信道更新 | E2：真实后验 9/11 > 3/4；`release_with_policy` 潜在缺陷 | 实现错误，属于 F2 的特例 | 不是研究点，修正顺序即可 |
| F4 | **检查顺序造成效用损失**：先按 PC 合成、再按 KC 过滤，效用 1/3 对 0 | v20 §4 等价表 | 约束交集再优化 vs 优化后投影，属于优化常识 | 不是研究点，正确顺序（先 C 后 P，或联合）即可消除 |
| F5 | **两类约束的锁死不对称**：只有组合约束时 CR ≤ 1/β，只有概率约束时 q-最优策略的 CR 无界；可分离的价值 V_P ⊕ V_C 会把动作排反 | A3_PROOF 定理 A3、命题 A2′；RESEARCH_DIRECTIONS C1 | Nabar §7（只提出想法）、opacity + 非阻塞（可能性语义）、shield 获胜区域（只管安全） | **可能是新的**，见 DIRECTIONS 方向 D |
| F6 | **后验型约束不能逐步认证**，必须跟踪累积信道 | ma_d1 精确审计；v22 长程设计 | Kifer–Machanavajjhala 2014 §9；Bai 等 2026 | **已被覆盖**。CogniGuard 只是正确地遵循了它 |
| F7 | **保护范围不一致**：KC 用全局账本，PC 只保护 k_prob；或者联盟规模 > k 时不受保护 | `fusion_risks.py` P1a；V22 中三人联盟约 2.37% | 阈值秘密共享（Shamir）[未核实]；Nabar §7 的合谋开放问题 | 主要是建模口径，需要在论文中明说 |
| F8 | **保守性冲突**：KC 在 SIM 下必须对信息集内所有隐藏持有取最坏，损失效用；放开去读实际持有，又引出 F2 | `ma.py` 的 comb_ok 对 G 内所有节点取最坏；ACTUAL_GATE 对照臂 | Mardziel §8.1 的"全局 vs 个体信念"讨论 | **可能是新的**：全局 LP 在 Inv 下可以合法地利用隐藏持有，见 DIRECTIONS 命题 B1 |

---

## 10. 可以主张与不能主张

**不能主张：**
- 新的闭包或判定算法；
- 首次发现拒答泄露、合谋或组合泄露；
- 首次把后验阈值写成 LP 约束（Calmon–Fawaz、Babichenko 等已有）；
- 首次组合两种保护机制（Biskup–Bonatti 2002/2004 组合了撒谎与拒答）；
- 首次发现后验型约束不可组合（Kifer–Machanavajjhala 2014、Bai 等 2026）；
- 首次用随机化监督器保密（Xie–Yin–Li）；
- 首次提出"现在多拒、将来多答"（Nabar 等 2006 §7 已经提出想法）。

**据本轮检索所及，可以带限定语主张：**
1. **语义不同的两类约束的叠加。** 一类是标签型持有约束，作用在 ≤ k 联盟的并集上；另一类是逐分支后验约束，作用在 ≤ k 联盟视图上。两者叠加时：
   - F1：KC 不是超分布泛函，持有语义会漏掉认知重构；
   - F8：可模拟性下的保守冲突。
   以上都有精确的构造。
2. **服务锁死的不对称**（定理 A3、命题 A2′），以及生存核策略在两类约束下的 1/β 保证。这可以作为 Nabar §7 开放问题在有限菜单模型中的一个形式化回答，但必须明确模型限制。
3. **融合代价的精确度量**：在全局实现计划 LP 上对比"只有 C、只有 P、C 与 P 同时"的最优值，见 DIRECTIONS 命题 B2。

以上三点仍需在写作前补读三篇全文：Biskup–Bonatti 2004、Biskup 等 2017、PrivGate 2026。

---

## 来源（本轮实际读过或核对过的页面）

- Weibert 2008 学位论文（TU Dortmund Eldorado，§6.4、§7.3、§8.1）：https://eldorado.tu-dortmund.de/bitstream/2003/25116/1/diss.pdf
- Biskup & Weibert DBSec 2007：https://dl.ifip.org/db/conf/dbsec/dbsec2007/BiskupW07.pdf
- Biskup–Bonatti AMAI 2004：https://doi.org/10.1023/A:1026106029043 ；DBLP FoIKS 2002：https://dblp.org/rec/conf/foiks/BiskupB02
- Biskup–Bonatti–Galdi–Sauro 2017：https://dblp.dagstuhl.de/rec/conf/semweb/BiskupBGS17.html
- Dawson 等 PODS 1999：https://spdp.di.unimi.it/papers/pods99.pdf
- Mardziel 等扩展版：https://www.cs.umd.edu/~mwh/papers/beliefpol-extended.pdf
- Kawamoto 等：https://arxiv.org/abs/1611.00455 ；Chatzikokolakis 等 JCP 2021：https://www.mdpi.com/2624-800X/1/1/4
- Ganta 等：https://arxiv.org/abs/0803.0032 ；Pufferfish TODS：https://users.cs.duke.edu/~ashwin/pubs/pufferfish_TODS.pdf ；Bai 等：https://arxiv.org/abs/2602.02718
- Calmon–Fawaz：https://arxiv.org/abs/1210.2123 ；GRS：https://arxiv.org/abs/0811.2841 ；KOV：https://arxiv.org/abs/1407.1338 、https://arxiv.org/abs/1311.0776 ；Taylor 等：https://arxiv.org/abs/2601.21859
- CALP：https://cs.uwaterloo.ca/~a5malhot/pdf/poupart-aaai15-calp.pdf ；Shielding：https://arxiv.org/abs/1708.08611 ；Farina 等：https://arxiv.org/abs/1611.05011
- Opacity：https://arxiv.org/abs/2010.10149 、https://arxiv.org/abs/2602.22713 、https://arxiv.org/abs/2102.01402 、https://arxiv.org/abs/2104.14919
- Doval–Skreta：https://arxiv.org/abs/1811.03588 ；Babichenko 等：https://arxiv.org/abs/2012.03272 ；DP persuasion：https://arxiv.org/abs/2402.15872
- Nabar 等 VLDB 2006：https://ptolemy.berkeley.edu/projects/truststc/pubs/105/robustnessQueryAuditing.pdf
- LLM 侧：arXiv 2409.00138、2503.09780、2506.20737、2510.15186、2509.14284、2512.16310、2605.30727、2610.30418、2609.00595、2405.05175、2502.01822、2505.23643、2503.18813、2502.08966、2612.23838
