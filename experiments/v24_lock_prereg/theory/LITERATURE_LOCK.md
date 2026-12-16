# v24 服务锁死 / 生存核：文献锁定核查（2026-12-16）

**性质：** 只做网页检索与原文阅读（PDF 存于会话 scratchpad，用 macOS PDFKit 抽取文本后阅读）。没有调用付费 LLM API，没有 git 操作，没有改动任何已有文件。本文件是唯一输出。

**与旧查新的关系：** 在 `v23_core_question/novelty/NOVELTY.md`（§1、§5、§5.1、§7）与 `DIRECTIONS.md` §D.2 的基础上深化。旧文中标为 [摘]/[未核实] 的条目，本轮优先找原文；已标 [核] 的条目再读原文后更新描述。

**核实级别：**
- **核**：读到原文中与本问题相关的章节（注明定义号、节号或页码）；
- **核-转**：原文拿不到，读到作者本人的讲稿、学位论文，或可靠后续文献对同一定义的转述；
- **摘**：只读到摘要或元数据；
- **未核实**：凭记忆或检索摘要片段，原文和摘要都没有读到。

**本问题记号（供对照）：**
- 有限世界 Y，先验 π，秘密 S = s(Y)。
- 动作有三种：R（原样放行，效用 1，进入持有）、D（真实粗化，效用 β）、X（拒绝，效用 0）。可以随机化。
- 约束 (K)：≤k 联盟的持有并集（KM-v2 还计入被钉死取值的单元，再取单调闭包）不得包含任何见证集。
- 约束 (P)：每个 ≤k 联盟、每个正概率观察分支上，max_s P(S=s | 观察) ≤ max(τ, V1)。
- 可模拟性：策略只能读请求者的信息集。
- 研究对象：
  - 服务锁死；
  - 生存核 V_KP，以及 V_KP ⊊ V_K ∩ V_P；
  - K-OPD 的 1/β 竞争比；
  - 只有 (P) 时，q-期望最优策略的竞争比无界。

---

## 0. 总表

