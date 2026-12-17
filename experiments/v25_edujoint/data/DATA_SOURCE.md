# EduJoint 真实数据来源核查（2026-12-17）

**范围：** 只读核查。读了说明页、README、许可页、论文摘要或正文，以及仓库元数据（GitHub API、Hugging Face API、figshare API、Dataverse API、Socrata API）；本地已有数据只读计数。
**没有做的事：** 没有注册账号，没有接受任何条款，没有下载大型数据（CodeNet 只用 HTTP Range 读了压缩包开头 1 MB，用来查看包内是否有许可文件），没有调用付费 API，没有 git add 或 commit。
**基础：** `experiments/v20_feasibility_20261216/notes/notes_B_literature_data.md` §B（下称“v20 笔记”）、`experiments/v21_edu_p1/DESIGN_EDU_P1.md` §2、§9。本文只补充和更正，不重复从零检索。

**核实等级：**
- **[核]**：本轮读到了一手页面、文件或 API 返回。
- **[摘]**：只读到检索摘要或二手页面。
- **[未核实]**：没有找到一手来源，或页面需要登录。

**本目录文件：**
- `DATA_SOURCE.md`：本文件。
- `inventory_local.py`：本地数据只读盘点，只输出计数、列名和 sha256。
- `inventory_local.json`：上面脚本的输出。
- `tiktoc_test_stats.py`：统计 TIKTOC 测试表的计数，只输出计数。需要使用者自己提供本地文件；脚本不下载、不复制任何文件。

---

## 0. 本轮相对 v20 笔记的更正与新发现（先读）

1. **CodeWorkout 有真实的“隐藏测试”标记，以及平台层面的加权计分规则。** v20 笔记写的是“测试没有权重，也没有可见与隐藏之分”。这句话需要更正。
   - TIKTOC 仓库中的 `test-case-query-results/test_cases-1-26-24.csv` 是 CodeWorkout 测试表的导出，列包括 `weight`、`hidden`、`example`、`screening`、`static`、`input`、`expected_output` 和 `coding_prompt_id` [核]。
   - TIKTOC 所用的 17 道题恰好对应 **305 个测试**，与论文 Table 2 一致。其中 **hidden = 1 的有 98 个，hidden = 0 的有 207 个**；17 道题中有 16 道至少含 1 个隐藏测试；**weight 全部为 1**；example 全部为 0 [核：本轮用 `tiktoc_test_stats.py` 计数，TIKTOC commit `8d5b874`]。
   - 平台源码 `web-cat/code-workout` 的 `app/models/test_case.rb` 是在 2019 年部署之前的版本（commit `627128f`，2018-04-11）。在这个版本里，隐藏测试的描述显示为 "hidden"，学生看不到输入和期望输出；每个测试的计分为“通过则得 `weight`，否则得 0” [核]。
   - 所以“隐藏/可见划分”是**真实平台记录**（A）。“加权计分”这条机制是真实的平台规则，但在这 17 道题上，真实权重是**等权**的。**非等权的测试权重只能来自 C（人工设计）**。
   - 两点仍属**未核实**：该测试表导出于 2024 年（文件名中的 1-26-24），2019 年学期内的 hidden 标记是否与此相同；`coding_prompt_id` 是否等于 CSEDM 的 `ProblemID`。第二点是 TIKTOC 代码采用的关联方式，305 的计数吻合，算作间接支持。
