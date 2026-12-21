# 文献查新与新颖性划分（方向 A–D）

## 检索方式与核实状态

- 检索由只读子代理完成。它对每篇文献尽量打开原始页面（arXiv、作者主页、MDPI）。
- 标"已核实"的，是实际打开过页面的文献。标"检索确认"的，只确认了书目信息，ACM、IEEE 页面因 403 没有打开全文，**投稿前须逐条打开核对**。
- 子代理没有找到、或无法打开的条目，明确标为"未核实"，不引用。

| 编号 | 文献 | 状态 |
|---|---|---|
| L1 | Alvim, Chatzikokolakis, McIver, Morgan, Palamidessi, Smith. *The Science of Quantitative Information Flow*. Springer 2020, DOI 10.1007/978-3-319-96131-6 | 目录已核实；具体章节未核实 |
| L2 | Alvim, Chatzikokolakis, Palamidessi, Smith. Measuring Information Leakage Using Generalized Gain Functions. IEEE CSF 2012, DOI 10.1109/CSF.2012.26 | 检索确认 |
| L3 | Khouzani, Malacaria. Optimal Channel Design: A Game Theoretical Analysis. *Entropy* 20(9):675, 2018 | 已核实 |
| L4 | Khouzani, Malacaria. Leakage-Minimal Design. IEEE CSF 2017 | 检索确认 |
| L5 | Shokri, Theodorakopoulos, Troncoso, Hubaux, Le Boudec. Protecting Location Privacy: Optimal Strategy against Localization Attacks. ACM CCS 2012, DOI 10.1145/2382196.2382261 | 检索确认；LP 形式由 L7 转述确认 |
| L6 | Bordenabe, Chatzikokolakis, Palamidessi. Optimal Geo-Indistinguishable Mechanisms. ACM CCS 2014, arXiv:1402.5029 | 已核实 |
| L7 | Oya, Troncoso, Pérez-González. Back to the Drawing Board. ACM CCS 2017, arXiv:1705.08779 | 已核实 |
| L8 | Saeidian, Cervia, Oechtering, Skoglund. Pointwise Maximal Leakage. IEEE T-IT 2023, arXiv:2205.04935 | 已核实（摘要）；精确公式未核实 |
| L9 | Issa, Wagner, Kamath. An Operational Approach to Information Leakage. IEEE T-IT 2020, arXiv:1807.07878 | 已核实 |
| L10 | Mardziel, Magill, Hicks, Srivatsa. Dynamic Enforcement of Knowledge-based Security Policies. *J. Computer Security* 21, 2013 | 作者页已核实 |
| L11 | Mardziel, Alvim, Hicks, Clarkson. Quantifying Information Flow for Dynamic Secrets. IEEE S&P 2014 | 作者页已核实 |
| L12 | Kenthapadi, Mishra, Nissim. Simulatable Auditing. PODS 2005 | 检索确认 |
| L13 | Köpf, Basin. An Information-Theoretic Model for Adaptive Side-Channel Attacks. ACM CCS 2007 | 检索确认 |
| L14 | Kawamoto, Chatzikokolakis, Palamidessi. On the Compositionality of Quantitative Information Flow. LMCS 2017, arXiv:1611.00455 | 已核实 |
| L15 | Espinoza, Smith. Min-entropy as a Resource. *Inf. Comput.* 226, 2013 | 检索确认 |
| L16 | Woodruff, Staddon. Private Inference Control. ACM CCS 2004 | 检索确认 |
| L17 | Applegate, Cook, Dash, Espinoza. Exact Solutions to Linear Programming Problems. *Oper. Res. Lett.* 35(6), 2007 | 检索确认 |
| L18 | Evfimievski, Gehrke, Srikant. Limiting Privacy Breaches in Privacy Preserving Data Mining. PODS 2003（论文已引，ρ1-to-ρ2 判据） | 论文已有引用 |
| — | Staddon "Dynamic inference control"；以 POMDP 做隐私–效用规划的具体论文；序列 / 图结构专用的增益函数 | **未核实，不引用** |

## 逐方向划分

| 方向 | 1. 已有数学定义 | 2. 已有求解技术 | 3. 在本文模型中的适配 | 4. 可能的算法增量（保守） | 5. 必须靠实验确认的效果 |
|---|---|---|---|---|---|
| A 安全余量 / Bayes 脆弱性 | Bayes 与 g-脆弱性（L1、L2）；逐输出乘性泄露与 PML、lift（L8、L9，我们的相对上限弱于 PML ≤ log λ） | 在效用约束下用 LP 和 epigraph 最小化脆弱性（L3、L5、L7）；字典序（preemptive）目标规划是运筹学常规方法 | 把 V 或 M 写在联盟分组和执行信道上；放在 CG-C 已认证多面体内的第二阶段 | (i) 精确零损失的字典序选择，与逐联盟精确认证结合，用来代替任意的 Bland 并列规则；(ii) 证明线性加权余量因鞅性质与策略无关（简单，但能解释为什么必须用非线性目标）。两者都偏工程或说明性质，**不宜作为主要原创点** | 是否真正降低猜中率与饱和；是否只是把后验从上限挪到略低于上限 |
| B 多轮前瞻 | 基于知识的动态策略（L10）；可模拟审计（L12）；自适应对手（L13、L11） | 抽象解释维护信念（L10）；一步或有限步前瞻属于常规 MDP 近似 | 在登记的 q̂ 下做一步前瞻，选择只依赖请求者信息集 | 有限步前瞻与逐轮贪心的效用差距界：**未找到现成结果，但本轮也没有得到** | 是否改善多轮累计服务；历史 OPD 使用了半 oracle 的 q |
| C 结构感知 | g-脆弱性已能表达部分恢复、度量增益和"猜中某一性质"（L2）；相关秘密（Bordenabe–Smith，CSF 2016，检索确认） | 给定 g 时脆弱性仍可用 epigraph 写成 LP（L2、L3） | 为顺序或依赖资产定义受保护关系的增益；逐输出结构上限行 | 利用依赖结构分解增益、使大结构可解：**有潜力，需证明**；只是写出一个顺序增益**不算**原创 | 是否解锁高熵资产的服务；是否误伤授权教学 |
| D 联盟效率 | 组合信道泄露界（L14、L15）；合谋下的推断控制（L16） | 精确 LP：浮点加有理修复（L17）；延迟约束生成与割平面属于常规方法 | 联盟分组去重；先浮点后精确认证（冻结实现已有） | 带严格充分条件的联盟剪枝与逐实例核对：本轮只给出平凡条件 | 加速倍数；树等价是否保持 |

## 结论

- **A4**：最小化期望 Bayes 脆弱性的 LP 已有先例（L3、L5、L7），本文只是适配。
- **A1**：字典序第二目标是标准做法。
- **C**：g-脆弱性框架已能表达部分恢复。
- **D**：精确 LP 修复与延迟约束生成都是已有技术。
- **相对上限**：论文 §3.4 已把它归于 Evfimievski 等的 ρ1-to-ρ2 判据。另外宜补一句它与 PML、lift 的关系：λ 上限是"逐输出、只看取值概率比"的较弱形式。

因此，v32 任何方向都**不能**把公式本身作为原创。可以作为本文贡献的只有三类：
1. 这些量在多联盟、多轮、执行信道精确认证模型中的正确形式，以及它们的安全性保持证明（第二阶段不扩大可行集）；
2. 实验揭示的现象，例如饱和的来源分解、并列最优解普遍存在，以及 CG-C 与 GP-C 的成本差异来自 κ 行；
3. 必要时，结构增益的分解求解。第三项尚未完成。