| 文献 | 核实级别 | 精确定义要点 | 与本问题差异 | 覆盖本问题哪一部分 |
|---|---|---|---|---|
| Dubreil, Darondeau, Marchand, IEEE TAC 55(5):1089–1100, 2010 | 核-转（作者讲稿 2009、2013）；原文 HAL 403 | 前缀闭、可控、正规且秘密不透明的子语言族存在上确界 SupCNO；最大宽容；存在性要求观察字母表可比较 | 可能性语义；前缀闭，没有标记、没有非阻塞；没有效用和概率 | V_K 型"安全核"的上确界存在性与可计算性 |
| Badouel 等, *Concurrent secrets*, DEDS 17(4), 2007 | 核-转（Darondeau 2009 讲稿第 2–11 页）+ 摘 | 多个秘密各由一组观察者（字母表并集，即"互相通话"的联盟）观察；"safe kernel"与上确界安全子语言；最优控制存在但可以非正规 | 可能性语义；联盟以固定字母表并集给出，不是"任意 ≤k 联盟"；没有效用和概率 | **多观察者联盟的可能性型安全核**（V_K 的多主体版本，部分先例） |
| Saboori & Hadjicostis, CDC 2008（TAC 57(5):1155–1165, 2012 的会议前身） | 核（CDC 2008 全文）；TAC 2012 只到摘 | MOES：在合法语言内、受控且初态不透明的最小限制监督器；用上确界刻画，并给出上确界存在的条件 | 可能性语义；不涉及非阻塞 | 同 Dubreil |
| Saboori & Hadjicostis, IEEE TAC 59(1):120–133, 2014 | 摘 + 核-转（Yin 2026 综述 §4.1） | 三种概念：step-based almost CSO、almost CSO、probabilistic CSO；只做验证 | 没有控制，没有非阻塞；没有与可能性型约束合取 | 概率型 (P) 的单视图验证 |
| Tong, Li, Seatzu, Giua, IEEE TAC 62(6), 2017 | 核（草稿全文检索） | Petri 网上状态型不透明性的**验证** | 正文没有监督控制，也没有非阻塞 | 不覆盖 |
| Xie, Yin, Li, IEEE TAC 67(12):6567, 2022（arXiv 2010.10149） | 核（Def. 1–4，Problem 1–2，§V，结论） | 非确定性监督器；入侵者知道策略；Problem 1 只要求不透明；非确定性严格更强；合成复杂度双指数；最大宽容不在主要范围内 | 可能性语义；不要求非阻塞；没有效用；单入侵者 | 随机化严格扩大可行集（对应本问题的随机化） |
| Xie, Yin, Li, arXiv 2102.01402 | 核（Problem 1、§IV） | 定性部分：最大宽容的无穷步不透明监督器，**可以存在多个互不可比的最大解**；定量部分：秘密揭示时间、总代价最优控制 | 可能性语义；不要求非阻塞；"推迟泄露"而不是"保持服务" | 安全博弈求获胜区域；最大解不唯一 |
| Yin & Lafortune, IEEE TAC 61(8):2140–2154, 2016 | 摘 + 核-转（Meira-Góes 等的引言） | AES 博弈结构嵌入所有执行信息态性质的监督器，求最大宽容解；适用于**状态型**性质（安全、不透明、可诊断、可检测） | 后续文献明确说非阻塞不是状态型性质；原文是否另行处理非阻塞，本轮**没有核实** | 不透明性 = 信息态上的安全问题 |
| Tai, Lin, Zhu, Su, arXiv 2104.14919 | 核（摘要、§II 预备知识） | 协同合成掩码、编辑函数和监督器，同时满足不透明、隐蔽、安全、非阻塞（标记可达） | 可能性语义；非阻塞指能到达标记状态，不是"每个请求都能得到有效服务"；没有效用和竞争比 | **不透明 + 非阻塞的最近先例（可能性）** |
| Yin, 综述 arXiv 2602.22713 | 核（§3.1、§4.1、§6） | §3.1：不透明性本质上是关于信息的安全问题；§4.1：两种概率不透明（泄露总概率 ≤ 阈值；每个观察下处于秘密的似然 ≤ 阈值，后者常常不可判定）；§6：不可比信息下的可判定性开放 | 综述**没有提到**概率不透明与非阻塞的组合，也没有提到概率与可能性的双约束 | 定位：单视图 (P) 已知难；多观察者是开放问题 |
| Udupa & Fu, arXiv 2405.05408；Bérard 等, IPL 115(1), 2015 | 摘 | MDP 中最大化"产生不透明轨迹的概率"，附带任务约束 | 事前（ex ante）概率目标，不是逐分支后验约束 | 不覆盖 |
| arXiv 2304.01286（作者未核对） | 摘 | 博弈中既要获胜（到达目标），又要对与对手合谋的观察者保持不透明 | 可能性语义；"获胜"是到达性目标；没有效用和竞争比 | "不透明 + 活性/到达性"的另一类先例 |
| Nabar 等, VLDB 2006 | 核（全文） | 效用 = 回答的查询数；Thm 6：随机 sum 查询下首次拒绝时间的期望 ≥ n/4·(1−o(1))；§7："现在多拒以便将来多答"、诱导拒答的 DoS 攻击、合谋，都列为开放问题 | 只有一种约束（经典的或概率的）；没有竞争比；所有用户合为一个 | 锁死现象；"为将来保留"的想法 |
| Kenthapadi, Mishra, Nissim, PODS 2005 | 核-转（Kenthapadi 2006 博士论文第 2 章） | Def. 2.2 可模拟；Def. 2.3 λ-safe 与 (λ,β,T) 隐私博弈（PODS 版为 (λ,δ,γ,T)）；§2.3：若"一次拒绝后永远拒绝"，单个单点查询即可构成 DoS；§2.8：可模拟的代价、DoS、合谋 | 概率泄露允许以 δ 概率失败；没有竞争比；单一约束 | 可模拟原则；锁死/DoS 现象 |
| Altman 1999 CMDP | 未核实（只经 CALP 转述）；Ross & Varadarajan, OR 37(5), 1989 只到摘 | 期望约束、占用测度 LP；样本路径约束另见 Ross–Varadarajan（时间平均代价以概率 1 不超限） | 期望约束或时间平均约束；本问题是逐分支硬约束 | 随机化的必要性 |
| Poupart 等, AAAI 2015（CALP） | 核（§2 式 (3)(4)、§3 式 (8)(9)） | 信念 MDP 占用 LP；§2 指出约束实际代价通常会不可行或过保守 | 同上 | 信念空间约束规划 |
| Alshiekh 等, AAAI 2018（shielding） | 核（§5、§6.1） | 获胜区域 W；shield 只放行保持在 W 内的动作；§6.1 证明不会死锁，并且最小干预 | 只保安全；若"拒绝"总安全，W 平凡；没有效用保证 | 生存核 + 不死锁 |
| Aubin 1991；Saint-Pierre, AMO 29(2), 1994 | 未核实（Aubin）/ 摘（Saint-Pierre） | 生存核 = 最大闭生存域；离散生存核算法（网格外逼近） | 确定性或集值动力学；没有信念 | 概念来源 |
| Doyen & De Lara, SCL 2010（arXiv 1002.1140） | 核（Def. 1–2） | 随机生存核 Viab_β：存在控制使"轨迹始终在约束内"的概率 ≥ β；β = 1 时即鲁棒生存核 | 机会约束是**事前路径概率**，不是逐分支后验 | 概率版生存核（形式不同） |
| Bertsekas, IEEE TAC 17(5), 1972；Blanchini, Automatica 35(11), 1999 | 摘（Bertsekas 页面拿到的是 HTML）/ 未核实 | 无限时间可达（受控不变集）；最大受控不变集 = 所有受控不变集的并 | 连续状态 / 线性系统；没有信息约束 | 概念来源 |
| Chatterjee, Chmelik, Tracol（arXiv 1309.2802）；Chatterjee 等, *Randomness for free*（arXiv 1006.0673） | 核（1309.2802 Remark 2、§2 目标定义）/ 摘 + 首页 | POMDP 定性分析；安全目标的 EXPTIME-难；在 POMDP 中纯策略与随机策略同样强 | 这些都是**轨迹性质**；本问题 (P) 是跨分支的后验约束（超性质），随机化严格有用 | 对照：解释为什么本问题里随机化会扩大核 |
| Biskup & Bonatti, AMAI 40, 2004 | 核-转（Weibert 2008 博士论文 §5、§6.1.2、§6.3、§6.4） | 撒谎方法保护全部秘密的析取，以避免"绝望局面"（无论怎么答都违规）；组合方法遇绝望配置就拒答；§6.3 是"改进可用性"的拒答 | 可能性语义；拒答总是可行，没有"未来可用性"的量化 | **保护析取 = 预先把状态限制在不会无路可走的集合内**（生存核的雏形） |
| Biskup, Bonatti, Galdi, Sauro, PrivOn 2017（CEUR 1951） | 核（全文：Def. 1–3，Thm 1–2，Prop. 1） | (μ, S, ε)-安全：每个推断视图下 μ(S \| 视图) ≤ ε；贪心拒答（与真值无关地检查两种答案）安全，并在"基于查询的过滤"中最大合作；概率版撒谎不安全 | 单一概率约束；固定查询枚举；Example 2 显示结果依赖查询顺序，但没有讨论未来可用性或竞争比 | (P) 的 CQE 版本；与真值无关的拒答 |
| PrivGate, arXiv 2612.23838 | 核（§5.2–§5.3、§7） | 两个单调集合函数（可识别性 I、潜在危害 H）的硬阈值；基线不可行就阻断；§7 承认：早释放会挤占将来必需事实的预算，无法保证后续请求可行 | 启发式分值，不是后验；单接收方；没有形式保证 | **在 LLM 场景中明确把锁死列为局限** |
| Bun, Steinke, Ullman, SODA 2017（arXiv 1604.04618） | 核（摘要、§1.1 目录） | DP 下离线 / 在线 / 自适应三种查询模型可以指数级分离（可回答的查询数） | DP 预算，没有拒答；不是竞争比 | "在线的代价"概念 |
| Khoshmehr & Beltran, arXiv 2608.22185 | 核（摘要、§1、§6.3 Thm 8） | 在线 zCDP 查询回答；已发布输出可复用；可行区 1-竞争；稀缺区任何确定性在线分配器的阈值满足数竞争比不超过 1/n | 加性 DP 预算（类背包）；没有逐分支后验和组合硬约束；没有"拒答"作为观察 | **"信息复用 + 预算 + 竞争比"最接近的先例** |
| Nikolov–Tang–Ullman STOC 2026；arXiv 2611.05602 | 摘 | 在线线性查询相对离线分解机制达到 polylog 竞争（误差） | DP 误差，不是拒答 | 隐私在线算法的竞争分析 |
| arXiv 2611.17554（Online allocation with DP） | 摘 | 分配决策本身满足 DP 的在线分配 | 隐私对象是分配决策，不是披露控制 | 不覆盖 |

---