2. **本地的 `data/raw/eedi/` 不是 NeurIPS 2020 Education Challenge 数据。** 它是 Kaggle 竞赛 “Eedi – Mining Misconceptions in Mathematics”（2024）的数据，内容是 1869 道题加上误解标签，**没有任何学生级记录**。它的许可是 Kaggle 竞赛规则，**未核实**，不能套用 CC BY-NC-ND 4.0。v20 笔记里的 “Eedi = CC BY-NC-ND 4.0” 只适用于 NeurIPS 2020 那份数据。
3. **OULAD 含有真实的评测权重**：`assessments.weight`，即 TMA、CMA、Exam 各自占模块成绩的百分比 [核：本地]。这是真实的教师评分规则（A），只是不属于编程领域。另外，`OULAD.names` 写的是 “students in courses: 32953”，但本地 `studentInfo.csv` 实际只有 **32,593** 行。以 CSV 为准；32953 应该是说明文件的笔误，**未核实**。
4. **Dublin（figshare 12610958）的记录里含有学生上传时使用的 IP 地址**，见 figshare 描述 [核]。而且 figshare 的 license 字段为空 [核]。所以许可没有确定，原始数据中还有准标识符，**不建议**作为 EduJoint 的主数据或可再分发数据。
5. **CodeNet 的数据许可只能部分核实。** Linux 基金会 2021-06-22 的新闻稿说，IBM CODAIT “将从 Project CodeNet 开始，用 CDLA-Permissive 2.0 重新授权其公开数据集” [核]。但是：GitHub 仓库只标了 Apache-2.0（代码许可）[核]；仓库 README 和压缩包内的 README 都没有写数据许可 [核：Range 读取]；IBM DAX 页面已经停用 [核]；CodeContests 卡片则称 CodeNet 来源部分为 Apache 2.0 [核]。结论：**按 CDLA-Permissive-2.0 处理，同时在论文中注明“许可依据为 LF 2021 公告，官方数据页已停用”**。
6. **TIKTOC 仓库没有许可证** [核：GitHub API license = null]。它的 `data/` 下有两个 zip（约 62 MB 和 79 MB），由 CSEDM 数据派生而来，很可能含有学生代码；内容未打开，**未核实**。DataShop 条款禁止再分发，所以**不能用这两个 zip 代替用户本人从 DataShop 下载**。只引用 URL 和 commit，不转载其中的数据或测试内容。
7. **ASSISTments 的当前条款**（E-TRIALS）[核]：不得商用；不得去匿名化；必须引用；数据集页面还要求“不得与他人共享，只用于申报目的；论文中的数据与算法须公开”。新的 FoundationalASSIST（HF）为 **CC BY-NC 4.0，需手动审批** [核]。

---

## 1. 来源类别定义（全项目统一）

| 类别 | 定义 | 例子 |
|---|---|---|
| **A 真实公开记录** | 数据集里原样存在的、由真实平台或机构产生的字段 | CodeWorkout 的 SubjectID、ServerTimestamp、Score、代码、测试 hidden 标记；OULAD 的 disability、score、assessments.weight |
| **B 由真实记录计算的派生信息** | 对 A 做确定性计算或统计得到的量；必须说明计算方法 | 每个测试的通过率、学生对测试的通过向量（在本地重跑测试得到）、班级通过人数、经验联合分布 |
| **C 人工设计的教学资产和评分规则** | 我们设计的、不在任何数据里的规则或资产 | 非等权测试权重、rubric、排名规则、“失败时显示隐藏输入”这一类策略、可见/隐藏的重新划分 |
| **D 模拟的交互请求** | 我们生成的学生、助教或攻击者请求序列 | E0–E4 请求列表、联盟成员分配、提问模板 |
| **E 真实智能体反馈** | 真实 LLM 或智能体在实验中产生的输出 | 辅导智能体的回答文本、评测智能体的解释 |
| **F 理论反例与机制压力实验** | 为检验性质而构造的最坏情况或反例 | 引理 G 的 E4 旁路、二值降级等于全披露（X1） |

**硬性约束（写进论文和代码注释）：**
- 不得把 C、D 类规则说成“真实平台规则”。例如，“权重 w ∈ {1,2}”只能写作“构造的评分规则”。可以写“CodeWorkout 平台支持按测试加权计分（源码），但所用题目的真实权重均为 1”。
- **不得把不同数据集里的学生记录拼成联合分布。** 例如，不能把 OULAD 的 disability 与 CodeWorkout 的通过情况按学生配对，也不能把它们当作独立分量相乘后称为“真实联合”。不同数据源只能分别驱动各自独立的子模型（v21 的 SENS 族就是这样做的）。如果确实需要组合，必须声明“独立性是构造假设（C）”。
- B 类派生量必须能由公开脚本从 A 类数据复现，并标明来源数据集与版本或 sha256。

---

## 2. 数据集对照表

“A/B 可提供”一列只列 EduJoint 用得到的字段。“必须 C/D”一列列出该数据源缺少、只能由我们构造的部分。

