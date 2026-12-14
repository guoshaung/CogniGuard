# 参考文献核对：PDF 文末列表（第 21–22 页）与 `paper/v6/refs.bib`

核对对象：`CogniGuard_CN_Revised.pdf` 第 21–22 页的参考文献列表（55 条），对照 `/home/user/cogniguard/paper/v6/refs.bib`（60 条）。
方法：按题名把每条 PDF 文献对应到 bib 条目，再逐字段比对年份、出处（期刊／会议／howpublished）、卷、页码、DOI 与 arXiv 编号；arXiv 编号另用 `pdftotext` 独立抽取核对一遍。本文件只作报告，未改动 `refs.bib`。

## 结论

| 项目 | 数量 |
|---|---|
| PDF 文末列表条目 | 55 |
| 其中在 refs.bib 中找到对应条目 | 55 |
| PDF 有而 refs.bib 无 | 0 |
| refs.bib 有而 PDF 列表未列出 | 5 |
| 年份、出处或 arXiv 编号不一致 | 0 |

## 1. PDF 文献与 refs.bib 键的对应

| # | 第一作者 | 年份 | 题名（简写） | refs.bib 键 |
|---|---|---|---|---|
| 1 | Abdelnabi | 2026 | Firewalls to secure dynamic LLM agentic networks | `abdelnabi2026firewalls` |
| 2 | Agrawal | 2004 | Auditing compliance with a hippocratic database | `agrawal2004auditing` |
| 3 | Anderson (Eds.) | 2001 | A Taxonomy for Learning, Teaching, and Assessing | `anderson2001taxonomy` |
| 4 | Bagdasarian | 2024 | AirGapAgent: Protecting privacy-conscious conversational agents | `bagdasarian2024airgap` |
| 5 | Basin | 2013 | Monitoring compliance policies over incomplete and disagreeing logs | `basin2013monitoring` |
| 6 | Brewer | 1989 | The Chinese wall security policy | `brewer1989chinese` |
| 7 | Brodsky | 2000 | Secure databases: Constraints, inference channels, and monitoring disclosures | `brodsky2000secure` |
| 8 | Buchbinder | 2009 | The design of competitive online algorithms via a primal-dual approach | `buchbinder2009online` |
| 9 | Carlini | 2021 | Extracting training data from large language models | `carlini2021extracting` |
| 10 | Chin | 1982 | Auditing and inference control in statistical databases | `chin1982auditing` |
| 11 | Debenedetti | 2025 | Defeating prompt injections by design | `debenedetti2025camel` |
| 12 | Deutsch | 2005 | Privacy in database publishing | `deutsch2005privacy` |
| 13 | Dinur | 2003 | Revealing information while preserving privacy | `dinur2003revealing` |
| 14 | Du | 2024 | PAGED: A benchmark for procedural graphs extraction from documents | `du2024paged` |
| 15 | Dwork | 2014 | The algorithmic foundations of differential privacy | `dwork2014algorithmic` |
| 16 | Garg | 2011 | Policy auditing over incomplete logs | `garg2011policy` |
| 17 | Glukhov | 2023 | LLM censorship: A machine learning challenge or a computer security problem? | `glukhov2023censorship` |
| 18 | Guo | 2024 | Large language model based multi-agents: A survey of progress and challenges | `guo2024survey` |
| 19 | Haber | 1991 | How to time-stamp a digital document | `haber1991timestamp` |
| 20 | Haeberlen | 2011 | Differential privacy under fire | `haeberlen2011differential` |
| 21 | Hammond | 2025 | Multi-agent risks from advanced AI | `hammond2025multiagent` |
| 22 | Hong | 2024 | MetaGPT: Meta programming for a multi-agent collaborative framework | `hong2024metagpt` |
| 23 | Imieliński | 1984 | Incomplete information in relational databases | `imielinski1984incomplete` |
| 24 | Kasiviswanathan | 2014 | On the 'semantics' of differential privacy: A Bayesian formulation | `kasiviswanathan2014semantics` |
| 25 | Kenthapadi | 2005 | Simulatable auditing | `kenthapadi2005simulatable` |
| 26 | Kenthapadi | 2013 | Denials leak information: Simulatable auditing | `kenthapadi2013simulatable` |
| 27 | Kifer | 2014 | Pufferfish: A framework for mathematical privacy definitions | `kifer2014pufferfish` |
| 28 | Li | 2023 | CAMEL: Communicative agents for "mind" exploration of large language model society | `li2023camel` |
| 29 | Lin | 2026 | Safety in self-evolving LLM agent systems | `lin2026selfevolving` |
| 30 | Lu | 2013 | Auditing a database under retention policies | `lu2013auditing` |
| 31 | Min | 2023 | FActScore: Fine-grained atomic evaluation of factual precision | `min2023factscore` |
| 32 | Motwani | 2008 | Auditing SQL queries | `motwani2008auditing` |
| 33 | Nabar | 2006 | Towards robustness in query auditing | `nabar2006towards` |
| 34 | OWASP GenAI Security Project | 2025 | OWASP top 10 for agentic applications for 2026 | `owasp2026agentic` |
| 35 | Patil | 2025 | The sum leaks more than its parts | `patil2025sumleaks` |
| 36 | Pilán | 2022 | The text anonymization benchmark (TAB) | `pilan2022tab` |
| 37 | Puterman | 1994 | Markov Decision Processes: Discrete Stochastic Dynamic Programming | `puterman1994mdp` |
| 38 | Qian | 2024 | ChatDev: Communicative agents for software development | `qian2024chatdev` |
| 39 | Ruiz | 2026 | Agent mosaic: Recognizing confidentiality leaks in agentic LLM systems | `ruiz2026agentmosaic` |
| 40 | Sánchez | 2016 | C-sanitized: A privacy model for document redaction and sanitization | `sanchez2016csanitized` |
| 41 | Sandhu | 1996 | Role-based access control models | `sandhu1996rbac` |
| 42 | Shao | 2024 | PrivacyLens: Evaluating privacy norm awareness of language models in action | `shao2024privacylens` |
| 43 | Snodgrass | 2004 | Tamper detection in audit logs | `snodgrass2004tamper` |
| 44 | Staab | 2026 | PrivacyFlow: Privacy in AI agents through information flow analysis | `privacyflow2026` |
| 45 | Staddon | 2003 | Dynamic inference control | `staddon2003dynamic` |
| 46 | Sweeney | 2002 | k-anonymity: A model for protecting privacy | `sweeney2002kanonymity` |
| 47 | Talluri | 1998 | An analysis of bid-price controls for network revenue management | `talluri1998bidprice` |
| 48 | Wong | 2007 | Minimality attack in privacy preserving data publishing | `wong2007minimality` |
| 49 | Woodruff | 2004 | Private inference control | `woodruff2004private` |
| 50 | Wu | 2023 | AutoGen: Enabling next-gen LLM applications via multi-agent conversation | `wu2023autogen` |
| 51 | Xie | 2026 | OCELOT: Inference-leakage budgets for privacy-preserving LLM agents | `ocelot2026` |
| 52 | Yang | 2026 | SoK: When safe agents fail together | `yang2026sok` |
| 53 | Zeng | 2024 | The good and the bad: Exploring privacy issues in RAG | `zeng2024goodbad` |
| 54 | Zhang | 2024 | Effective prompt extraction from language models | `zhang2024extraction` |
| 55 | Zhao | 2026 | Evaluating answer leakage robustness of LLM tutors against adversarial student attacks | `zhao2026tutor` |