## 1. 不透明性 + 监督控制 / 非阻塞

### 1.1 Dubreil, Darondeau, Marchand, *Supervisory control for opacity*, IEEE TAC 55(5):1089–1100, 2010（doi:10.1109/TAC.2010.2042008）

- **URL：** HAL inria-00483891（本轮 HAL 返回 403，原文没有拿到）。
- **核实级别：** 核-转。读了作者讲稿：
  - Marchand 等，*Supervisory Control for Opacity and other analysis problematics*，2013-12（https://bberard.perso.lip6.fr/PDF/131203/Marchand.pdf，第 15–16 页）；
  - Darondeau，*Opacity Control*，ACTS 2009（https://www.cmi.ac.in/activities/conferences/ACTS2009/darondeau-ACTS2009.pdf，第 12–18 页）。
- **定义（转述）：**
  - 控制器观察 Σm，控制 Σc ⊆ Σm。目标是求**最大宽容**的控制器 C，使秘密 φ 关于 G×C 和攻击者字母表 Σo 不透明。
  - 最大性的含义：任何满足性质的 C′，其语言都包含在 C 的语言中。
  - 讲稿第 13 页：前缀闭、可控、正规且秘密不透明的子语言族存在上确界 SupCNO，可用 SupCN 与 SupO 交替的最大不动点迭代计算。
  - 讲稿第 17 页：在 Σc ⊆ Σo ⊆ Σa 或 Σa ⊆ Σc ⊆ Σo 等可比关系下，迭代会终止。
  - Marchand 2013 第 16 页的定理：若 φ 关于"只含不可控事件的行为"不透明，并且 Σm 与 Σo 可比，则存在最大访问控制。
- **与非阻塞的关系：** 讲稿与 HAL 摘要都在**前缀闭语言**上讨论，没有标记语言，也没有非阻塞要求。
  - 讲稿第 2 页把"可用性"列为三类安全目标之一，但正文没有把它形式化为约束。
  - "原文是否另有非阻塞小节"，本轮**没有核实**。
- **与本问题的差异：**
  - 纯可能性语义；
  - 最大宽容是语言包含意义上的，不是效用意义上的；
  - 关闭所有可控事件，通常就得到平凡可行解（在本问题里对应"全拒 X"）。
- **覆盖：** V_K 型核（可能性型安全核）的上确界存在性及其迭代计算。

### 1.2 Badouel, Bednarczyk, Borzyszkowski, Caillaud, Darondeau, *Concurrent secrets*, DEDS 17(4):425–446, 2007

- **核实级别：** 核-转（Darondeau 2009 讲稿第 2–11 页）+ 摘（HAL inria-00070249）。
- **定义（转述）：**
  - 有 n 个秘密 S_i。每个 S_i 由一组观察者的字母表并集观察（讲稿说"即使他们互相通话"）。
  - 系统的 safe kernel 是这样的词的集合：其每个前缀对每个 i，都存在投影相同而不在 S_i 中的词。
  - 由于观察者知道控制器，safe kernel 本身不是解，需要取算子的最大不动点 SupK。
  - 讲稿第 6 页定理：SupK 是所有执行该并发秘密的控制的并。
  - 讲稿第 7–8 页：闭包序数可能是超限的，SupK 可能非正规；第 9–11 页给出可计算的充分条件。
- **与本问题的差异：**
  - 可能性语义；
  - 联盟是固定的字母表并集，不是"任意 ≤k 子集"；
  - 没有概率，没有效用，没有非阻塞。
- **覆盖：** **"多观察者 / 合谋者的可能性型安全核"有先例**。这一点会削弱"多主体可能性核"单独的新颖性，必须引用。

### 1.3 Saboori & Hadjicostis

- **(a) CDC 2008，*Opacity-enforcing supervisory strategies for secure discrete event systems*。** 核（全文，https://skoge.folk.ntnu.no/prost/proceedings/cdc-2008/data/papers/0164.pdf）。
  - Def. 1：初态不透明。
  - MOES：在给定的前缀闭合法语言 E 内，求最小限制的初态不透明监督器。
  - 解刻画为"可控、可观、初态不透明语言"的上确界，并给出上确界存在的条件。
  - 全文没有出现非阻塞或标记。
- **(b) TAC 57(5):1155–1165, 2012（*via state estimator constructions*）。** 摘（UCY 记录）。
  - 摘要所述：把 (a) 推广到初态与无穷步不透明，仍然是最小限制监督器。
  - 原文没有拿到。
- **(c) TAC 59(1):120–133, 2014（*Current-state opacity formulations in probabilistic finite automata*）。** 摘 + 核-转。
  - 摘要列出三种概念：step-based almost CSO、almost CSO、probabilistic CSO，给出验证方法和复杂度。
  - Yin 综述 §4.1 把概率不透明归为两类：
    - "泄露（违反逻辑不透明）的总概率 ≤ 阈值"；
    - "对每个观察，处于秘密状态的似然 ≤ 阈值"。后者与概率自动机空问题相关，常常不可判定。
  - Yin 等 ASCC 2017 说明 almost 型概念以"累计违反概率 < 阈值"定义。
  - 三个定义的**原文公式本轮没有读到**。
- **与本问题的差异：**
  - (c) 只做验证，不做控制，没有非阻塞；
  - almost 型是事前总概率，不是逐分支后验；
  - 没有与可能性型约束（尤其是作用在"持有集合"上的组合约束）同时施加。

### 1.4 Tong, Li, Seatzu, Giua

- **核实级别：** 核（*Verification of state-based opacity using Petri nets*，IEEE TAC 62(6), 2017；草稿 https://iris.unica.it/bitstream/11584/234201/6/17tac_d_draft.pdf 全文检索）。
- 内容是有界 Petri 网中当前态 / 初态不透明的**验证**。正文中"supervisor"只出现在参考文献里，"nonblock"一词没有出现。
- 检索没有找到这个组在 Petri 网上做"不透明 + 非阻塞"监督合成的论文。他们的 *current-state opacity enforcement … incomparable observations*（DEDS 2018）本轮**没有核实**。
- **覆盖：** 不覆盖。

### 1.5 Xie, Yin, Li, *Opacity enforcing supervisory control using non-deterministic supervisors*, IEEE TAC 67(12):6567–6582, 2022（arXiv 2010.10149）

- **核实级别：** 核。
- **定义：**
  - Def. 1：非确定性监督器 SN 在每个时刻给出控制决策**集合**，在线随机选取一个。
  - Def. 2：对所有可观察串 s，入侵者估计 XI(s) 不包含于秘密状态集 XS。
  - 入侵者知道策略，但不知道在线选了哪个决策。
