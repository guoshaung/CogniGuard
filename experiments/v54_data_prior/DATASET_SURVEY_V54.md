# 其他可接入的公开学生程序数据集：可行性调查（V54 附件）

状态：2026-12-28 的桌面调查。**只查许可、获取方式和内容是否匹配，没有接入任何数据集，也没有下载数据文件。** 表中“未确认”的项没有核实；工作量是估计，未实测。

## 结论

- 有一个四项都满足的：**ProgFeed**（2026 年 6 月发布）。许可是 CC BY 4.0，可直接下载，Python，带教师测试和逐测试结果，主 lab 每个约 200 名学生、389–996 次提交，规模约为 Refactory 的一半。它能否过 V49 阶段 0 门槛（区分度测试 ≥ 4、频率 ≥ 5% 的行为类 ≥ 3）未确认，要盘点后才知道。
- 其余许可清楚又能直接下载的都缺一项：PROGpedia 没有完整测试；IntroClass、ITSP、C-Pack-IPAs 每题太少；DeepFix、ACcoding 没有测试和题面。
- 内容最匹配的三个卡在许可或访问上：Dublin 没有许可声明，FalconCode 需人工审批，CodeWorkout 需用户本人注册 DataShop 且不得再分发。
- Blackbox 已于 2026 年 1 月停止授权；Hour of Code 的两个地址本轮都返回 404；SOBO 是反馈机器人，不是数据集。

## Refactory 自身的许可

- 仓库 LICENSE 是 LGPL-3.0 标准文本，2019-09-16 首次提交后未改。data.zip 在仓库根目录，包内没有许可文件，只有各题的 description.txt。
- README 没有单独的数据许可，只要求引用：“If you use any part of our Refactory tool or data present in this repository, then please do cite…”。论文第 V 节写 “Our dataset and Refactory repair tool are publicly released to aid further research”。
- 没找到伦理审批、学生同意或匿名化说明。LGPL 是否适用于数据、能否再分发学生源码：未确认。建议维持现行做法。
- 论文称另有 14 道题（6,448 份正确、7,290 份错误）未公开，可向作者询问。

## 数据集对照表