正文引用时需要留意的同姓同年或易混条目：

- Kenthapadi et al. 有两条：2005（PODS 会议版，`kenthapadi2005simulatable`）与 2013（JCSS 期刊版，`kenthapadi2013simulatable`）。
- `li2023camel` 是 CAMEL 多智能体框架（Li et al., 2023）；`debenedetti2025camel` 是 "Defeating prompt injections by design"（Debenedetti et al., 2025），键名相近而文献不同。
- `owasp2026agentic` 的键名带 2026，但 `year` 字段与 PDF 都是 2025，正文引用形式为 (OWASP GenAI Security Project, 2025)。
- `privacyflow2026` 与 `ocelot2026` 的键名不含作者，对应 Staab et al. (2026) 与 Xie and Li (2026)。

## 2. PDF 中有、refs.bib 中没有的文献

无。PDF 文末列表的 55 条在 refs.bib 中都有对应条目。

另用正则从 PDF 正文（第 1–20 页）抽出全部作者–年份引用，与文末列表比对：正文引用的文献都在文末列表中，没有出现列表之外的作者–年份引用。

## 3. refs.bib 中有、PDF 文末列表未列出的条目

| refs.bib 键 | 文献 | 说明 |
|---|---|---|
| `elyagoubi2026agentleak` | El Yagoubi et al., 2026. AgentLeak: A Full-Stack Benchmark for Privacy Leakage in Multi-Agent LLM Systems. arXiv:2602.11510 | PDF 正文未出现 "AgentLeak" |
| `ling2016physics2` | Ling, Sanny, Moebs, 2016. University Physics, Volume 2. OpenStax | PDF 正文未出现 |
| `wang2025privacyinaction` | Wang et al., 2025. Privacy in Action. Findings of ACL: EMNLP, pp. 17055–17074 | PDF 正文未出现 |
| `wen2026cdi` | Wen et al., 2026. Contextualized Privacy Defense for LLM Agents. ICML. arXiv:2603.02983 | PDF 正文多处以 "CDI" 指称这一方法（摘要、第 5 节正文与表 1 等），但没有给出作者–年份引用，文末列表也没有这一条 |
| `zharmagambetov2025agentdam` | Zharmagambetov et al., 2025. AgentDAM. NeurIPS Datasets and Benchmarks Track | PDF 正文与表格以 "AgentDAM" 指称这一方法，同样没有引用，文末列表也没有这一条 |