- **问题：** Problem 1 只要求不透明，**没有非阻塞，也没有最大宽容**。§V 明确说最大宽容不在主要范围内，只给出局部最大宏决策的启发式。
- **结果：**
  - 非确定性监督器严格强于确定性监督器（摘要、引言）；
  - 合成复杂度是双指数的，因为需要估计"入侵者对监督器估计的估计"；
  - 最大不动点 T\* 的存在性援引安全博弈获胜区域。
- **与本问题的差异：** 可能性语义、单入侵者、没有效用。
- **覆盖：** "随机化严格扩大可行集"已有先例（可能性型）。本问题在概率型 (P) 下的随机化扩大，属于同一现象的另一种机制，见 §3.5。

### 1.6 Xie, Yin, Li, arXiv 2102.01402，*Optimal synthesis of opacity-enforcing supervisors for qualitative and quantitative specifications*

- **核实级别：** 核（Problem 1、§IV 安全博弈）。
- **定性部分：** 求最大宽容（语言包含意义下）的无穷步不透明监督器。文中给出例子说明**可能存在两个互不可比的最大解**，并用安全博弈逐步删除不一致状态来求解。
- **定量部分：** 定义"秘密揭示时间"，把问题化为总代价最优控制，目标是让秘密尽量晚揭示。
- **与本问题的差异：**
  - 可能性语义；没有非阻塞；
  - 定量目标是"推迟泄露"，不是"在不泄露的前提下保持服务"；
  - 没有竞争比。
- **覆盖：** 最大安全解不唯一。这与 V_K 在效用意义上不唯一相呼应，可以引用。

### 1.7 Yin & Lafortune, *A uniform approach for synthesizing property-enforcing supervisors for partially-observed DES*, IEEE TAC 61(8):2140–2154, 2016

- **核实级别：** 摘 + 核-转。原文没有拿到。读了 Meira-Góes, Weitze, Lafortune, *A compact and uniform approach…*（https://par.nsf.gov/servlets/purl/10358112）的引言。
- **转述：**
  - [14]（即本文）提出 All Enforcement Structure（AES），这是监督器与环境之间的博弈结构，嵌入所有执行性质的监督器，用于合成最大宽容监督器。
  - 适用于**状态型**性质，即只依赖当前状态估计的性质，包括安全、不透明、可诊断、可检测。
  - **非阻塞不是状态型性质**（Meira-Góes 等称此说法出自 [14]）。
- **未核实：** 原文是否另行把非阻塞与不透明一起处理。任务说明中的"safety + nonblocking + opacity"表述，本轮**没有得到原文确认**。Yin & Lafortune 在 TAC 61(5), 2016 处理"安全 + 非阻塞"的最大宽容合成（仅凭记忆，未核实），那篇不涉及不透明。
- **覆盖：** "不透明性 = 信息态上的安全（不变性）问题"。这与 Yin 综述 §3.1 的说法一致。

### 1.8 Tai, Lin, Zhu, Su, arXiv 2104.14919，*Privacy-preserving co-synthesis against sensor-actuator eavesdropping intruder*

- **核实级别：** 核（摘要、§I、§II）。
- **内容：**
  - 同时要求当前态不透明、掩码与编辑函数的隐蔽性、安全，以及非阻塞。
  - §II 定义非阻塞为：每个可达状态都能到达某个标记状态。
  - 方法是分布式监督器合成加 SAT 分解。
- **与本问题的差异：**
  - 可能性语义；
  - "非阻塞"是存在一条到达标记的路径，不是"每个将来请求都能得到 ≥ β 的服务"；
  - 没有效用，没有竞争比；单入侵者。
- **覆盖：** **"不透明 + 非阻塞"联合合成的直接先例（可能性型）**，必须引用。

### 1.9 Yin, *Opacity in discrete event systems: a perspective and overview*, arXiv 2602.22713（2026）

- **核实级别：** 核。
- **§3.1：**
  - 入侵者是否知道监督器，决定问题难度；
  - 观察不可比时，可解性长期开放；
  - 不透明性本质上是关于信息的安全问题；
  - 非确定性监督器严格更强。
- **§4.1：** 两种概率不透明见 §1.3(c)。随机系统的控制合成常常化为多目标优化，在不透明概率与其他性能之间折中（引 [86][100][131–133]）。
- **§6：** 列出的开放问题包括：不可比信息下的可解性（多观察点、去中心化）、超越最坏情况的复杂度、智能对手。
- **重点核对：** 全文检索"nonblock"只出现在参考文献标题里（Mohajerani–Lafortune 把不透明验证转为非阻塞验证）。**综述没有讨论"概率不透明 + 非阻塞"，也没有讨论"概率与可能性双约束"。**

### 1.10 补充检索命中（都是 摘）

- **arXiv 2304.01286（作者未核对）：** P1 要赢得到达性博弈，同时对与对手合谋的观察者保持目标不透明。若做不到，赢就要以泄密为代价。这是"不透明 + 活性/到达性"，可能性语义。
- **Udupa & Fu（arXiv 2405.05408）：** MDP 中在任务约束下最大化"不透明轨迹的概率"。这是事前概率目标。
- **Bérard, Chatterjee, Sznajder, *Probabilistic opacity for MDPs*, IPL 115(1), 2015：** 只到书目。
- **arXiv 2604.04070（先验未知监督器）、arXiv 2401.10363（强状态型不透明的执行）：** 都化为安全博弈，可能性语义，没有非阻塞。

---

## 2. 未来查询机会保留：查询审计

### 2.1 Nabar, Marthi, Kenthapadi, Mishra, Motwani, *Towards robustness in query auditing*, VLDB 2006:151–162

- **URL：** https://ptolemy.berkeley.edu/projects/truststc/pubs/105/robustnessQueryAuditing.pdf
- **核实级别：** 核（全文）。
- **§2.2 两种泄露：**
  - 经典泄露：某个 x_i 在所有一致数据集上取值相同；
  - 概率泄露：对所有 i 和 γ 个等分区间 I，后验与先验之比落在 [1−λ, 1/(1−λ)] 内；审计器 (λ,δ,γ,T)-private，指任何攻击者赢得 T 轮博弈的概率 ≤ δ。
  - 可模拟：攻击者能自己预测拒绝。
- **§2.1：** 转述 Dobkin–Jones–Lipton 与 Reiss：限制查询规模与重叠时，常数个查询之后必须拒绝一切。这正是"锁死"现象。
- **§1、§5：** 宣称首次量化审计的效用，维度是"被回答的查询数"。
  - Thm 6：对均匀随机的 sum 查询序列，首次拒绝时间的期望 ≥ n/4·(1−o(1))。
  - 这是**平均情形**的效用，不是竞争比。
