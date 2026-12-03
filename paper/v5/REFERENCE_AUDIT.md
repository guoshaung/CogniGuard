# 参考文献核查表（v5，2026-12-03）

核查方式：逐条网络检索（出版方页面、ACL Anthology、DBLP、arXiv 列表页等的检索结果）。本环境无法直接访问 arXiv、Crossref、DBLP 的接口，
所有结论来自检索结果摘要，没有逐篇打开原文。`refs.bib` 只按核实到的信息修改；未能确认的条目在 bib 的 `note` 字段标为“待核查”，会显示在参考文献列表中。

状态：✅ 题目、出处、年份已确认；◐ 部分确认（见说明）；❌ 未能确认。

## A. 此前新增的 38 条

| 键 | 状态 | 核实结果与对 bib 的改动 |
|---|---|---|
| li2023camel | ✅ | NeurIPS 2023，作者 5 人一致 |
| hong2024metagpt | ✅ | ICLR 2024；**作者顺序已按会议版改正**（原 bib 把 Ceyao Zhang 排在 Jinlin Wang 之前），补全 15 位作者 |
| wu2023autogen | ✅ | arXiv:2308.08155，补全 14 位作者 |
| qian2024chatdev | ✅ | ACL 2024，pp. 15174–15186，补全作者与页码 |
| park2023generative | ✅ | UIST 2023，补 DOI 10.1145/3586183.3606763 |
| chen2024agentverse | ◐ | 题目与 ICLR 2024 确认；arXiv 版与会议版作者名单不同，只保留已确认的前两位作者 + others |
| guo2024survey | ✅ | IJCAI 2024，pp. 8048–8057，补 DOI |
| xi2023rise | ◐ | arXiv:2309.07864 确认；只确认第一作者（共 30 人），其余作者名已从 bib 中删去 |
| wang2024survey | ◐ | 期刊与 DOI 10.1007/s11704-024-40231-1 确认；**卷号 18、文章号 186345 未能确认，已删除**；作者只保留已确认的前两位 |
| yao2023react | ◐ | ICLR 2023 确认；作者名单未逐人核对 |
| lewis2020rag | ✅ | NeurIPS 2020，补全 12 位作者 |
| packer2023memgpt | ✅ | arXiv:2310.08560，作者 7 人一致 |
| kasneci2023chatgpt | ◐ | 期刊、卷 103、文章号 102274、DOI 确认；只确认第一作者，其余作者名已删去 |
| zhang2024psysafe | ✅ | ACL 2024，pp. 15202–15231 |
| cohen2024worm | ✅ | arXiv:2403.02817 |
| gu2024agentsmith | ✅ | ICML 2024，PMLR 235:16647–16672 |
| tian2023evil | ✅ | arXiv:2311.11855 |
| zeng2024autodefense | ✅ | arXiv:2403.04783 |
| yuan2024rjudge | ◐ | **出处由 arXiv 改为 Findings of EMNLP 2024**（pp. 1467–1490，DOI 已补）；只保留第一作者 |
| ruan2024toolemu | ◐ | ICLR 2024 确认；作者名单未逐人核对 |
| carlini2021extracting | ✅ | USENIX Security 2021，pp. 2633–2650，补全 12 位作者 |
| zeng2024goodbad | ✅ | Findings of ACL 2024，pp. 4505–4524；**作者顺序已按 ACL Anthology 改正**，补 DOI |
| shao2024privacylens | ✅ | NeurIPS 2024 Datasets and Benchmarks，作者 5 人一致 |
| dwork2014algorithmic | ✅ | FnT TCS 9(3–4):211–407，补 DOI |
| sweeney2002kanonymity | ✅ | 10(5):557–570；期刊名改为 “International Journal on …”，补 DOI |
| brewer1989chinese | ✅ | 1989，pp. 206–214；会议名改为 IEEE Symposium on Research in Security and Privacy |
| sandhu1996rbac | ✅ | IEEE Computer 29(2):38–47 |
| dinur2003revealing | ✅ | PODS 2003，pp. 202–210，补 DOI |
| chin1982auditing | ✅ | IEEE TSE SE-8(6):574–582，补 DOI |
| nabar2006towards | ✅ | VLDB 2006，pp. 151–162 |
| issa2020operational | ✅ | IEEE TIT 66(3):1625–1657 |
| karp1972reducibility | ✅ | Plenum Press 1972，pp. 85–103，补编者与 DOI |
| bernstein2002complexity | ✅ | Math. Oper. Res. 27(4):819–840（v5 正文未引用） |
| schneier1999secure | ◐ | 题目、期刊、1999、pp. 159–176 确认；**卷期两处来源不一致（2(2) 与 1(3)），已从 bib 删除卷期**，保留检索到的 DOI |
| haber1991timestamp | ✅ | J. Cryptology 3(2):99–111，补 DOI |
| gray1993transaction | ✅ | Morgan Kaufmann 1993（出版方页面另记 1992 年 9 月发行） |
| camacho2007mpc | ✅ | Springer London，第 2 版，版权年 2007，补 DOI |
| liu2023trustworthy | ✅ | arXiv:2308.05374，作者 9 人一致 |

## B. 更早加入、来自项目笔记的二手条目

| 键 | 状态 | 核实结果与对 bib 的改动 |
|---|---|---|
| ocelot2026 | ✅ | arXiv:2606.12341，题目与作者（Jin Xie, Songze Li）确认 |
| privacyflow2026 | ◐ | arXiv:2610.40714 存在；**原 bib 题目有误，已改为检索到的题目**；作者未查到，标“作者待核查”。正文对它的描述已相应改写 |
| agentmosaic2026 | ◐ | 题目与作者（Ruiz, Luceri, Ferrara）来自摘要镜像页与报道，未见 arXiv 原页 |
| mtcollusion2026 | ◐ | arXiv:2605.19847，**题目改为 “Auditing Privacy in Multi-Tenant RAG under Account Collusion”**；作者名单各来源不一致，标“作者待核查” |
| dpmultirag2026 | ❌ | 按题目、期刊、DOI 检索均无结果；**已删去 bib 中的 DOI，标“待核查”**。正文仍有 3 处引用，定稿前须由作者确认原始来源或删除 |
| ragfort2025 | ◐ | 已正式发表于 AAAI 2026（40(37):31654–31661，DOI 已补），题目补全；作者未查到，标“作者待核查” |
| kebench2026 | ◐ | arXiv:2602.09319，题目补全，第一作者 Zhisheng Qi（另有 11 位合作者未列） |
| eedi2024kaggle | ✅ | Kaggle 竞赛（2024 年 9–12 月）确认 |
| sdrag2026、signalsqueries2026、tag2026、contextguard2026 | ❌ | v5 正文未引用，本轮未核查，bib 中标“待核查” |

## C. 仍需作者处理

1. `dpmultirag2026`：无法确认存在，需提供原文或删除引用。
2. 标“作者待核查”的 3 条（privacyflow2026、mtcollusion2026、ragfort2025）需从原文首页补作者。
3. 标 ◐ 且写为 “others” 的条目，投稿前从出版方页面补全作者名单。
4. 其余 41 条（V3 及更早版本已有的条目）不在本轮核查范围内。