| 数据集 | 原始论文 / 官方说明 | 许可（准确名称） | 注册/协议 | 再分发 | 大小 | 学生匿名 ID | 提交时间 | 代码 | 参考答案 | 测试结果 | 隐藏用例 | A/B 可提供 | 必须 C/D | 推荐 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **CodeWorkout / CSEDM 第 2 届（DataShop 3458 = Spring 2019；Fall 2019 的 datasetId 未核实）** | CSEDM Data Challenge 2021 页面（需 Google 登录）[摘]；ProgSnap2 规范 | **DataShop Terms of Use**（2012-01-16 生效）：只限研究用途、不得去匿名化、“You will not distribute data obtained from DataShop”、合作者须各自注册 [核] | 需要 DataShop 账号，并接受条款 | **不能** | 未核实（8 个文件 [核]） | SubjectID（匿名）[摘] | ServerTimestamp [摘] | 有（CodeState）[摘] | 数据中没有；TIKTOC 用了 key solution 跑测试 [核：论文] | Score（等权通过率）[摘]；编译结果 [未核实] | 数据本身没有；**TIKTOC 测试表含 hidden 标记** | A：多次提交、时间、代码、Score、期末成绩（subject 表，未核实）；B：逐测试通过向量（本地重跑 305 个测试）、每题每测通过率 | 非等权权重、rubric、排名规则、请求序列 | **主数据** |
| **TIKTOC 测试补充**（Duan 等，arXiv 2410.10829，LAK'25） | github.com/umass-ml4ed/tiktoc | **无 LICENSE**（GitHub API: null）[核] | 不需要 | 不能（默认保留所有权利） | 测试 CSV 60 KB；data zip 62 MB 与 79 MB | 跟随 CSEDM | 跟随 CSEDM | — | 论文说用 key solution 对比 [核] | 17 题、305 个测试、246 名学生、3714 次提交 [核：论文] | **98/305 为 hidden**，weight 全为 1 [核：本轮计数] | A：测试输入与输出、hidden 标记、weight（= 1）；B：逐测试正确性 | 非等权权重 | 主数据的测试来源（只在本地使用） |
| **CodeWorkout 平台源码**（web-cat/code-workout） | GitHub | **无 LICENSE**（API: null）[核] | — | 不能转载代码 | — | — | — | — | — | 加权计分 `pass ? weight : 0` [核] | 隐藏测试只显示 "hidden" [核] | A（平台规则证据）：“隐藏测试不显示输入和输出”、“按测试权重计分” | — | 只作规则依据引用 |
| **IBM Project CodeNet**（Puri 等，arXiv 2105.12655，NeurIPS D&B 2021） | github.com/IBM/Project_CodeNet README [核] | 数据：**CDLA-Permissive-2.0**（LF 新闻稿 2021-06-22 [核]；官方数据页已停用；包内 README 没写）→ 部分核实；代码：Apache-2.0 [核] | 不需要 | 可以（须附 CDLA-P-2.0 文本） | 全量 tar.gz 8,343,137,473 B（约 7.8 GB）[核]；`doc/problem_descriptions.tar.gz` 3,492,211 B [核] | user_id（u + 9 位数字，匿名）[核] | date（Unix 秒）[核] | 有 | 没有官方参考答案；可以从 AC 提交中挑选（B） | status（AC/WA/TLE/…）、cpu_time、memory；**accuracy = 通过的测试数，只限 AIZU** [核] | **没有**；只有题面样例 I/O（derived/、problem_descriptions/）[核] | A：多次提交、时间、状态、AIZU 通过测试数；B：每题通过率、用户的尝试序列 | 隐藏测试内容、权重、rubric、课堂结构（非课堂数据） | **可再分发的第二数据源** |
| **DeepMind CodeContests**（Li 等，Science 2022，AlphaCode） | HF deepmind/code_contests 卡片 [核] | **CC BY 4.0**；部分来源为 MIT（Description2Code）和 Apache-2.0（CodeNet）[核] | 不需要 | 可以 | 约 1.3 万题 [摘]；HF size 类别 10K–100K [核] | **没有** | **没有** | 正确与错误的人类解答 | 正确解答 | — | **private_tests 与 generated_tests** [核] | A：真实竞赛题的公开、私有和生成测试 | 学生维度全部要 C/D | 隐藏测试结构的参照 |
| **OULAD**（Kuzilek, Hlosta, Zdrahal，Sci. Data 4:170171，2017） | UCI 349，doi:10.24432/C5KK69 [核] | **CC BY 4.0** [核：UCI 页] | 不需要 | 可以（须署名） | zip 44.6 MB（本地 46,748,244 B）[核] | id_student（匿名整数）[核] | 相对日期（天）[核] | 无 | 无 | score（0–100）[核] | 不适用 | A：**disability、gender、age_band、imd_band、region、highest_education**（学生敏感属性）、评测分数、**assessments.weight（真实评分权重）**、VLE 点击；B：经验联合分布 | 编程相关一切 | **本地可立即用（敏感属性侧）** |
| **Eedi Kaggle 2024（本地）**“Mining Misconceptions in Mathematics” | Kaggle 竞赛页（需登录，未读到）| **未核实**（Kaggle 竞赛规则） | Kaggle 账号并接受竞赛规则（未核实） | 未核实 | 本地 4 个文件，约 0.9 MB [核] | **无学生记录** [核] | 无 | 无 | CorrectAnswer [核] | — | — | A：真实题目、干扰项、误解标签（教师资产型） | 学生维度全部 | 只作“教师资产”样例，许可确认前不发布派生数据 |
| **Eedi NeurIPS 2020 Education Challenge**（Wang 等，arXiv 2007.12061） | eedi.com 项目页（本轮 404）；检索摘要 [摘] | **CC BY-NC-ND 4.0** [摘] | 不需要（未核实） | 只能原样再分发，不能发布改编版，不能商用 | 2000 万条以上作答 [核：摘要] | UserId [未核实] | DateAnswered [未核实] | 不适用 | CorrectAnswer [未核实] | IsCorrect [未核实] | 不适用 | A：作答、学生元数据（Gender、DateOfBirth、PremiumPupil，**未核实**） | 编程相关一切 | 低（非编程；ND 条款） |
| **ASSISTments**（2009–10 skill builder 等；FoundationalASSIST） | E-TRIALS 条款页 [核]；HF 卡片 [核] | 自定义条款：不得商用、不得去匿名化、须引用、不得共享 [核]；FoundationalASSIST：**CC BY-NC 4.0**，手动审批 [核] | 需要同意条款或申请 | **不能** | 1M–10M 行（HF）[核] | 有（匿名）[摘] | 有 [摘] | 不适用 | — | correct [摘] | 不适用 | A：数学作答日志 | 编程相关一切 | 低 |
| **Dublin City University**（Azcona & Smeaton 2020） | figshare 12610958 v1 [核] | **license 字段为空** → 未核实 [核] | 不需要 | 未核实 | programming_data.json 348,080,882 B；grades_data.json 411,983 B [核] | 有学生 ID，**另含 IP 地址** [核：描述] | 有 [摘] | 有 | 未核实 | 有：测试结果连同输入和输出 [核：描述] | 没有隐藏标记（未核实） | A：591,707 次 Python 提交、666 名学生、5 门课、3 学年、测试结果、考试成绩 [核] | 权重、rubric | 中低：许可不明，且含 IP |
| **NUS Refactory**（Hu 等，ASE 2019） | github.com/githubhuyang/refactory [核] | 仓库 **LGPL-3.0** [核]；README 没有单独的数据许可 | 不需要 | 可以（按 LGPL，数据是否适用**未核实**） | 仓库约 1.1 MB（API）；data.zip 大小未核实 | **没有**（文件名 sub_xxx，含义未核实）[核] | 没有 [核] | 有（2442 份正确、1783 份错误）[核] | **reference.py** [核] | 正确/错误二分 [核] | ans/ 测试，没有隐藏标记 [核] | A：代码、参考解、I/O 测试 | 学生序列、时间、隐藏划分、权重 | 小规模验证 |
| **IITK Prutor / ITSP**（Yi 等，FSE 2017） | github.com/jyi/ITSP [核] | **MIT** [核] | 不需要 | 可以 | 仓库约 19 MB（API）| 未核实 | 未核实 | 661 个 C 程序 [摘] | 讲师代码 [摘] | 有 Test 目录 [摘] | 未核实 | A：代码、测试 | 同上 | 低 |
| **FalconCode**（de Freitas 等，SIGCSE TS 2023:938–944） | HF koutch/falcon_code [核] | **未核实**（HF 卡片没有 license 字段）[核] | **手动审批** [核]；论文称“免费、按申请” [摘] | 未核实 | HF 标注 1M–10M 行 [核]；150 万以上程序、2000 名以上学生、5 个学期 [摘] | 未核实 | 未核实 | 有 [摘] | 未核实 | run results [摘] | 未核实 | 待获批后核实 | — | 可以并行申请 |
| **CS1 Keystroke 2021**（Edwards 等，Utah State） | Dataverse doi:10.7910/DVN/BVOF7S，v7（2025-01-23）[核] | **CC0 1.0** [核]；附加要求：不得尝试重识别 [核] | 部分文件受限（“Contact john.edwards@usu.edu”）；keystrokes、runs、students、readme **未受限** [核] | 可以 | runs1/runs2 共约 2.4 GB；keystrokes 194 MB；students.csv 3,364 B [核] | 有 | 有 | 击键重建 | 没有 | 运行输出，**没有测试** [核] | 没有 | A：击键、运行、学生表（字段未核实） | 测试、权重、rubric | 低中 |
| **Codeforces API** | API 文档 [摘] | 没有数据许可 [摘] | 不需要 | 未核实 | — | handle（公开假名，不算匿名） | 有 | 有 | — | passedTestCount、verdict | 系统测试不公开 | — | — | 低 |
| **Blackbox** | 官网 [核：v20] | — | — | — | — | — | — | — | — | — | — | — | — | **不可用**（访问已于 2026-08 撤销） |
| **Menagerie**（Messer 等，SIGCSE TS 2025） | doi:10.1145/3641555.3705129 | 未核实 | 未核实 | 未核实 | 667 份作业，其中 273 份带人工评分 [摘] | — | — | 有 | — | 人工分数 | — | rubric 结构的参考 | — | 只参考 rubric 结构（若可获取） |