- **§7 原意：**
  - 可模拟性保守，可以分析"可模拟的代价"；
  - 也可以比必要的多拒一些，以便将来回答更多查询，从而抵御让无害查询在将来被拒的 DoS 攻击；
  - 还可以把重要查询预先放进"已回答池"，保证它们将来总能被回答；
  - 合谋是开放问题，因为方案把所有用户当作一个人。
  - 以上都没有算法，也没有保证。
- **与本问题的差异：**
  - 单一约束；
  - 允许 δ 概率失败（不是逐路径硬约束）；
  - 没有"粗化 D"这一中间动作；
  - 没有竞争比。
- **覆盖：**
  - 锁死现象；
  - "为将来保留"的想法；
  - 预留重要查询的启发式。
  - 本问题的生存核 + 1/β 可以表述为对 §7 问题在有限菜单模型中的一个形式化回答。

### 2.2 Kenthapadi, Mishra, Nissim, *Simulatable auditing*, PODS 2005:118–127

- **核实级别：** 核-转。PODS 原文没有拿到，读的是 Kenthapadi 博士论文 *Models and algorithms for data privacy*（Stanford 2006，http://theory.stanford.edu/~kngk/papers/krishnaramKenthapadiThesis.pdf）第 2 章。该章就是 KMN 2005 与 Nabar 2006 的合并版本。
- **定义（论文第 2 章）：**
  - Def. 2.1：（随机）审计器是查询序列、数据集（及分布）的函数，输出精确答案或拒绝。
  - Def. 2.2：审计器可模拟，指存在只依赖 Q_t 与 A_{t−1}（随机版还可依赖分布 D）的审计器 B\*，其输出与 B 相同。
  - Def. 2.3 与 §2.6.1：λ-safe 要求后验与先验之比在 [1/(1+λ), 1+λ] 内，只考虑 β-显著区间；(λ,β,T) 隐私博弈中，攻击者在任一轮使 AllSafe = 0 即获胜。
  - PODS 版写作 (λ,δ,γ,T)-private，用 γ 个等分区间（经 Nabar §2.2）。
- **与锁死、DoS 有关的原文论点：**
  - §2.3：若把"一次拒绝后此后全部拒绝"作为语义，一个单点查询就能构成 DoS，审计器几乎没有效用；
  - §2.6：经典泄露定义在某些情形下没有任何查询能被回答（例如有界取值的 sum）；
  - §2.8：列出可模拟的代价、合谋与 DoS 等将来工作，与 Nabar §7 相同。
  - 全文检索"competitive"零命中。
- **与本问题的差异：** 同 Nabar。
- **覆盖：** 可模拟原则；锁死与 DoS 现象。

---

## 3. 约束决策与生存核

### 3.1 Altman, *Constrained Markov Decision Processes*, Chapman & Hall/CRC, 1999

- **核实级别：** 未核实（书没有读到，只经 CALP 转述）。
- CALP 把 Altman 引作"占用测度对偶 LP 加代价约束"的来源，约束在期望折扣代价上。
- 任务要求核对书中是否有 almost-sure 或样本路径约束章节，本轮**无法确认**。
- 检索到的样本路径约束文献是 Ross & Varadarajan, *MDPs with sample path constraints: the communicating case*, OR 37(5):780–790, 1989（摘）：时间平均代价以概率 1 不超过界。这仍然是长期平均意义的约束，不是逐步、逐分支的硬约束。
- **差异：** 本问题的 (K)、(P) 都是逐路径、逐观察分支的硬约束。

### 3.2 Poupart 等, *Approximate linear programming for constrained POMDPs*, AAAI 2015

- **URL：** https://cs.uwaterloo.ca/~a5malhot/pdf/poupart-aaai15-calp.pdf
- **核实级别：** 核。
- **内容：**
  - 式 (3)(4)：期望折扣奖励最大化，约束是期望折扣代价 ≤ c_k；
  - §2 原意：若改为约束实际代价，即要求超限概率为零，问题在随机域中常常不可行或过于保守；
  - 式 (8)(9)：信念—动作占用 LP，π\*(a|b) = y(b,a)/Σ_a′ y(b,a′)；
  - 引言：最优策略可能都是随机的（引 Altman 1999；Kim 等 2011）。
- **差异：** 期望约束。本问题恰好是 CALP 认为"常常不可行或过于保守"的那类硬约束。在本问题里拒绝 X 总可以保证可行，于是代价从"不可行"变成了"锁死"。

### 3.3 Alshiekh 等, *Safe reinforcement learning via shielding*, AAAI 2018（arXiv 1708.08611）

- **核实级别：** 核（§5.1–§5.2、§6.1）。
- **内容：**
  - 先在"安全自动机 × 抽象 MDP"上解安全博弈，得到获胜区域 W；
  - 前置 shield 只给出能保持在 W 中的动作；
  - §6.1 证明 shield 不会死锁：每个可达状态都在 W 中，对每个下一标签至少有一个动作保持在 W 中；同时 shield 最小干预。
- **未讨论的问题：** 全文没有出现 liveness；也没有讨论"若有一个总是安全的动作（例如拒绝），W 会退化为平凡"。原文只要求每步至少有一个可用动作。
- **差异：**
  - 安全是轨迹性质，没有后验约束；
  - 效用由 RL 学习，没有竞争比保证。
- **覆盖：** "只在获胜区域内选择，以避免死锁"，对应 K-OPD 的生存核选择规则。

### 3.4 生存核与受控不变集

- **Aubin, *Viability Theory*, Birkhäuser 1991：** 未核实。按通行定义，生存核是约束集内最大的闭生存域，即存在一条永远留在约束内的解的初态集合。
- **Saint-Pierre, *Approximation of the viability kernel*, Appl. Math. Optim. 29(2):187–209, 1994：** 摘。离散生存核算法在网格上迭代删去无法留在集合内的点；据后续文献所述，近似从外部逼近真生存核。
- **Doyen & De Lara, *Stochastic viability and dynamic programming*, SCL 2010（arXiv 1002.1140）：** 核。
  - Def. 1：β 置信度随机生存核 Viab_β(t0)，指存在可容许控制，使整条轨迹满足约束的概率 ≥ β。
  - Def. 2：对应的随机生存反馈。
  - β = 1 且场景可数、各场景概率为正时，就是鲁棒生存核。
  - **差异：** 这是对**事前路径概率**的机会约束；本问题 (P) 是对每个观察分支的**后验**约束，作用对象是信念而不是物理状态。