## 4. 年份、出处或 arXiv 编号与 refs.bib 不一致的条目

无。55 条的年份、期刊或会议名、页码、DOI 和 arXiv 编号都与 refs.bib 一致。PDF 中的 14 个 arXiv 编号与 bib 中对应条目逐一相同（2307.06865、2307.10719、2308.08155、2405.05175、2502.01822、2502.14143、2503.18813、2509.14284、2604.18660、2606.12341、2606.23075、2609.00595、2610.30418、2610.40714）。

以下差别来自参考文献样式的排版，不属于内容不一致：

- PDF 不打印 `number`（期号）字段，各期刊条目只显示卷号与页码。
- `basin2013monitoring` 与 `deutsch2005privacy` 的 `series`（Lecture Notes in Computer Science）和 `volume`（7687、3363）没有出现在 PDF 中。
- `puterman1994mdp` 的 `isbn` 没有出现在 PDF 中。
- 题名按样式转成句首大写，例如 bib 中的 "Agent Mosaic" 在 PDF 中印作 "Agent mosaic"。
- `hammond2025multiagent` 的作者在 bib 中以 `and others` 结尾，PDF 相应印作 "Smith, C., et al."。

## 附：正文中没有对应参考文献的专名

以下名称在 PDF 正文中出现，但正文没有为它们给出作者–年份引用，文末列表和 refs.bib 中也都没有对应条目（仅记录，供作者判断是否需要补引）：MiniCheck、OpenMAIC、Yuxi、MedAgentSim。ToM 与 CoDef 是 Patil et al. (2025) 提出的两种防御，已由 `patil2025sumleaks` 覆盖。