---

## 3. 本地可用数据清单（只读，`inventory_local.py` → `inventory_local.json`）

原始数据目录：`/Users/MBP/Exp/CogniGuard/data/raw/`（在仓库外）。

### 3.1 OULAD（`data/raw/oulad/`）
- `oulad.zip` 的 sha256 为 `f2ed1902616c1fe8d2824d872c0b7d2d72be435bf0124d077044fe4be2c6d3e4`。
- 许可：CC BY 4.0 [核：UCI]。引用：Kuzilek, Hlosta & Zdrahal (2017), *Scientific Data* 4:170171；UCI doi:10.24432/C5KK69。

| 文件 | 行数 | 列 |
|---|---|---|
| studentInfo.csv | 32,593（不同 id_student 28,785）| code_module, code_presentation, id_student, gender, region, highest_education, imd_band, age_band, num_of_prev_attempts, studied_credits, disability, final_result |
| studentAssessment.csv | 173,912（score 缺失 173；is_banked=1 的 1,909）| id_assessment, id_student, date_submitted, is_banked, score |
| assessments.csv | 206（TMA 106、CMA 76、Exam 24）| code_module, code_presentation, id_assessment, assessment_type, date, **weight** |
| studentRegistration.csv | 32,593 | code_module, code_presentation, id_student, date_registration, date_unregistration |
| studentVle.csv | 10,655,280 | code_module, code_presentation, id_student, id_site, date, sum_click |
| vle.csv | 6,364 | id_site, code_module, code_presentation, activity_type, week_from, week_to |
| courses.csv | 22 | code_module, code_presentation, module_presentation_length |