- **Bertsekas, *Infinite-time reachability of state-space regions by using feedback control*, IEEE TAC 17(5):604–613, 1972：** 摘（作者主页 PDF 抓取得到 HTML）。研究不确定系统在无限时间内保持在给定区域内的反馈控制，对可镇定线性系统给出椭球不变区域与 Riccati 型递推。
- **Blanchini, *Set invariance in control*, Automatica 35(11):1747–1767, 1999：** 未核实（只核对了书目）。通行说法是最大受控不变集 = 所有受控不变集的并。
- **"随机化或混合策略是否扩大受控不变集 / 生存核"：**
  - 检索**没有找到**专门结论（关键词见 §6）。
  - 对确定性或集值约束而言，若随机策略几乎必然安全，则其支撑中的每个纯选择也都安全，所以随机化不会扩大经典的核。这是本文的推理，不是文献结论。
  - Carmona & Laurière（arXiv 2504.21793）研究离散时间混合策略与松弛控制的关系，与生存核无关（摘）。

### 3.5 POMDP 的几乎必然安全与随机化

- **Chatterjee, Chmelik, Tracol, *What is decidable about POMDPs with ω-regular objectives*（arXiv 1309.2802；CSL 2013 / JCSS）：** 核（§2 目标定义、Remark 2、引言）。
  - 安全目标 Safe(T)：只访问 T 中的状态。
  - 定性分析（几乎必然 / 正概率）在有限记忆下 EXPTIME-完全，安全与到达的难度来自 [9]。
  - Remark 2 原意：在 POMDP 中纯策略与随机策略同样强（引 [8]）。
- **Chatterjee, Doyen, Gimbert, Henzinger, *Randomness for free*, Inf. Comput. 2015（arXiv 1006.0673）：** 摘 + 首页。
  - 对完全观察的回合制博弈和单人部分观察博弈（POMDP），随机策略不比纯策略强；
  - 对其他博弈类，随机策略更强。
- **与本问题的关系（推论，非文献结论）：**
  - 上述"随机化免费"针对的是**轨迹上的** ω-正则目标；
  - 本问题的 (P) 是**跨分支**的约束，因为后验由所有一致分支共同决定，在 QIF 与不透明文献中属于超性质；
  - Xie–Yin–Li（§1.5）在可能性型不透明上已证明随机化严格有用。
  - 因此"本问题的 V_P 依赖随机化"与 POMDP 文献不矛盾，但**不是新现象**，应该引用 Xie–Yin–Li 作为同类先例。
- **信念空间安全集：** Yin 综述 §4.1 指出，逐观察后验阈值型不透明的验证与概率自动机空问题相关，常常不可判定（引 [128–130] 中的信念抽象方法，这些方法本身没有读）。
  - 本问题的 Y 有限、请求序列有限且公开，因此信念可达集有限，绕开了不可判定性。这一点应该在论文中写明，作为模型限定。

---

## 4. 安全策略合成：CQE 与 LLM 侧

### 4.1 Biskup & Bonatti, *Controlled query evaluation for known policies by combining lying and refusal*, AMAI 40:37–62, 2004（FoIKS 2002, LNCS 2284:49–66）

- **核实级别：** 核-转。原文没有拿到（Springer 付费）。读了 Weibert 博士论文（TU Dortmund 2008，https://eldorado.tu-dortmund.de/bitstream/2003/25116/1/diss.pdf）§5.2、§6.1.2、§6.3、§6.4。
- **与锁死有关的原意：**
  - 统一撒谎法必须保护"全部潜在秘密的析取"，以免陷入"绝望局面"：无论给出哪个答案都会泄露至少一个秘密。
  - 组合法只在绝望配置 {{true},{false},{undef}} 下拒答，因此不需要保护析取。
  - §6.3 的"改进可用性的统一拒答"是在单步层面提高可用性。
- **与本问题的关系：**
  - **"保护析取"在数学上就是预先把日志状态限制在一个"总有合法答案"的集合内**，即生存核思想在 CQE 中的早期实例（针对撒谎）；
  - 但拒答在那里总是合法的，所以没有"将来能否有效服务"的量化；
  - 原文是否讨论"未来可用性"，本轮没有读到原文，无法确认。
- **差异：** 可能性语义；单用户；没有效用和竞争比。

### 4.2 Biskup, Bonatti, Galdi, Sauro, *Inference-proof data filtering for a probabilistic setting*, PrivOn@ISWC 2017, CEUR-WS 1951

- **URL：** https://ceur-ws.org/Vol-1951/PrivOn2017_paper_2.pdf
- **核实级别：** 核（全文）。
- **定义与结果：**
  - Def. 1：过滤 f 是 (μ, S, ε)-安全的，指对所有数据源 d 和所有秘密 S，有 μ(S ∩ [d]_f) ≤ ε·μ([d]_f)，即推断视图下秘密的后验 ≤ ε。
  - §3 贪心拒答：对查询 Q_i，若 Q_i 或其补集中**任一**答案会使某秘密的后验超过 ε，就拒答。这是与真值无关的判断，用来阻断元推断。
  - Thm 1：在先验满足 μ(S) ≤ ε 时，贪心拒答安全。
  - Prop. 1：概率版贪心撒谎不安全。
  - §5 Def. 2–3：合作性按推断划分的粗细比较。
  - Thm 2：在 D 可数时，不存在比贪心拒答更合作、且"基于查询"的安全过滤。最大合作是相对**给定查询枚举**而言的。
  - Example 2 指出：交换前两个查询，最终视图不同。也就是说结果依赖顺序，但文中没有讨论"为将来保留"。
  - §7 讨论：可以给每个秘密设不同阈值 ε_i = μ(S_i) + ε̃_i，以表达相对先验的要求（对应本问题的 max(τ, V1)）。
- **差异：**
  - 只有概率约束。ε < 1 时它蕴含同一秘密的可能性保密，但没有作用在其他对象（例如持有集合）上的第二类约束；
  - 单观察者；
  - 没有粗化动作；
  - 没有竞争比或未来可用性分析。
- **覆盖：** (P) 的 CQE 版本；与真值无关的拒答；相对先验阈值。

### 4.3 PrivGate, arXiv 2612.23838（2026-12-15）

