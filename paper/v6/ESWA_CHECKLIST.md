# ESWA 投稿要求对照（依据用户 2026-12-08 提供的 Guide for Authors 原文）

## 1. 必须改（不改会被退回或不送审）

| 要求（指南原文要点） | 当前论文 | 要改什么 |
|---|---|---|
| 双盲评审：标题页（作者、单位、致谢、利益声明、通讯地址与邮箱）与匿名稿件分开提交；稿件与补充材料不得含作者身份信息 | 正文含作者与单位；“数据与代码可得性”写了仓库分支名，补充材料同样 | 拆出 title page；正文与补充材料匿名化；仓库链接改为匿名链接（评审期），录用后再换真实链接 |
| 摘要不超过 250 词，独立可读，避免引用与非标准缩写 | 英文 v7 摘要 334 词；中文 v8.2 摘要三段，含 OPD、CGC 等缩写 | 英文摘要压到 250 词以内，缩写首次出现时定义或不用 |
| 关键词 1–7 个，英文，避免含 and / of 的多词组 | 6 个 | 按 H1 草稿换为应用导向的关键词，检查不含 and / of |
| 生成式 AI 使用声明：投稿时在参考文献前加独立一节 “Declaration of generative AI and AI-assisted technologies in the manuscript preparation process” | 没有 | 必须加。写作、代码与实验编排中使用了 AI 工具，须如实声明；被评测的大模型属于研究方法，在方法与实验部分说明 |
| 数据：本刊适用 Option C，须把研究数据存入数据仓库并在投稿时给出链接，不能共享时写明理由 | 只写了 GitHub 分支 | 代码、预注册、冻结结果存入可给出持久标识的仓库（如 Zenodo，带 DOI）；评审期用匿名链接 |
| 章节用阿拉伯数字编号 1、1.1、1.1.1，交叉引用用编号 | 一级标题用罗马数字并居中，三级标题为行内标题；8 个节标题带 \ev{} 证据标签 | 改为阿拉伯数字、左对齐；证据标签从标题移到正文或表注 |
| 图：每个图单独提交文件（Figure_1…），矢量图 EPS/PDF 嵌入字体；文字不得相对图过小 | 图为 PDF，标注字号 5.6–7 pt | 每图另存为 Figure_n.pdf；按最终版面重新检查字号，标注不小于约 7 pt |
| 表：可编辑文本，表注在表下，避免竖线与底纹，正文须引用每张表 | 用 booktabs，无竖线；表题里放了大段说明 | 表题只留短标题与必要说明，其余移到表下注释 |
| 参考文献：APA 第 7 版作者–年份格式，按字母排序；有 DOI 就给 DOI；预印本须注明 preprint 与 DOI；每条必须真实存在 | elsarticle-harv（作者–年份） | 保留作者–年份制，补全 DOI，预印本标注；投稿前对全部条目做一次真实性核对 |

## 2. 应该补（属常规内容）

| 要求 | 当前 | 做法 |
|---|---|---|
| Highlights：3–5 条，每条不超过 85 个字符（含空格），单独文件，文件名含 highlights | 没有 | 见第 4 节草稿 |
| CRediT 作者贡献声明 | 没有 | 两位作者按 CRediT 角色列出 |
| 利益冲突声明（declarations tool 生成的 Word 文件） | 没有 | 投稿时用 declarations tool 生成；无冲突则选 “I have nothing to declare” |
| 资助声明 | 没有 | 写明资助来源与编号；没有就用指南给出的标准句 |
| 补充材料须在正文中引用，并各有简短说明 | 补充材料单独文件，正文以 S- 前缀引用 | 保留；每个补充文件给一句说明 |
| 附录编号为 A、B，公式 (A.1)、表 A.1、图 A.1 | 主文件附录宏已改为字母 | 若有正文附录，检查公式与表图编号格式 |
| 英文统一用美式或英式拼写，不混用 | 未检查 | 润色时统一 |

## 3. 范围与组织

- **范围：** 指南列出的领域包括 multi-agent systems、knowledge management、information management、auditing、risk assessment、education、medicine。本文同时落在多智能体系统、信息管理与审计、教育应用几项上；摘要、关键词与 cover letter 用这些词表述，强调“expert and intelligent systems 的设计、开发、测试与实现”，并给出部署指南（指南明确提到 practical guidelines）。
- **术语：** 指南要求用标准术语、说明每个组件如何适配具体问题，强调真正的创新而不是给已有概念改名。本文自定义的名称（见证、OPD、CGC、联合视图等）在首次出现时须同时给出标准说法（如最小重构集合、带机会成本的约束序贯决策、两阶段提交式交付协议、接收者子集的联合观察），并说明与已有概念（可模拟审计、min-entropy 预算、信息流控制）的区别。
- **组织：** 指南不规定固定章节，但要求编号清晰。建议结构：1 引言（含贡献列表）；2 相关工作（含应用小节）；3 问题形式化；4 方法；5 实验（5.1 研究问题，5.2 数据集，5.3 对比方法，5.4 评价指标，5.5 实现细节，之后按研究问题报告主结果、消融、敏感性、效率、审计、真实系统）；6 系统实现与部署指南；7 讨论（含局限）；8 结论；随后为 CRediT、利益冲突、资助、数据可得性、生成式 AI 声明、参考文献。致谢只放标题页。

## 4. Highlights 草稿（字符数含空格）

1. Joint control of inference and reconstruction leakage in multi-agent LLM systems（80）
2. A shared recipient ledger checks every delivery against colluding user groups（77）
3. Refusals depend only on the requester's view, so they reveal no peer holdings（77）
4. Collusion leakage fell from 54-59% to about 1% on Sum Leaks scenarios（69）
5. Zero coalition reconstructions in a real multi-agent classroom (OpenMAIC)（73）

第 5 条依据的是 OpenMAIC 全体学生口径，属事后分析；若只用预注册结果，可换为：
5'. Only method with zero joint-view violations against four baselines（约 66）