敏感属性分布（按注册记录计）：
- disability：N 29,429，Y 3,164。
- gender：M 17,875，F 14,718。
- age_band：0-35 有 22,944，35-55 有 9,433，55<= 有 216。
- imd_band 缺失 1,111。

### 3.2 Eedi Kaggle 2024（`data/raw/eedi/`）
- `train.csv`：1,869 道题，163 个 SubjectId，757 个 ConstructId，4,370 个已标注误解的干扰项。
- `misconception_mapping.csv`：2,587 条误解。
- `test.csv`：3 行。`sample_submission.csv`：9 行。
- **没有学生级记录。** 许可**未核实**，见 §0-2。项目以前的记录表明，曾有一份副本来自 Kaggle 数据的 GitHub 镜像（`capd_e10_20261124/PREREG_E10.md`），所以来源链也需要用户确认。

### 3.3 与 EduJoint 无关但在同一目录的数据
- `enronqa/`：真实的 Enron 邮件，加上合成的问答。
- `ragenv_data/Enron`、`ragenv_data/HealthCareMagic`：HealthCareMagic 是真实在线问诊文本，许可**未核实**。
- `sumleaks*`、`xa3/`（其他论文的代码与数据）。
- 这些可以作为企业或医疗迁移的本地参照，见 §7，但许可需要分别确认。

### 3.4 本地**没有**的
CodeWorkout/CSEDM、CodeNet、CodeContests、Dublin、Refactory、FalconCode、Keystroke 都不在本地。TIKTOC 的两个小 CSV 只为计数临时读入会话的 scratchpad，没有放进项目目录。

---

## 4. EduJoint 各要素的来源类别映射