| 数据集 | 出处 | 许可（原文措辞） | 获取方式 | 内容 | 匹配度 | 主要障碍 |
|---|---|---|---|---|---|---|
| NUS Refactory（基线） | https://github.com/githubhuyang/refactory | 仓库 LGPL-3.0；无单独数据许可，数据适用性未确认 | 直接下载 | Python；5 题；每题 526–1,343 次尝试，361 名学生；带测试和参考解 | 基线 | 无学生 ID |
| ProgFeed | https://github.com/umass-ml4ed/progFeed-dataset-public ，论文 https://arxiv.org/abs/2606.08807 | “CC BY 4.0 — free to share and adapt with attribution” | 直接下载（约 10 MB） | Python；2025 秋一门入门课；17 个 lab，论文称 43 题；主 lab 每个 182–206 名学生、389–996 次提交；含代码、unittest 测试、逐测试通过掩码（“when available”）、匿名学生 ID、题面 | 高：语言、函数级题目、真实教师测试都与现有构造一致 | 规模约为 Refactory 一半；数据来自 LLM 反馈干预实验；部分 lab 是类或文件读写题；过门槛题数未知 |
| PROGpedia | https://zenodo.org/records/7449056 | “Creative Commons Attribution 4.0 International” | 直接下载（70 MB） | C/C++/Java/Python；16 题；每题 245–1,027 次提交、100–258 名学生；有 Accepted / Wrong Answer / Runtime Error 判定和题面 | 中：规模和许可好，但测试要自建 | 题面只带样例测试；需多语言沙箱；各语言占比未确认 |
| IntroClass | https://github.com/ProgramRepair/IntroClass | LICENSE 为 BSD-3-Clause；官网 “They are released under a BSD license.” | 直接下载 | C；6 题；每题 21–55 名学生、69–268 个出错版本（去重 47–144）；教师黑盒测试 6–9 个，另有白盒测试；逐测试结果随数据提供 | 中：测试真实且结果现成，但规模小一个量级 | 样本太小；同一学生多个版本 |
| ITSP（IIT Kanpur Prutor） | https://github.com/jyi/ITSP | GitHub 标 MIT | 直接下载 | C；74 题；661 份错误提交及对应正确版本，每题中位 9 份（1–22）；485 个测试输入和教师代码 | 低：每题太少 | 无法估计行为类频率 |
| DeepFix（Prutor） | https://www.cse.iitk.ac.in/users/karkare/prutor/ | “data (released under Apache 2.0 license)” | 直接下载（8.2 MB） | C；93 题；6,971 份带编译错误的程序和数万份可编译程序；有 user_id、problem_id；是否含测试和题面未确认（公开代码只读 Code 表） | 低：没有测试和题面就无法判定行为 | 同左 |
| Project CodeNet | https://github.com/IBM/Project_CodeNet | 仓库 Apache-2.0；README 未写数据许可；Linux 基金会 2021-06-22 新闻稿 “will begin to re-license its public datasets … using the CDLA-Permissive 2.0, starting with Project CodeNet”，部分确认 | 直接下载（7.8 GB） | 55 种语言；4,053 题；1,392 万次提交；有 user_id 和判题状态；只有样例输入输出 | 低：不是课堂学生，且无测试 | 测试需自建或借 CodeContests |
| Blackbox / Blackbox Mini | https://bluej.org/blackbox/ | “As of January 2026, the project has been stopped and therefore no access to the data is now granted, existing access will be revoked in August 2026.” | 不可获取 | Java；无统一题目和测试 | 低 | 已关闭；Mini 页面未单独说明 |
| Hour of Code | https://code.org/research ，https://code.org/files/anonymizeddata.zip | 未确认（页面打不开） | 两个地址跳转后都返回 404 | 2013 年积木式迷宫题，约 50 万学生 | 低：不是文本程序，无测试向量 | 链接失效 |
| CSEDM / CodeWorkout（ProgSnap2） | https://pslcdatashop.web.cmu.edu/DatasetInfo?datasetId=3458 ，https://sites.google.com/ncsu.edu/csedm-dc-2021/dataset | DataShop 条款 “You will not distribute data obtained from DataShop”（12-17 旧调查核实，本轮站点连接失败） | 需注册账号并接受条款 | Java；50 题；2019 春、秋两学期，各约 300–500 名学生（旧调查摘要）；数据不含测试，https://github.com/umass-ml4ed/tiktoc 有 17 题 305 个测试但无许可证 | 高：课堂、学生 ID、多次提交齐全 | 须用户本人注册；不得再分发；测试来源无许可 |
| FalconCode | https://huggingface.co/datasets/koutch/falcon_code | 卡片无 license 字段，未确认 | 需申请（gated: manual）；官方站本轮连不上 | Python；第三方论文口径：478 个作业、1,563 名学生、143 万次提交；skill、lab 两类带单元测试 | 高：规模大且带测试 | 人工审批；许可和再分发条件未知 |
| Dublin（Azcona & Smeaton） | https://doi.org/10.6084/m9.figshare.12610958.v1 ，整理版 https://huggingface.co/datasets/koutch/intro_prog | figshare 接口返回的 license 为空；整理版卡片 Dublin 许可一栏空白，未确认 | 可下载，但无许可 | Python；原始 591,707 次提交、666 名学生、3 学年；整理版 21,745 次提交、36+35 个作业，带测试、参考解、匿名用户 ID | 高：技术上最接近现有构造 | 许可未确认；原始记录含上传 IP |
| Menagerie | https://osf.io/q8jbt | “CC-By Attribution 4.0 International” | 直接下载 | Java；1 个开放式结对项目；667 份提交；无测试 | 低：无法形成测试结果向量 | 同左 |
| StudentEval | https://huggingface.co/datasets/wellesley-easel/StudentEval | “openrail” | 登录并同意引用后下载（gated: auto） | 80 名学生为 48 题写的约 1,700 条自然语言提示，带测试 | 低：对象是提示，不是学生程序 | 同左 |
| SOBO | https://arxiv.org/abs/2303.07187 | 不适用；未见数据发布 | — | KTH 课程的代码质量反馈机器人，分析过 1,687 个学生仓库 | 不适用 | 不是数据集 |
| CodeInsight | https://huggingface.co/datasets/stair-lab/code_insights_csv | 卡片标 “cc-by-4.0”；论文 “release our code and the dataset on request” | 需申请（gated: manual） | C++；3,286 名本科生、300 多万次提交、逐测试结果；测试原文是否提供未确认 | 中：规模大，但是 C++ 且要审批 | 同左 |
| LearnML / FixML | https://github.com/kupl/LearnML | “All the tools are licensed under the MIT license.”（数据未单独说明） | 直接下载 | OCaml；10 题；3,547 份正确、664 份错误，每题 97–802 份；带测试和助教参考解 | 中：结构像 Refactory，但语言不同 | 需 OCaml 环境；多数题错误提交只占 4%–21% |
| C-Pack-IPAs | https://github.com/pmorvalho/C-Pack-IPAs | GitHub 标 MIT；“only contains students' submissions that gave their permission…” | 直接下载 | C；25 题；论文初版 653 份正确、513 份语义错误，每题几十份；带测试、参考实现、学生 ID | 低：每题太少 | 同左 |
| CodeBench（UFAM） | https://codebench.icomp.ufam.edu.br/dataset/ | 页面没有许可或条款，未确认 | 直接下载（按学期分包） | Python；2016–2024；5,229 名学生、129 个班、45 万份代码；日志含测试输入和期望输出 | 中：内容丰富但题目按班布置 | 许可未写；每题几十人；用户表含性别、出生年等 |
| ACcoding（北航 OJ） | https://zenodo.org/record/6522395 | 论文 “under a Creative Commons Attribution 4.0 International license”；Zenodo 元数据为 other-open | 直接下载（170 MB） | C/C++ 为主；4,559 题、27,444 名学生、405 万次提交（含代码）；题目表只有难度和时空限制 | 低：无测试，题面未确认 | 同左 |
| Hamburg AD（LREC 2022） | https://www.inf.uni-hamburg.de/en/inst/ab/lt/resources/data/ad-lrec.html | “Creative Commons Attribution-NonCommercial 4.0 International License” | 直接下载 | Java/Python；21 题；每学期 85–128 名学生；只收通过全部测试的解 | 低：只有一个行为类 | 同左 |
| Code Hunt | https://github.com/microsoft/Code-Hunt | 无许可证，仓库已归档 | 直接下载 | 24 关、约 250 名学生、约 1.3 万份程序；是否含测试未确认 | 低 | 许可缺失 |
| CodeContests（非学生） | https://huggingface.co/datasets/deepmind/code_contests | “made available under the terms of the CC BY 4.0 license” | 直接下载 | C++/Python/Java；约 1.36 万题；含正确和错误的人类解答，公开、私有、生成三类测试；无用户 ID | 中：测试现成、规模大，但对象是竞赛选手 | 不能称学生程序 |

