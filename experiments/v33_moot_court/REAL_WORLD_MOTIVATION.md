# REAL_WORLD_MOTIVATION：现实制度依据

2026-12-21。来源由只读子代理在线核读。条款号与页码按规则 PDF 的印刷页码（括号内为 PDF 页）。论文引用前建议作者再人工打开原文核对一次。

## 0. 四类内容必须分开表述

| 类别 | 本项目中的内容 | 能怎么说 |
|---|---|---|
| A. 现实比赛的正式制度 | Jessup Rule 4.8、4.7、2.14、10.16；ICC Moot 法官 FAQ；Price Moot Rule 9 | 只陈述规则文本规定了什么 |
| B. AI 模拟法庭的已有研究 | AI-Assisted Moot Courts（CSLAW '26）、SimCourt、AgentCourt 等 | 只陈述它们做了什么，不说它们涉及保密反馈 |
| C. 我们自行构造的模拟教学环境 | 多角色庭审与私人辅导、合成案件、合成评价规则 | 明说是模拟环境 |
| D. 实验中人为设置的保护目标 | 内部案件分析资产 T_E、T_P、T_EP；学生 D 的达标属性 S_D | 明说是按 A 类规则的精神设置的保护目标，不是真实备忘录或真实成绩 |

**不得声称：**

- Jessup 或任何赛事已部署多智能体或 AI 评审系统；
- 现实中已经发生过反馈泄露事件。

本次检索没有找到任何这样的来源。

## 1. Jessup（Philip C. Jessup International Law Moot Court Competition）

**链接说明**

- 作者给的 2025 链接 `https://www.ilsa.org/Jessup/Jessup2025/Rules/Jessup%202025%20Official%20Rules.pdf` 目前打开是 “Page not found”。
- 实际可访问的存档：
  - 2025：`https://www.ilsa.org/History/Jessup%202025/Rules.pdf`
  - 2026：`https://www.ilsa.org/History/Jessup%202026/Rules.pdf`

**相关条款**（2025 版）

| 条款 | 位置（2025） | 适用范围 | 准确解释 |
|---|---|---|---|
| **4.8 Commentary by Judges** | p.17（PDF 23） | 法官在每场庭审结束后给参赛队的点评 | 鼓励法官赛后直接给反馈，但有两条限制。(a) 预赛：反馈不得泄露 Bench Memorandum 的内容、个人辩手分数或比赛结果。(b) 淘汰赛：不得泄露 Bench Memorandum 的内容或个人辩手分数；比赛结果只有经 Administrator 指示才能公布。原文：“may not provide any feedback that would reveal the contents of the Bench Memorandum” |
| 4.7 Bench Memorandum | p.16（PDF 22） | 法官 | 法官须对备忘录内容严格保密，不得向队员或指导老师披露 |
| 2.14 Confidentiality of the Bench Memorandum | p.11（PDF 17） | 所有人 | 备忘录严格保密；参赛队使用即取消资格；意外获得须报告并销毁或交回；看过的人不得担任练习赛法官 |
| 2.13(c) Practice Moots | p.10（PDF 16） | 练习赛法官 | 须未接触过备忘录；反馈限于风格、技巧与一般国际法规则 |
| 4.3 Team Advisors | p.14（PDF 20） | 担任法官的指导老师 | 不得接触备忘录 |
| 8.7(a)、9.12(a)、10.12(a) | pp.39、43、47 | 成绩发放 | 晋级队只拿到本队总评分表，拿不到各法官的评分表；国际淘汰赛中法官不得透露确切分数 |
| **10.16 Reporting of Results** | p.48（PDF 54） | 国际轮结束后 | 各队会收到各法官的评分表（含评语）与辩手排名 |
| AI 或生成式工具 | — | — | 2025、2026 全文都没有相关条款 |

**2026 版**：2.14、4.7、4.8 的编号与条文和 2025 相同，4.8 仍在 p.17；10.16 移到 p.49。

**对本项目的准确含义**

1. “赛后点评不得泄露 Bench Memorandum 内容与个人辩手分数”有明确的成文依据。它规定的是**点评环节的披露限制**。
2. **个人分数不是永久保密**：10.16 规定国际轮结束后会发放各法官的评分表。正确表述应是“在当场反馈环节，反馈不得泄露个人分数”，不是“个人分数永久保密”。
3. 规则约束的是人类法官“不得泄露”，没有规定泄露的判定方法。v33 的贡献是把“反馈是否会让接收者（或多名接收者合起来）推断出受保护内容”形式化，这是我们的建模选择，不是规则本身的内容。
4. 规则禁止泄露的是备忘录的**内容**。v33 把它细化为“案件特有的争议焦点、论证依赖与追问策略”等结构化对象（KNOWLEDGE_ASSET_MODEL），属于 D 类人为设置。