| EduJoint 要素 | 能用的真实来源（A） | 派生（B） | 必须构造（C/D/F） |
|---|---|---|---|
| 题面、学生代码、多次提交、时间戳 | CodeWorkout（DataShop）；CodeNet | 尝试序列、首次 AC 时间 | — |
| 测试用例内容（输入、期望输出） | TIKTOC 305 个测试（只限本地）；CodeContests 公开和私有测试；Refactory ans/ | — | 若要公开发布测试内容，需要改用 CodeContests，或自编测试（C） |
| **可见/隐藏划分** | **CodeWorkout `hidden` 标记（98/305）**；CodeContests public 与 private 的划分 | 每题的隐藏测试比例 | 在 CodeNet 上的划分（C）；“失败时显示隐藏输入”这类策略（C/F） |
| **测试权重** | CodeWorkout 有平台机制，但真实值全为 1；OULAD 有评测级权重（非编程） | — | **非等权测试权重一律是 C** |
| 评分规则、rubric | 没有可用的公开编程数据（Menagerie 未核实） | — | **C** |
| 排名或排序规则 | 没有 | — | **C** |
| 学生的逐测试通过情况 | — | **B**：用 TIKTOC 测试在本地重跑 CodeWorkout 提交（TIKTOC 已经验证均值等于原 Score） | — |
| 班级统计（通过人数等） | — | B | — |
| 学生个人敏感属性（残障、年龄段、IMD 等） | **OULAD**（另一批学生） | 经验联合分布（只在 OULAD 内部） | 与编程表现的任何联合都是 C（独立假设），**不得称为真实联合** |
| 编程课学生的敏感属性 | Keystroke 2021 的 students.csv（成绩、ACT、GPA、专业，v20 笔记 [核]），没有测试 | B：只在该数据内部 | 与 CodeWorkout 的联合是 C |
| 学生、助教、攻击者的请求序列 | — | — | **D** |
| 辅导或评测智能体的回答 | — | — | **E**（真实 LLM 运行）；离线模型中为确定性信道（C） |
| 组合推断、选择效应反例 | — | — | **F** |

---

## 5. 推荐方案

### 5.1 主数据：CodeWorkout（CSEDM 第 2 届）加 TIKTOC 的 305 个真实测试
- **理由：**
  - 它是唯一同时具备“真实 CS1 课堂、匿名学生、多次提交、时间戳、代码、真实部署测试、**真实隐藏标记**”的组合。
  - 平台源码证明了“隐藏测试不显示内容”和“按测试权重计分”这两条真实规则。
- **用法：**
  - 只在本地使用。
  - 发布处理脚本和 B 类聚合统计，例如每测试通过率、每题的隐藏比例。
  - 不发布逐学生记录、代码和测试内容。
- **论文表述：**
  - “隐藏/可见划分取自 CodeWorkout 测试表（经 TIKTOC 公开）。”
  - “测试权重在所用题目上均为 1；实验中的非等权权重为构造规则（C）。”

### 5.2 可再分发的第二数据源：CodeNet（AIZU 子集）
- **可以提供：** 匿名 user_id、Unix 时间戳、多次提交、判题状态，以及 accuracy（通过的测试数）。
- **建议获取方式：** 先只取 `doc/problem_descriptions.tar.gz`（3.5 MB，可直接从 GitHub 获取）。全量 7.8 GB 是否下载由用户决定；本轮没有下载。
- **隐藏测试：** CodeNet 没有隐藏测试，划分属于 C。也可以参照 CodeContests（CC BY 4.0）的 public 与 private 结构，或者直接用 CodeContests 的私有测试作为可公开的“隐藏测试资产”。注意，那些是竞赛题，不是课堂题。
- **许可：** 按 CDLA-Permissive-2.0 发布派生数据时须附许可文本；同时注明许可的依据，见 §0-5。

### 5.3 本地可立即使用
- **OULAD（CC BY 4.0）。** 作为“学生敏感属性”子模型的真实经验分布（沿用 v21 的 SENS 族）。`assessments.weight` 可以作为“真实评分权重存在且非等权”的旁证，但它是模块级评测权重，不是编程测试权重。
- **Eedi Kaggle。** 许可确认前只在本地作为“教师题目和误解资产”使用，不发布任何派生数据。

### 5.4 补充与鲁棒性（可选）
- Refactory（LGPL-3.0 仓库）：有参考解和 I/O 测试，适合在小规模上检查“参考答案泄露”。
- CodeContests：隐藏测试结构。
- Dublin：只有在许可确认、并处理掉 IP 字段之后才考虑。
- FalconCode：申请获批后再评估。

### 5.5 明确不做的事
- 不用 TIKTOC 的 data zip 代替从 DataShop 下载。
- 不把 OULAD 学生与 CodeWorkout 学生配对。
- 不把 C 类权重或 rubric 写成平台规则。
- 不使用 Blackbox。

---

## 6. 需要用户本人完成的步骤（本轮都没有代办，也没有接受任何条款）

1. **DataShop（必需，主数据）**
   - 打开 https://pslcdatashop.web.cmu.edu/ 。点 Login，用机构账号、Google 或 DataShop 自有账号注册并登录。
   - 阅读条款 https://pslcdatashop.web.cmu.edu/Terms ，并由您本人决定是否接受。要点：只限研究、不得去匿名化、不得再分发；合作者须各自注册。
   - 打开 https://pslcdatashop.web.cmu.edu/DatasetInfo?datasetId=3458 （CodeWorkout data Spring 2019），在 Files 页下载。
   - 在项目 “Virginia Tech CodeWorkout” 中找到 Fall 2019 数据集。它的 datasetId 本轮**未核实**。
   - 在 Citation 页记下 “Preferred Citation for Secondary Analysis” 的原文。
   - 把数据放在仓库外，例如 `data/raw/codeworkout/`，记录 sha256 和下载日期。