- **核实级别：** 核（摘要、§5.2–§5.3、§7）。
- **内容：**
  - 台账记录已释放的隐私事实集合 B_t。
  - 两个**单调集合函数**：可识别性 I(·) 与潜在危害 H(·)，都是启发式分值，不是后验概率。
  - 固定阈值 (τ_I, τ_H)。若不可避免的基线 B_t 已经违反阈值，就阻断本轮且台账不变；否则按预算归一化代价，在可行子集中选择效用与代价的最佳折中。
- **§7 原意：**
  - 这是基于策略的经验缓解，没有形式保证；
  - 早释放的可选事实会挤占将来必需事实的预算，当前在线策略不能保证后续请求都可行；
  - 将来研究预算预留与面向时域的策略；
  - 多个接收方能共享观察时，台账需要按合谋模型合并。
- **差异：**
  - 台账**没有概率化**；单接收方；没有形式化的锁死或生存核；没有竞争比。
- **覆盖：** **2026 年的 LLM 披露控制工作明确把"锁死"列为局限，并点名需要预留**。这是本研究动机的有力引用，同时说明问题已被注意到，只是没有被解决。

---

## 5. 竞争比与在线隐私

### 5.1 Bun, Steinke, Ullman, *Make up your mind: the price of online queries in differential privacy*, SODA 2017（arXiv 1604.04618）

- **核实级别：** 核（摘要、§1.1 目录、模型定义所在 §2.3 的标题）。
- **内容：**
  - 区分离线、在线（非自适应）、自适应三种查询模型；
  - 证明存在统计查询族，离线可回答的查询数比在线多指数倍；也存在搜索查询族，在线比自适应多指数倍。
- **差异：** DP 预算，没有拒答；没有硬后验约束。"代价"指样本复杂度的分离，不是竞争比。
- **覆盖：** "在线的代价"这一概念。可以引用为"在线隐私查询存在本质代价"的远亲。

### 5.2 Khoshmehr & Beltran, *Residual privacy budgeting with weighted scarcity allocation for online query answering*, arXiv 2608.22185（2026-08）

- **核实级别：** 核（摘要、§1、§6.3）。
- **内容：**
  - 在线 zCDP 查询回答。到达的查询先抵扣已发布 DP 输出可复用的支撑，再为剩余部分花新预算。
  - 可行区内，相对离线最优是 1-竞争的。
  - 稀缺区 Thm 8：对任何确定性在线分配器和任意 n ≥ 2，存在两个工作负载，使"满足阈值的查询数"的竞争比不超过 1/n。
  - §1 把问题定位为在线资源分配或在线背包的变体，并指出背包的常数竞争比需要随机化或分布假设。
- **与本问题的差异：**
  - 约束是**加性预算**（zCDP 组合），不是逐分支后验或组合见证约束；
  - 已发布的信息被视为可复用的资源，而不是会把将来动作锁死的状态；
  - 没有"拒绝也是观察"；没有多联盟。
- **覆盖：** **"在线隐私查询回答 + 竞争比 + 确定性下界"已有 2026 年先例。** 本问题不能主张"首个对隐私在线查询回答做竞争分析的工作"。

### 5.3 其他命中（都是 摘）

- **Nikolov, Tang, Ullman（STOC 2026，经 arXiv 2611.05602 摘要转述）与 arXiv 2611.05602：** 在线线性查询的 DP 机制，相对离线最优分解机制达到 polylog 竞争（误差意义）；后者把结果推广到自适应查询，并给出 polylog 因子不可避免的下界。
- **arXiv 2611.17554：** 分配决策本身需满足 DP 的在线分配。与披露控制无关。
- **在线背包的经典文献（Marchetti-Spaccamela & Vercellis；Zhou, Chakrabarty, Lukose）：** 经 2608.22185 §1 转引，没有读。
  - **风险提示：** 本问题 K-OPD 的效用只有 {1, β, 0} 三档，而且 X 总可行。审稿人可能把 1/β 结果看作"两档价值的在线选择"或"背包"类结论的特例。论文中需要说明，约束结构（持有闭包与逐分支后验）使经典的容量或预算论证不能直接适用，或者正面给出归约关系。本轮**没有找到**这样的现成归约。

---

## 6. 对新颖性的影响

### 6.1 问题一：是否已有"概率（后验阈值）与可能性（组合 / 不透明）双约束下的生存核 / 非阻塞 / 受控不变集"工作？

**检索范围内没有找到。** 最近的几条线各缺一块：

| 线索 | 有什么 | 缺什么 |
|---|---|---|
| 可能性型不透明控制（Dubreil 2010、Saboori 2008/2012、Badouel 2007、Xie–Yin–Li 2022、2102.01402、Yin–Lafortune 2016） | 安全核或上确界，信息态安全博弈；Badouel 有多观察者联盟；Xie–Yin–Li 有随机化严格更强 | 没有概率约束；没有效用意义的服务保持 |
| 不透明 + 非阻塞（Tai 等 2104.14919；arXiv 2304.01286） | 可能性型安全与标记可达或到达性目标的联合合成 | 没有概率约束；"可达"不是"每个请求都能被有效服务" |
| 概率不透明（Saboori 2014；Yin 综述 §4.1；Udupa–Fu） | 逐观察后验阈值型的验证（常常不可判定）；事前概率目标的规划 | 没有控制下的核或非阻塞；没有与可能性约束合取 |
| 随机生存核（Doyen–De Lara） | 概率版生存核 | 事前路径概率，不是逐分支后验 |
| 概率 CQE（Biskup 等 2017） | 逐视图后验 ≤ ε；与真值无关的拒答；最大合作 | 单约束；对给定枚举的最优，没有未来可用性 |

**对主方向的影响：**
- **双约束生存核 V_KP ⊊ V_K ∩ V_P：** 形式上没有找到先例。但它的每个组成部分都有前人：
  - V_K 型核：Dubreil 与 Badouel；
  - 信息态安全博弈：Yin 综述 §3.1、Yin–Lafortune；
  - 随机化扩大可行集：Xie–Yin–Li。
- **可以主张：** 在逐分支后验约束与组合持有约束同时作用、并且有 ≤k 联盟视图时，核的严格分离。
- **不能主张：**
  - 首次定义"保密约束下的安全核或最大不变集"；
  - 首次发现随机化扩大可行集。
- **融合锁死：** 现象本身已被多次注意到：
  - DJL 经 Nabar §2.1 转述；
  - Kenthapadi §2.3、§2.6；
  - Weibert §6.1.2 的"绝望局面"；
  - PrivGate §7。
- **增量在于：** 精确刻画，即两类约束锁死的不对称，以及 D1 认知计量下锁死扩展到组合侧。

### 6.2 问题二：是否已有"不可逆披露（信息只增不减）+ 硬约束 + 竞争比"的工作？