## 2. 其他赛事（印证来源）

| 赛事 | 来源 | 位置 | 准确解释 |
|---|---|---|---|
| IBA ICC Moot Court 2026，法官 FAQ | `https://iccmoot.com/wp-content/uploads/2025/08/FAQ-for-Judges_-2026.pdf` | Q40 p.9；Q46 p.10；Q49 p.11 | Q40：Bench Memorandum 严格保密，全文与摘录都不得分享。Q46：反馈每场共 10 分钟，只评口头技巧，**禁止评论论证实质**，要求泛化、不点名具体辩手。Q49：赛后各队收到全部评分表。**这是 FAQ，不是正式规则**；正式规则 PDF 下载失败，未核实 |
| Price Media Law Moot 2026/27 | `https://www.law.ox.ac.uk/sites/default/files/2026-11/2026-2027%20Competition%20Rules%20Price%20Media%20Law%20Moot%20Court.pdf` | Rule 9.1、9.2，p.23；AI 条款 p.8–9 起 | 9.1：法官每场后给反馈，但不公布判定。9.2：各队可查看本队评分表，不可查看他队。另有强制 AI 使用声明。规则正文没有备忘录保密条款 |
| Vis Moot（第 33 届规则，第三方大学转载；第 31 届仲裁员指引，官网） | `https://giurisprudenza.unime.it/sites/dip04/files/2025-10/33rd-Vis-Moot-Rules.pdf`；`https://www.vismoot.org/wp-content/uploads/2024/02/31st-Vis-Moot_General-Arbitrator-Instructions_FINAL.pdf` | 规则第 62、74、84–86 段；指引 p.4–5 | 鼓励庭后口头点评；仲裁员独立打分；赛后发分数，但不附仲裁员姓名；有 AI 使用与披露条款。**未见** “Bench Memorandum” 一词 |

**小结**

- “内部评审材料保密 + 点评不得点名或泄露个人分数”在 Jessup（成文规则）与 ICC（法官 FAQ）中都存在。
- Price、Vis 只约束分数的发放范围，不涉及备忘录。
- 高校内部模拟法庭的规定本次没有检索到可靠来源，未核实。

## 3. AI 模拟法庭已有研究（B 类）

| 文献 | 内容 | 与本项目的关系 |
|---|---|---|
| Zhang, Nadeem, Zheng, Stammbach, Henderson，AI-Assisted Moot Courts，CSLAW '26（ACM），arXiv 2603.04718 | 模拟特定美国最高法院大法官的提问；两层评估：真实性与教学有用性（议题召回、问题类型分布、谬误识别），多数指标用 LLM 裁判，并经人工校准 | 提供法官提问角色与可复用的评估思路。不涉及备忘录、隐私或私人反馈 |
| SimCourt（arXiv 2508.17322，作者标注 ACL 2026 Findings；代码 MIT） | 多角色 LLM 智能体模拟中国刑事庭审五个阶段，以模拟法庭教学为动机，评估重点是判决 | 候选宿主之一（见 HOST_AND_LICENSE_REVIEW） |
| AgentCourt（arXiv 2408.08089） | 对抗、可自我进化的律师智能体 | 候选宿主，无许可证 |
| Serra 2025，AI Lawyering Skills Trainers（J. Law, Tech. &amp; the Internet 16(1)） | 以 MootMentorAI 为例的 AI 庭审训练与反馈工具 | 说明 AI 模拟法庭反馈已进入法学教育实践讨论；全文 403，是否有实证未核实 |
| Salinas 等 2026，Law Professors Prefer AI Over Peer Answers（Stanford 工作论文） | 教授盲评中 LLM 答案胜率 75% | 服务评价可参考其盲评设计 |

本次检索中，没有任何一篇研究法官反馈中备忘录内容或个人分数的推断泄露。这只是本次检索的结论，不是系统综述。

## 4. 可以写进论文的动机表述（建议）

- 可以写：在模拟法庭竞赛中，赛后点评被要求不得泄露 Bench Memorandum 内容与个人辩手分数（Jessup Rule 4.8；ICC 法官 FAQ Q40、Q46）。当点评由多个 AI 角色生成并分别发给不同学生时，单条点评合规不能保证多条点评合起来也不泄露。v33 在一个合成的模拟法庭教学环境中检验这一风险及其控制。
- 不可以写：Jessup 使用了 AI 评委；现实中发生过泄露；个人分数永久保密。