## 可直接接入的排序（工作量为估计，未实测）

1. **ProgFeed**，约 3–5 人日到阶段 0 结论和协议冻结。
   - 把 unittest 测试转成“调用表达式 + 期望输出”：1–1.5 日。测试文件我没有打开，可转换性未确认。
   - 转成现有题库目录结构并隔离执行：1 日。
   - 门槛检查和预注册：1–1.5 日。
   - 正式运行的 CPU 与 V49 同量级（约 10 CPU 小时）。
   - 风险：过门槛的题可能不足 4 道；部分提交发生在学生看过 LLM 给出的失败用例之后。
2. **PROGpedia**，约 6–9 人日。
   - 为至少 4 题写输入生成器，以 Accepted 提交的一致输出作判定：2–3 日，属构造测试。
   - 多语言隔离执行：1.5–2 日，需先获准准备编译环境。
   - 向量、门槛、协议：2 日。
3. **IntroClass**，约 1.5–2.5 人日。逐测试结果已随数据提供，主要是建题库和过门槛。每题只有几十名学生，只够做小样本复核。

不在排序内：Dublin 整理版技术上最省事（约 2 人日），前提是作者书面确认许可；FalconCode、CodeInsight 需申请。非学生的后备是 CodeContests。

## 说明

- **ProgFeed 已另行复核一次**（2026-12-28，直接读仓库页与 arXiv 摘要页）：仓库公开，许可为 CC BY 4.0；README 写明只收录同意用于研究的学生、学生标识已匿名、含 autograder 测试与逐测试结果；摘要写的是入门 Python 课、17 个 lab、215 名同意的学生、6,693 次提交。README 没有伦理审批声明。
- **ProgFeed 的计数口径。** 表中每个 lab 的学生数和提交数来自仓库目录名计数，没有下载数据文件；目录计数合计 7,130 次提交，论文写 6,693，差异未确认。
- **两个站点连不上。** DataShop 和 FalconCode 官方站在调查时连接失败，相关条目沿用 12-17 的旧调查或第三方论文（https://arxiv.org/abs/2405.05347）的说法，表中已标注。
- **一次误下载，已删除。** 检查 DeepFix 压缩包地址是否有效时，抓取工具把 8.16 MB 的压缩包自动存进了会话缓存；没有打开，已删除。此后对二进制地址只发 HEAD 请求。
- **旧调查起点：** `experiments/v25_edujoint/data/DATA_SOURCE.md`。其中 Refactory、ITSP、Dublin、FalconCode、Blackbox 的结论本次复核一致；Menagerie 的许可已补上（CC BY 4.0）。

其他来源：
- Linux 基金会新闻稿：https://www.linuxfoundation.org/press/press-release/enabling-easier-collaboration-on-open-data-for-ai-and-ml-with-cdla-permissive-2-0
- PROGpedia 论文：https://doi.org/10.1016/j.dib.2023.108887
- C-Pack-IPAs 论文：https://arxiv.org/abs/2206.08768
- IntroClass 官网：https://repairbenchmarks.cs.umass.edu/
- DeepFix 仓库说明：https://bitbucket.org/iiscseal/deepfix
- ACcoding 论文：https://doi.org/10.1038/s41597-024-03392-z
- CodeInsight 论文：https://www.alphaxiv.org/abs/2609.00940
- SPLICE 数据集目录：https://splice.cs.vt.edu/datasetcatalog/
