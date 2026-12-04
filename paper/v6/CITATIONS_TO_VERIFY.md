# V6 参考文献核查状态（37 条，全部在正文中被引用）

**核查方式：**
- **新条目（19 条）：** 2026-12-04 由子任务逐条做网络检索。dblp、arXiv、Crossref、owasp.org 在本环境中无法直接打开，所有字段只能来自检索结果摘要。
- **沿用 v5 的条目（20 条）：** 状态见 `paper/v5/REFERENCE_AUDIT.md`。

**状态：** ✅ 已确认；◐ 部分确认；❌ 未确认。

## 需要作者处理的条目

| 键 | 状态 | 待处理事项 |
|---|---|---|
| `haeberlen2011differential` | ◐ | 题名与会议已确认；页码未确认，bib 中没有 pages |
| `woodruff2004private` | ◐ | CCS 2004，pp. 188–197 已确认；DOI 未找到，未写入 |
| `brodsky2000secure` | ◐ | TKDE 12(6):900–919 已确认；DOI 未写入 |
| `kenthapadi2005simulatable` | ◐ | 题名与 PODS 2005 已确认；页码 118–127 和 DOI 来自旧 bib，**本轮没有核对** |
| `staddon2003dynamic` | ◐ | 字段来自旧 bib，**本轮没有核对** |
| `buchbinder2009online` | ◐ | 卷期页码与 DOI 已确认；出版方 PDF 封面印 "(2007)"，与 2009 年不一致 |
| `deutsch2005privacy`、`snodgrass2004tamper` | ✅（页码为间接来源） | 页码取自其他论文的参考文献表，投稿前对照出版方页面 |
| `privacyflow2026` | ✅ | 作者为 Staab、Wollschläger、Mirrokni、Shokri（v5 中曾标为"作者待核查"，本轮已补全） |
| `patil2025sumleaks` | ✅ | 只有 arXiv 版本，没有找到同行评审版本 |
| `lin2026selfevolving` | ✅ | MLAS 矩阵的来源，arXiv:2606.23075 |
| `hong2024metagpt`、`li2023camel`、`shao2024privacylens` | ✅ | 没有页码（bibtex 提示 empty pages），属正常 |

## 已确认（✅）的条目

**新核对：**
agrawal2004auditing、motwani2008auditing、wong2007minimality、imielinski1984incomplete、kasiviswanathan2014semantics、kifer2014pufferfish、kenthapadi2013simulatable（题名为 *Denials Leak Information: Simulatable Auditing*）、ocelot2026、talluri1998bidprice、puterman1994mdp。

**沿用 v5（v5 核查为 ✅）：**
wu2023autogen、qian2024chatdev、guo2024survey、carlini2021extracting、zeng2024goodbad、dwork2014algorithmic、sweeney2002kanonymity、brewer1989chinese、sandhu1996rbac、dinur2003revealing、chin1982auditing、nabar2006towards、haber1991timestamp。

## 与材料包引用规则的偏离（需要导师确认）

材料包 README 规定"只引用 RELATED_WORK.md 中的文献"。本稿另外引用了以下文献：

| 文献 | 用途 |
|---|---|
| 多智能体框架与综述、LLM 泄露、PrivacyLens、DP、k-匿名、RBAC、Chinese Wall、审计综述、时间戳（均为 v5 中已核实的条目） | 引言背景 |
| talluri1998bidprice | 说明标题中 "disclosure pricing" 的类比来源 |
| puterman1994mdp、buchbinder2009online | MDP 与在线算法的标准事实 |
| lin2026selfevolving | MLAS 矩阵 |

另外：
- RELATED_WORK 中标为 [书目] 的 Kenthapadi、Imieliński–Lipski、Kasiviswanathan–Smith、Kifer–Machanavajjhala，正文只作一般性引用，没有转述其中的具体结论。
- CalBench、RECONS、AgentLeak 只有 arXiv 号，没有题名，**没有引用**。

## OWASP

- 检索确认存在三份 OWASP 清单：
  - *OWASP Top 10 for LLM Applications 2025*；
  - *OWASP GenAI LLM Top 10 2026*；
  - *OWASP Top 10 for Agentic Applications for 2026*。
- 但仓库中**没有**本项目的 OWASP 风险分析（任何分支都没有找到），所以本稿没有写 OWASP 映射，也没有引用这些清单。见 UNSUPPORTED_CLAIMS.md。