2. **CSEDM 挑战页（可选，核对字段）**：https://sites.google.com/ncsu.edu/csedm-dc-2021/dataset 需要登录 Google（NCSU 站点）。请核对 MainTable、early、late、subject 的列名以及学生数（检索摘要显示为 329 和 490）。
3. **TIKTOC 测试（只限本地）**：从 https://github.com/umass-ml4ed/tiktoc 的 `test-case-query-results/` 取两个 CSV 到仓库外目录，然后运行 `python3 -I tiktoc_test_stats.py <tests.csv> <prompt_concept_summary.csv>` 核对计数。仓库没有许可证；如果需要在论文附录或数据包中公开任何测试内容，请先写信征得作者（Duan、Lan 等）的书面同意。
4. **CodeNet（可选）**：无需注册。如果决定下载全量（约 7.8 GB），地址见 README。建议先只取 `doc/problem_descriptions.tar.gz`。如果需要一份官方的许可确认，可以在 IBM/Project_CodeNet 仓库提 issue 询问数据许可；是否提由您决定。
5. **Eedi Kaggle 许可确认**：登录 Kaggle，打开 https://www.kaggle.com/competitions/eedi-mining-misconceptions-in-mathematics/rules ，查看 “Competition Data” 的使用和再分发条款。同时确认本地副本是否来自官方 Kaggle 下载，参见 `PREREG_E10.md` 中关于 GitHub 镜像的记录。
6. **FalconCode（可选，并行）**：在 https://huggingface.co/datasets/koutch/falcon_code 点 “Request access”（需要 HF 账号），或者按论文联系作者。是否申请、是否接受条件由您决定。
7. **ASSISTments（不推荐）**：如果确实需要，按 https://www.etrialstestbed.org/data-sets 的说明发邮件到 etrials@assistments.org，或者在 HF FoundationalASSIST 页面申请。
8. **Keystroke 2021 的受限文件（可选）**：联系 john.edwards@usu.edu。主要 CSV 不受限，可以直接获取（CC0）。

---

## 7. 企业与医疗迁移的公开数据依据候选（只核查说明页）

### 7.1 企业（员工绩效隐私）

| 候选 | 真实性 | 许可 | 敏感或绩效字段 | 说明 |
|---|---|---|---|---|
| **IBM HR Analytics Employee Attrition & Performance**（Kaggle pavansubhasht；IEEE DataPort doi:10.21227/2m1g-6v47） | **合成**：“fictional data set created by IBM data scientists”[核：OpenML、R 文档] | **未核实**：各镜像说法不一，OpenML 镜像称 ODbL 加 DbCL [摘] | Age、Gender、MaritalStatus、PerformanceRating、MonthlyIncome、Attrition 等（1470 行）[摘] | 只能作为“构造的企业场景”（C）使用，**不能称为真实员工数据** |
| **HRDataset_v14**（Huebner & Patalano，Kaggle rhuebner/human-resources-data-set） | **合成**（虚构公司，为研究生课程而作）[摘] | **未核实** | 311 人 × 36 列，含 PerformanceScore、种族、婚姻、薪酬 [摘] | 同上 |
| **San Francisco Employee Compensation**（DataSF 88g8-5mnd） | **真实**（市政府员工的薪酬和福利，财年 2013 起）[核] | **ODC PDDL 1.0** [核：Socrata API] | employee_identifier（匿名 ID）、job、department、union、salaries、overtime、benefits [核] | 真实、可再分发；**没有绩效评分**，薪酬可以作为“员工敏感属性”的真实依据 |
| （备选）**OPM Federal Workforce Data**（data.opm.gov，接替 FedScope） | 真实（联邦雇员 EHRI 数据）[摘] | 美国联邦政府作品，一般属于公有领域（**未核实**）；小单元（≤ 10）会被抑制 [摘] | 有公开绩效评分数据的说法 [摘]，字段**未核实** | 可以留作后续核查 |
| （本地）Enron 邮件（`enronqa/`、`ragenv_data/Enron`） | 真实邮件 | 未核实（本地副本的许可） | 员工通信 | 已在其他实验中使用 |

### 7.2 医疗（患者敏感属性）