**检索范围内没有找到同时具备三者的工作。** 最接近的有两类：

- **审计线（Nabar 2006、KMN 2005 / Kenthapadi 2006）：**
  - 有不可逆披露与硬（经典）约束；
  - 效用只有平均情形分析（Thm 6）；
  - "为将来多拒"列为开放问题；
  - 没有竞争比。
- **在线 DP 线（Khoshmehr–Beltran 2026；BSU 2017；Nikolov–Tang–Ullman 2026）：**
  - 有竞争比或"在线代价"；
  - 但约束是加性 DP 预算或误差，不是逐路径硬推断约束；
  - Khoshmehr–Beltran 甚至给出确定性在线分配器 1/n 的不可能性。

**对主方向的影响：**
- **K-OPD 的 1/β 竞争比**仍可表述为：在"逐路径硬推断约束（组合 + 后验）+ 不可逆持有 + 三档动作"模型中，对 Nabar §7 与 PrivGate §7 所提问题的一个带保证的回答。
- 必须删去"首个隐私在线查询竞争分析"之类的表述；
- 必须引用 Khoshmehr–Beltran 2026，并说明差异：加性预算 vs 逐分支后验与闭包约束；
- 必须正面处理"是否可归约为在线背包或两档价值选择"的质疑（§5.3 风险提示）。
- **只有 (P) 时 q-最优策略竞争比无界：** 这与 Khoshmehr–Beltran 的 1/n 下界在精神上相近（前瞻有本质价值），但机制不同。需要并列引用，不能声称"首次发现在线隐私分配缺乏前瞻会任意差"。

### 6.3 检索不到不等于不存在

本轮没有覆盖：
- IEEE Xplore 与 Springer 付费全文：Dubreil 2010、Saboori 2012/2014、Yin–Lafortune 2016、Biskup–Bonatti 2004、KMN 2005 原文、Altman 1999；
- 中文文献；
- 控制领域会议的非 arXiv 论文（CDC、ACC、WODES 2017–2026）；
- 2026 年下半年的 arXiv 新稿，只检索到 12 月中旬。

上述付费原文若有"非阻塞 / 可用性"小节，§1.1、§1.7、§4.1 的判断需要修正。

---

## 7. 检索记录（2026-12-16）

| # | 关键词 / 来源 | 命中情况 |
|---|---|---|
| 1 | Dubreil Darondeau Marchand "Supervisory control for opacity" pdf hal | HAL 记录 inria-00483891（403）；作者讲稿两份（已读） |
| 2 | Yin Lafortune "uniform approach … property-enforcing supervisors" pdf | 没有全文；Meira-Góes 等 NSF PAR 稿（已读） |
| 3 | Saboori Hadjicostis "Opacity-enforcing supervisory strategies via state estimator constructions" | 没有全文；CDC 2008 前身（已读） |
| 4 | Tong Li Seatzu Giua "supervisory control for opacity" / "opacity enforcement" Petri nets nonblocking | 只有验证论文（已读草稿）；没有不透明 + 非阻塞的 Petri 网合成 |
| 5 | Saboori Hadjicostis "Current-state opacity formulations in probabilistic finite automata" | 只有摘要；二手定义（Yin 综述、Yin 等 ASCC 2017） |
| 6 | "probabilistic opacity" supervisory control nonblocking OR "non-blockingness" | **0 篇同时具备**；命中 Xie–Yin–Li、Tai 等、Udupa–Fu、Deng 等（概率 DES 监督，不涉及不透明） |
| 7 | opacity enforcement "logical" and "probabilistic" simultaneously | **0 篇** |
| 8 | opacity "liveness" OR "viability" supervisor deadlock-free | 0 篇直接命中；得到 2604.04070、2401.10363 |
| 9 | "online query auditing" "competitive ratio" | 0 篇；只有 Nabar 2006 |
| 10 | irrevocable disclosure online algorithm competitive ratio privacy constraint refuse | 0 篇；只有在线图算法、回购拍卖等无关工作 |
| 11 | "online knapsack" privacy budget allocation "competitive ratio" DP | 命中 Khoshmehr–Beltran 2608.22185（已读）、DPack、PPVF、2611.17554 |
| 12 | "inference control" online "competitive" denial maximize answered queries | 0 篇；Chin–Özsoyoglu 1982 指出最大化可答查询数是 NP-完全（离线，经检索摘要转述，未核实） |
| 13 | Kenthapadi Mishra Nissim "Simulatable auditing" pdf | 没有 PODS 全文；Kenthapadi 博士论文（已读第 2 章） |
| 14 | Biskup Bonatti Galdi Sauro … CEUR Vol-1951 | 原文 PDF（已读） |
| 15 | "Controlled query evaluation for known policies by combining lying and refusal" pdf | 没有全文；继续使用 Weibert 学位论文 |
| 16 | Saint-Pierre 1994 viability kernel；"stochastic viability" randomized / mixed strategies | Saint-Pierre 元数据；Doyen–De Lara（已读）；**没有**"随机化扩大生存核"的结论 |
| 17 | Bertsekas 1972 infinite-time reachability pdf | 作者主页链接返回 HTML，只读到摘要 |
| 18 | Blanchini 1999 set invariance | 只核对了书目 |
| 19 | Altman CMDP 1999 "sample path constraints" | 只到 Ross–Varadarajan 1989 摘要；书目录没有拿到 |
| 20 | Chatterjee Chmelik Tracol POMDP almost-sure；"Randomness for free" | 1309.2802（已读相关节）；1006.0673（摘要 + 首页） |
| 21 | Badouel 等 "Concurrent secrets" | 摘要 + Darondeau 讲稿 |
| 22 | arXiv 直接下载：2010.10149、2602.22713、2102.01402、2104.14919、1708.08611、2612.23838、1604.04618、2608.22185、1309.2802、1002.1140、1006.0673 | 都已抽取文本，并按上文节号阅读 |

**本轮实际阅读的 PDF（会话 scratchpad，不入库）：**
- Nabar 2006；
- Xie–Yin–Li TAC 2022 与 arXiv 两版；
- Yin 综述 2026；
- Saboori CDC 2008；
- Tong 等 TAC 2017 草稿；
- Marchand 2013 讲稿；Darondeau 2009 讲稿；
- Meira-Góes 等；Tai 等；
- CALP；Shielding；PrivGate；BSU；Khoshmehr–Beltran；
- Biskup 等 2017；Weibert 2008；Kenthapadi 2006；
- Chatterjee 等两篇；Doyen–De Lara；Yin 等 ASCC 2017。