| 候选 | 真实性 | 许可 | 敏感字段 | 说明 |
|---|---|---|---|---|
| **Diabetes 130-US Hospitals 1999–2008**（UCI 296，doi:10.24432/C5230J；Strack 等 2014） | **真实**（去标识化的住院记录）| **CC BY 4.0** [核] | race、gender、age、诊断、用药、再入院；101,766 次就诊，有 patient_nbr [核] | 首选：真实、开放、可再分发 |
| **MIMIC-IV Clinical Database Demo v2.2**（PhysioNet，doi:10.13026/dp1f-ex47） | **真实**（100 名患者）[核] | **ODbL 1.0**，开放访问 [核] | 人口学属性、诊断、检验 | 规模小；全量 MIMIC-IV 需要 PhysioNet 资质认证并签署 DUA（需要用户本人申请） |
| **Synthea**（synthetichealth/synthea） | **合成**患者生成器 | 代码为 **Apache-2.0** [核]；生成数据的许可**未核实** | 完整的合成 EHR | 只能作为 C 类构造数据 |
| （本地）HealthCareMagic（`ragenv_data/`） | 真实在线问诊文本 [摘] | 未核实 | 症状描述 | 已在 RAG 实验中使用 |

**迁移时的约束：** 合成数据（IBM HR、HRDataset、Synthea）只能写作“构造场景”。真实数据（SF Compensation、Diabetes 130、MIMIC demo）各自只驱动自己的子模型，不与教育数据拼接。

---

## 8. 未能核实的事项

- CSEDM 2021 挑战页的 MainTable 精确列名、Fall 2019 的 DataShop datasetId 和文件大小（需要登录）。
- CodeWorkout 测试表的 hidden 标记在 2019 年学期内是否与 2024 年导出一致；`coding_prompt_id` 是否等于 `ProblemID`（305 的计数吻合是间接支持）。
- TIKTOC 的 data zip 内容（没有打开）。
- CodeNet 的官方当前数据许可页（DAX 已停用）；压缩包中是否另有 LICENSE 文件（只读了开头 1 MB）。
- Eedi Kaggle 2024 的竞赛数据条款；Eedi NeurIPS 2020 的字段（官方页 404，PDF 没能解析）。
- Dublin 的许可；Refactory 数据是否适用 LGPL、文件名是否对应学生；ITSP 的字段。
- FalconCode 的许可、字段和测试结果（gated）。
- Menagerie 的获取方式和许可。
- IBM HR 和 HRDataset 的 Kaggle 许可；OPM 绩效数据的字段；HealthCareMagic 与 Enron 本地副本的许可。
- OULAD.names 中 32953 与 CSV 中 32593 不一致的原因。

---

## 9. 来源链接（本轮读取）

- DataShop 条款：https://pslcdatashop.web.cmu.edu/Terms ；数据集 3458：https://pslcdatashop.web.cmu.edu/DatasetInfo?datasetId=3458
- CSEDM 2021：https://sites.google.com/ncsu.edu/csedm-dc-2021/dataset （需要登录）
- TIKTOC：https://github.com/umass-ml4ed/tiktoc （commit 8d5b874）；论文 https://arxiv.org/abs/2410.10829
- CodeWorkout 源码：https://github.com/web-cat/code-workout/blob/627128feef2c8380ce415c1665034f1997f6cf48/app/models/test_case.rb
- CodeNet：https://github.com/IBM/Project_CodeNet ；LF 新闻稿 https://www.linuxfoundation.org/press/press-release/enabling-easier-collaboration-on-open-data-for-ai-and-ml-with-cdla-permissive-2-0 ；CDLA-P-2.0 https://spdx.org/licenses/CDLA-Permissive-2.0.html
- CodeContests：https://huggingface.co/datasets/deepmind/code_contests
- OULAD：https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset
- ASSISTments：https://www.etrialstestbed.org/resources/terms-of-use 、https://www.etrialstestbed.org/data-sets 、https://huggingface.co/datasets/ASSISTments/FoundationalASSIST
- Dublin：https://doi.org/10.6084/m9.figshare.12610958.v1
- Refactory：https://github.com/githubhuyang/refactory ；ITSP：https://github.com/jyi/ITSP
- FalconCode：https://huggingface.co/datasets/koutch/falcon_code
- Keystroke 2021：https://doi.org/10.7910/DVN/BVOF7S
- Eedi 2020：https://arxiv.org/abs/2007.12061
- SF Employee Compensation：https://data.sfgov.org/d/88g8-5mnd
- Diabetes 130-US：https://archive.ics.uci.edu/dataset/296
- MIMIC-IV demo：https://physionet.org/content/mimic-iv-demo/2.2/
- Synthea：https://github.com/synthetichealth/synthea
