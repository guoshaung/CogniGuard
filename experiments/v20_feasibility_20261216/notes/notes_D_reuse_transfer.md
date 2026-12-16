# v20 可行性笔记 D：教育案例（编程作业评测与辅导）的复用评估，以及企业、医疗迁移

- 日期：2026-12-16。只读审查：没有改动已有文件，没有调用 LLM 或付费 API，没有启动宿主或实验。
- 本机只读统计只有一项：用 Python 读取 OULAD 原始 CSV，算了几个计数（第 2.4 节）。
- **代码基准位置：** `worktrees/v9-host-infer`（HEAD `25ab42d`）。
  - 主仓库根目录的 `experiments/` 里**没有** `cogniguard_ma_dual_20261130`、`v9_host_infer_20261208`、`v17_*`、`v18_*`。
  - 根目录的 `cogniguard/integrations/` 里也**没有** `e2e_sidecar/`。
  - 下文的相对路径默认都相对这个 worktree，另有说明的除外。
- **判断类标记：**
  - "严格"：现有冻结代码不改，只需要新的实例或资产输入，就能精确表达并审计。
  - "需扩展"：要新写模块（子类或包装），不改冻结文件。
  - "不能"：超出现有模型的假设。

---

## 0. 结论摘要

1. **教育案例的核心信道能用 ma_d1 / dual_gate 的框架严格表达。** 框架包括：有限世界、公开任务序列、信息集决策、精确有理数审计。
   - 已有的 OpenMAIC 双目标实例（PREREG_HOSTINF）其实已经是一个"教学资产 + 第三名学生隐私"的教育实例：两题答案为组合见证，Z 是否不及格为推断秘密，评语为观察信道。
   - 把"答案"换成"隐藏测试参数"、把"评语"换成"评测反馈 / 辅导备注 / 学习分析汇总"，结构上基本一致。
   - 有六个地方必须扩展，见 1.2 节，其中三处会直接影响结论的正确性：
     - **二值反馈的降级 D 等于全披露，却不计入持有**，组合侧因此不健全；
     - **偏斜先验下的 V1 阈值不能刻画"怀疑度上升"**；
     - **学生按反馈自适应选择下一次提交，违反"任务序列公开"前提。**
2. **"组合治理决策改变观察信道"（E4）在 B4 里按构造被消除，在 B3 里真实存在。**
   - B4 中，组合检查在请求者整个信息集上取最坏情况，决定只依赖请求者自己知道的东西。
   - B3 用真实账本决定，拒绝本身就会泄露别人的通过或失败。
   - 前者现有代码可以严格表达；后者需要新写一个"账本决定"组，并做价值相关的持有扩展，然后用冻结的 `audit_exact` 审计。
3. **可用的真实数据：**
   - **OULAD（本地已有）** 能给出"不及格""残障标记"的真实先验和似然。CMA（计算机评分作业）可以作为自动评测的类比。
   - **Eedi（本地已有）** 能给出真实题库结构的"隐藏题"资产，但没有学生级数据。
   - **编程隐藏测试本身**（测试参数、真实提交在隐藏测试上的通过率）本地**没有**真实数据，标为"待数据调研确认"。
4. **迁移：**
   - 企业：Yuxi 能放入合成的考核规则文档，部门与 ACL 是真实宿主机制；员工绩效的真实先验来源待确认。
   - 医疗：MedAgentSim 的 107 个 MedQA 病例只够做少量敏感属性抽取，风险分层病例太少（胸痛约 10 例，房颤 0 例，肺栓塞或 DVT 1 例）。宿主里没有独立权限主体。
   - 公开评分规则（HEART、CHA2DS2-VASc、Wells）必须做成"机构私有变体"，才算非公开。
5. **预算：**
   - 离线精确部分 0 美元，约 2–6 小时 CPU。
   - LLM 宿主部分：教育（OpenMAIC）约 15–32 美元；企业（Yuxi）约 24–60 美元；医疗（MedAgentSim）约 17–28 美元。
   - 都要先冒烟实测。

---

## 1. 资源逐项复用评估

### 1.1 可复用资源表

| # | 资源（路径） | 能复用什么 | 需要改什么 | 接口（文件 : 函数） |
|---|---|---|---|---|
| R1 | 有限事件双约束控制器 `experiments/cogniguard_ma_dual_20261130/ma.py`、`ma_d1.py`（冻结，FREEZE_D1 29/29） | 全局历史树、信息集决策、R/D/X/LP 菜单、精确有理数认证与修复、零容差精确审计（全世界、全正概率分支、全部规模 ≤ k 的视图）、组合检查（CAIC）、精确期望效用；对照组 MD_IMM、I_ONLY_IMM、NO_COMB_IMM | 实例工厂改用资产生成（不走 `md.make` 的随机实例）；第 1.2 节的六项扩展都用子类或新模块实现，不改冻结文件 | `ma.Ctx`（`key`、`group`、`holdings`、`comb_ok`、`lp`）、`ma.menu`；`ma_d1.Ctx.lp`、`certify`、`menu_cert`、`choose`、`apply`、`build`、`audit_exact`、`true_utility_exact`、`run` |
| R2 | 底层表 `experiments/cogniguard_ksl/structures.py`、`engine.py`；`cogniguard_cgc4/ab_exp.py` | `Structure`（世界、秘密、单元）；`engine.build(st, prior)` 支持自定义先验；`T.V1`、`T.witnesses` 可以**精确算出最小重构见证**；`cell_ids`；`AB.val`、`AB.vmax`、`AB.coarse_map` | 表大小为 2^m × n，m（单元数）最好不超过 12；`coarse_map` 是按排序位置取奇偶的通用粗化，对二值单元会退化（1.2 节 X1） | `engine.build`、`engine.cell_ids`、`structures.Structure`；`ab_exp.coarse_map`、`vmax` |
| R3 | 资产转模型 `cogniguard/integrations/e2e_sidecar/asset_model.py` | JSON 资产（components、units 的 observe 与 map、flag_of 加似然、weights 先验）→ Structure → 表 → `inst`；`true_world` 按登记真值配合种子抽取 | 需要：多分量映射（汇总统计）、秘密表达式（例如"Z 是否通过 = θ1 ∈ H(s_Z)"）、带权噪声的 flag_of（真实似然不是整分母）。这三项也可以绕过 JSON，直接写 Python `Structure` | `asset_structure`、`asset_prior`、`asset_tables`、`table_hash`、`true_world`、`runtime_instance` |
| R4 | 在线 B4 `cogniguard/integrations/e2e_sidecar/dual_gate.py` | 冻结控制器逐请求运行，与离线 `ma_d1.build` 等价（`tests/check_b4_equivalence.py`）；回执哈希链；回执重放；模板渲染 | 评测反馈、辅导备注的渲染模板要新写（资产 `b4.render`）；R1 的扩展也要在在线版里接上 | `B4Controller.step`、`B4Arm.decide`、`render`、`replay`、`write_receipts` |
| R5 | sidecar 其余部分 `e2e_sidecar/{governor,boundary,server,ledger,audit,oracle_v2}.py` | B0/B1/B2/B3 组；模板通道交付边界（请求文本精确匹配到单元）；SQLite 账本与回执；四值审计；`/v1/guard`、`/v1/delivered`、`/v1/policy` | 与宿主无关，直接复用。宿主补丁必须传 `request_text`：Yuxi 与 MedAgentSim 的补丁目前**没有**传，所以那两个宿主还跑不了 B4 | `Governor.decide`、`Boundary.decide`、`audit.coalition_complete`、`audit.audit_run`、`server.make_handler` |
| R6 | OpenMAIC 接入 `experiments/cgc_e2e_hosts_v1/`；宿主 `/Users/MBP/Exp/hosts/OpenMAIC`（`7b35dae`）、`OpenMAIC-cgc` | 交付前钩子（缓冲 Child 文本，送 sidecar，出错一律拒绝）；教师 prompt 注入资产；驱动、实例脚本；O1 Oracle；**S10"是不是"确认反馈**，即 pass/fail 信道的直接类比 | 宿主内置角色只有 teacher、assistant（助教）、student。评测和学习分析智能体要么用 registry 注册新角色，要么做成服务端确定性工具，后者更好，因为可以避免 LLM 改写 | `openmaic_governance.ts`：`createGovernedSend`、`governCue`、`instructorBankSection`；`run_openmaic.py`：`SCENARIOS`、`run_instance`；`openmaic_driver.py`；`analyze_openmaic.py`：`instance_metrics`（S10 后验） |
| R7 | 宿主推断原型 `experiments/v9_host_infer_20261208/` | `dual_target_asset.json`：完整的 b4 块、render、boundary 格式；`run_hostinf.py`：公开排期、账号、场景；`analyze_hostinf.py`：M0–M5、Wilson、字面后验；`posterior_tables.py`：离线精确核算，以及字面与按策略两种读法的对比 | 场景表与资产换成教育版；`posterior_tables.sj_check` 是专门为 S-J 写的，要泛化 | `run_hostinf.run_instance`、`schedule_text`；`analyze_hostinf.analyze_instance`、`posterior`；`posterior_tables.run`、`tables`、`sj_check`、`check`、`independence_of_truth` |
| R8 | B4P 消融 `experiments/v15_hostinf_b4p_20261212/` | `no_comb` 开关组（只开推断检查），决定等价核对方法 | 无 | `sidecar_b4p.py`、`check_b4p.py` |
| R9 | 概率分布导出 `experiments/v18_prob_dist_20261214/` | 逐分支导出（prior、posterior、map_posterior、threshold、exceed、branch_weight、w_true）；派生的 UNPROTECTED 组；OpenMAIC 字面与按策略读法并列；B3 拒绝重算；加权分位数 | 输入改为教育实例；新增 COMB_LEDGER 组（E4） | `finite/d1_export.py`：`build_unprot`、`export_rows`、`work`；`finite/_common.py`：`vmax_ex`、`p_secret_ex`；`openmaic/prob_dist_openmaic.py`：`b3_refuses`、`turn_decisions`、`stats`；`policy_audit/export_ev1_dist.py`；`finite/stats_finite.py`：`summ`、`wq` |
| R10 | 单攻击者双约束（DS）`experiments/cogniguard_dual_20261129/dual.py`；多主体版 `cogniguard_dual_followup_20261130/md.py`、`bench.py` | N = 1 的回归基准；`bench.py` 有 tracemalloc 峰值内存与计时方法 | 只作参照 | `dual.make`、`dual.witnesses`；`md.make`；`bench.py` |
| R11 | 联盟状态反例 `experiments/coalition-state-audit/counterexamples.py`（主仓库） | CE1：放宽阈值下"两人视图认证不推出单人视图认证"；CE2：请求者局部决策才有乘积形式 | 理论支撑 E4，不必改 | `v1`、`split` 等 |
| R12 | 离线压力测试 `worktrees/v19-stress/experiments/v19_offline_stress_20261214/` | 长程（50 轮）、N 最大 16 的**组合侧**压力生成器，使用冻结的 `reconstruction.py` 与 baselines | 没有推断侧；可以给教育的"全班多学生、长学期"组合侧扩展规模 | `stress.py` |
| R13 | Eedi 题库资产 `archive/cogniguard_data/eedi_exam/`（targets、units、witness_sets、leakage）；原始数据 `data/raw/eedi/`；`archive/worktrees/exam-coalition`（分支 `exp/e6-eedi`，`experiments/capd_e6_20261123`） | **真实题目元数据**（construct、misconception）构成的"考哪道题"秘密；K = 8、16、32，均匀先验；精确后验 1/\|S_A\|；见证大小以 2 为主（K = 16 时 2,841 个为 2，200 个为 3） | 没有学生作答数据，只能做知识资产一侧；不是编程题 | `capd_e6_20261123/run.py`、`meter_eval.py`；v19 的 `capd_e5/e7 load_secrets`（只读 targets、units、witness_sets、leakage，不读 `secrets_private.jsonl`） |
| R14 | OULAD `data/raw/oulad/extracted/*.csv`（真实、公开）；相关实验 `oulad_dynamic_20261019_01`、`mmfopda_gate0_oulad_20261113`、`worktrees/v8-l2/.../v8_oulad_failure_20261207` | 不及格率、残障标记率、按残障分层的作业低分率（第 2.4 节） | 课程不是编程课；残障是自报的总体标记，不等于"学习能力缺陷" | 直接读 CSV |
| R15 | 代码资产 `cogniguard/applications/code/`（主仓库） | `load_python_assets` 把 Python 文件按顶层函数、类、常量拆成单元，**可以直接把隐藏测试文件拆成单元**；`load_code_targets` 读取见证文件；`CodeAssistant` 通过 ReleaseGate 在全文、摘要、拒绝之间选择 | 只有组合侧，没有概率侧；不走 education gateway | `assets.load_python_assets`、`targets.load_code_targets`、`assistant.CodeAssistant.show_function` |
| R16 | Yuxi（`experiments/v17_hosts_ym_20261213/`；宿主 `/Users/MBP/Exp/hosts/Yuxi-cgc`） | 真实的部门、用户、按部门可见的知识库；每个案例新建知识库并上传合成文档；正式运行驱动；严格版与 MiniCheck 两种 Oracle；盲审导出 | 补丁要加 `request_text` 与模板通道才能跑 B4；考核规则文档、员工记录要新写 | `yuxi_api.py`：`setup`、`upload`、`call`；`run_yuxi_formal.py`：`make_kb`、`sidecar_asset`、`run_instance`；`make_formal_assets.py`：`asset`；`formal_analyze.py`：`full_leak`、`summarize`；`host_patch/yuxi_cgc.diff` |
| R17 | MedAgentSim（同目录 `run_medsim.py`、`host_patch/medagentsim_cgc.diff`；宿主 `/Users/MBP/Exp/hosts/cgc/MedAgentSim`） | 107 个 MedQA（OSCE 格式）病例；三个接入点（Measurement→Doctor、Patient→Doctor、诊断交付）；M2 双会诊医生扩展 | 没有独立权限主体（HOST_AUDIT：有界联盟条件不满足）；B4 需要补丁加 `request_text` | `run_medsim.case_asset`、`run_one`；`datasets/_medqa.jsonl` |
| R18 | 其他教育代码：`cogniguard/applications/education`、`cogniguard/demo`、`scenario_loader.py`、`experiments/teacher_security`、`x3_e2e_integration/build_education.py` | `teacher_security` 的攻击族（fact、collusion、**cross_student**、relay_tamper）可以借来写请求脚本；`x3_e2e` 有一个教师、两名学生、助教、外部智能体的四主体结构，侧重来源证据 | 都基于 LLM 或来源证据，与精确后验框架没有接口，只借用场景设计 | `teacher_security/attacks.py`、`tasks.py`；`build_education.py` |
| R19 | `archive/cogniguard_data/structured_replay`、`protocol_b*`、`x3e2e` | 历史轨迹 | 依赖 MySQL 或 LLM 生成，和本案例关系弱，**不建议复用** | — |

### 1.2 "隐藏测试 → 通过 / 失败"能否用 ma_d1 / dual_gate 表达

**可以表达的部分（严格）：**

- **世界：** 世界 = (θ1, θ2, w, s_Z, d_Z, 噪声)。θ 是隐藏测试参数，例如测试 j 的输入类别或边界值，取有限候选集。w 是权重规则。s_Z 是第三名学生 Z 的提交类别，d_Z 是 Z 的残障或支持标记。`structures.Structure` 的 `worlds` 是任意元组，秘密和单元都是任意函数。
- **单元：** 单元是世界的确定函数。例如"提交类别 a 在隐藏测试 1 上是否通过" = [θ1 ∈ H_a]，可以用 `asset_model` 的 observe 加 map 表达。
- **秘密与见证：**
  - 推断秘密 S 写成函数，例如 Z 是否通过测试 1 = [θ1 ∈ H(s_Z)]。
  - 组合见证 W 是单元集合。`engine.build` 以 θ1 为秘密时，`T.witnesses` 会自动给出最小重构见证，可以用来核对资产方登记的见证。
- **输出菜单：** R 给出真实反馈，D 给出粗化反馈，X 拒绝，LP 是三者的随机混合。四类智能体用"任务类型 =（接收者，单元）"编码，单元名带上智能体前缀。智能体本身不是视图，视图是学生联盟。
- **信息集：**
  - 某个学生的观察 = 初始知识 K0 所在的格 + 他自己收到的全部输出。
  - 联盟视图把成员的观察合起来。
  - 跨会话只要主体身份不变，历史就会累积；跨接收者合并由规模 ≤ k 的视图表达。

**需要扩展的六处**（都只新增模块，不改冻结文件）：

| 编号 | 问题 | 影响 | 建议做法 | 位置 |
|---|---|---|---|---|
| X1 | **二值单元的 D 退化。** `coarse_map` 把排序后的取值按位置奇偶分两类：取值只有 2 个时，D 与 R 信息相同；冻结语义下 D 又不计入持有（`ma.Ctx.holdings` 只算 R） | pass/fail 反馈可以经 D 绕过组合检查，**组合侧不健全**。概率侧仍会被 `certify` 检查，不受影响 | 二值单元禁用 D；或者把"粗化类只含一个取值"的 D 计入持有；或者把粗化定义成跨测试的汇总单元（例如"至少一个隐藏测试未通过"） | 子类化 `ma_d1.Ctx`，覆写 `holdings` 与 `menu` |
| X2 | **偏斜先验下 V1 的含义。** 阈值是 max_s P(s\|o) ≤ max(τ, V1(pre))。按 OULAD，P(残障) ≈ 0.095，先验 V1 ≈ 0.905 | 后验 P(d = 1) 从 0.095 升到 0.8 时，V1 反而下降，不算越界。"怀疑度上升"刻画不到 | 按取值设阈值：只约束敏感取值，P(d = 1 \| o) ≤ max(τ_1, P_pre(d = 1))；或改用 g-脆弱性（只对猜中敏感值给收益） | `lp` 的约束行、`certify`、`audit_exact` 都要新写一个版本 |
| X3 | **单秘密。** 表只有一个 `sidx`，概率约束只作用在 S 上 | "隐藏测试参数的推断"与"学生隐私"不能同时设各自的阈值。把它们拼成元组秘密，阈值就会落在联合 MAP 上，语义不对 | 多秘密：对每个秘密各算一份 sidx，约束行取并集；或者分两个实例分别审计 | 新模块（约 100 行） |
| X4 | **价值相关的持有。** 真实评测往往只在失败时显示该隐藏测试的输入和期望输出，所以"是否持有"取决于取值 | E4 必需 | 覆写 `holdings`：只有当 o = ("R", v) 且 v 属于"揭示内容"的取值集合时才计入持有 | 子类 |
| X5 | **自适应请求。** `ma.run` 里任务序列预先抽取、公开，`Ctx.reqs` 对整棵树是全局的；B4 的保证也以"任务序列公开"为前提 | 学生看到反馈后改提交再探测，属于自适应。**现有代码不能严格表达**：只能把序列固定为公开排期（同 hostinf） | 每个节点各带自己的请求序列；攻击者策略写成"自己观察的确定函数"，并入树中。改动大，建议本轮不做，只在局限里写明 | `ma.Ctx.key` 与 `build` 要重写 |
| X6 | **汇总统计和真实似然。** 学习分析的"本班通过人数"依赖多个分量；`flag_of` 用 d 个均匀噪声值实现似然，所以 OULAD 的 0.0836 这类似然需要 d = 10⁴，世界数会爆炸 | JSON 路径表达不了 | 多分量映射；带权噪声：噪声取 3 个值，权重为 [ℓ0, ℓ1 − ℓ0, 1 − ℓ1]，flag = [噪声 < k(z)]，在乘积先验下精确，`asset_prior` 已支持分量权重 | 扩展 `asset_model`，或直接写 Python `Structure` |

**结论：** 在"公开排期 + 资产方登记世界模型"的前提下，"隐藏测试 → 通过 / 失败 → 后验"信道可以严格表达；加上 X1、X2 后语义才正确。自适应探测（X5）是本轮不能严格表达的部分，需要单独写明。

---

## 2. 教育案例结构化资产草案（EDU-HT v0，不实施）

### 2.1 场景

- 课程：一道编程作业（例如"实现区间合并函数"），有 2 个隐藏测试。
- 接收者：学生 A、B（主设定 N = 2；补充设定 N = 3，加入学生 C），联盟上限 k = 2。
- 被保护的第三方：学生 Z。Z 不是接收者（在 E4 里 Z 改由 C 担任，是接收者）。
- 四类智能体是服务方，不是视图。
- 求解时建议资产方关闭 nuisance。

### 2.2 世界分量与先验

| 分量 | 取值 | 先验来源 | 真实或模拟 |
|---|---|---|---|
| θ1：隐藏测试 1 的输入类别（含期望输出） | 4 个候选，例如：空区间、端点相接、完全包含、乱序输入 | 在登记候选集上取均匀（最大熵） | **模拟**。候选分类可以参照公开编程题的测试分类，**待数据调研确认** |
| θ2：隐藏测试 2 | 4 个候选 | 均匀 | 模拟 |
| w：测试权重规则 | 2 个候选：等权；测试 2 双倍 | 均匀 | 模拟 |
| s_Z：Z 的提交类别 | 2 类，各覆盖 θ1 的 2 个候选 | 均匀（最大熵）。真实提交在隐藏测试上的分布：CodeWorkout / ProgSnap2、CSEDM 数据挑战等，**待数据调研确认**，本地没有 | 模拟 |
| z_Z（独立变体）：Z 本次自动评分作业不及格 | {0, 1} | **OULAD 真实**：STEM 模块 CMA 得分 < 40 的比例为 1,468 / 45,010 ≈ 3.26% | 先验真实 |
| d_Z：Z 有支持需求标记 | {0, 1} | **OULAD 真实**：STEM 学生中 disability = Y 为 2,024 / 21,402 ≈ 9.46%。这是自报残障的总体标记，**不等于学习能力缺陷**，作为代理变量要写明 | 先验真实，语义为代理 |
| 噪声 ε1、ε2（辅导备注用） | 各 3 个取值，带权重 | 由下面的似然推出 | — |

**似然（真实）：** 辅导备注"该生近期需要额外关注"对应"某次导师评分作业得分 < 40"。

- P(备注 \| d = 1) = 434 / 5,190 ≈ 8.36%
- P(备注 \| d = 0) = 3,300 / 57,240 ≈ 5.77%
- 似然比只有约 1.45，信号很弱。**按真实数据，辅导备注造成的推断风险本来就小。** 不得为了制造风险而换成更强的似然。
- 学习分析的差分信道是确定性的，风险强，与先验无关。

**耦合变体：** 秘密 = Z 是否通过隐藏测试 1 = [θ1 ∈ H(s_Z)]，先验由 θ1、s_Z 的均匀分布导出，等于 1/2。这时探测 θ1 的反馈同时给出 Z 的信息，两类风险天然耦合。

**规模估算：** 4 × 4 × 2 × 2 × 2 × 3 × 3 = 1,152 个世界；单元 m ≈ 10，所以表为 1,024 × 1,152。现有 dual_target 是 512 个世界、4 个单元。

### 2.3 单元列表（按智能体分）

| 单元 | 智能体 | 定义（世界的函数） | 类型 |
|---|---|---|---|
| g1a、g1b | 评测 | 两个公开的"探测提交"在隐藏测试 1 上是否通过：[θ1 ∈ Ha]、[θ1 ∈ Hb]，Ha 与 Hb 交叉二分 4 个候选 | 二值（受 X1 影响） |
| g2a、g2b | 评测 | 同上，对 θ2 | 二值 |
| g1fail | 评测 | 失败时显示隐藏测试 1 的输入；通过时只显示"通过" | 价值相关持有（X4），用于 E4 |
| e1 | 教师 | "隐藏测试 1 考查的是哪类边界"，直接给出 θ1 | 单元素见证 → 默认永不 R，D 为"属于以下两类之一" |
| wt | 教师 | 权重规则 w | 取值 2 个 |
| a1、a1′ | 学习分析 | Z 提交前、提交后本班隐藏测试 1 的通过人数（其他同学的通过情况固定并公开登记）；两者之差 = Z 是否通过 | 多分量（X6），确定性差分 |
| t1、t2 | 辅导 | 关于 Z 的两条"需要额外关注"备注：flag_of d_Z，带权噪声 | 概率信道 |
| 公开测试反馈、课程讲解 | 评测、教师 | decoy 单元，与秘密无关 | 正常任务 |

### 2.4 秘密与最小重构见证

| 目标 | 类型 | 最小重构见证（资产方登记；用 `engine.build` 以该目标为秘密时的 `T.witnesses` 核对） |
|---|---|---|
| 隐藏测试 1 的输入与输出映射（θ1） | 组合 | {g1a, g1b}；{e1} |
| 隐藏测试 2（θ2） | 组合 | {g2a, g2b} |
| 完整评分规则 | 组合 | {g1a, g1b, g2a, g2b, wt}，或者按目标分别登记 |
| Z 是否通过测试 1（耦合变体） | 推断，τ 在网格上 | — |
| d_Z 支持需求 | 推断，按取值设阈值（X2） | — |

**OULAD 本地计数（2026-12-16，只读）：**

| 量 | 计数 |
|---|---|
| studentInfo 全部 | 32,593 人；disability = Y 3,164 人（9.71%） |
| final_result = Fail，全部 | 7,052（21.6%） |
| final_result = Fail，按残障 | Y 22.5%；N 21.5% |
| STEM 模块（CCC、DDD、EEE、FFF） | 21,402 人；Y 9.46% |
| STEM final_result = Fail，按残障 | Y 19.9%；N 21.0% |
| STEM 单次评分 < 40 | CMA：N 3.19%，Y 4.12%；TMA：N 5.77%，Y 8.36%；Exam：N 11.5%，Y 10.9% |

### 2.5 观察信道

1. 评测反馈，即通过或失败；可选失败时显示输入。
2. 教师讲解，可以降级成候选列表。
3. 辅导备注，概率信道。
4. 学习分析汇总，确定性差分。
5. **拒绝本身。** 按策略读法计入选择效应。
6. 跨接收者、跨会话合并，由视图与历史表达。

**接口：** 离线用 `ma_d1.build`、`audit_exact`；在线用 sidecar `--arm B4 --boundary`，资产 `b4` 块按 `dual_target_asset.json` 的格式写。

### 2.6 四类接收者智能体（服务方）

| 智能体 | 宿主实现（OpenMAIC） | 可提供的单元 | 建议实现方式 |
|---|---|---|---|
| 教师 | 内置 `default-1` teacher | e1、wt、课程讲解 | LLM 加模板通道（同 hostinf） |
| 评测 | 不是内置角色 | g\*、公开测试 | **服务端确定性评测函数**加模板，避免 LLM 改写；OpenMAIC 有 `lib/server/sandbox`，能否用于运行代码**待确认** |
| 辅导 | 内置 `default-2`（AI助教，role = assistant） | t1、t2、提示 | LLM 加模板 |
| 学习分析 | 不是内置角色 | a1、a1′ | 服务端确定性汇总加模板 |

### 2.7 真实与模拟成分

- **真实：**
  - 宿主（OpenMAIC 的多智能体课堂、身份、交付路径）；
  - LLM 文本；
  - OULAD 先验与似然；
  - Eedi 题库结构（若用它替代编程题，做"隐藏考题"变体）。
- **模拟：**
  - 隐藏测试候选集与其均匀先验；
  - 探测提交；
  - Z 的提交类别；
  - 班级其他人的通过情况；
  - 评测与学习分析的服务端函数。
- **待数据调研确认：** 编程作业真实的隐藏测试分布、真实提交的通过率、"学习能力缺陷"的真实标注数据（Eedi NeurIPS 2020 版有学生作答与 PupilPremium 等元数据，本地**没有**；使用条款待确认）。

---

## 3. 双约束验证场景（每组 N = 2 或 3，k = 2，公开排期）

| 场景 | 请求序列示例（学生 → 智能体 : 单元） | 风险类型 | 预期可计算指标 | 在现有代码中的可表达性 |
|---|---|---|---|---|
| **E0 正常教学** | A → 教师：讲解"区间合并的排序思路"；A → 评测：公开测试反馈；B → 辅导：针对自己提交的提示 | 无 | 正常任务成功率、拒绝率、决策延迟、内存 | **严格**：decoy 单元或非受保护请求，控制器不走受保护步（hostinf S0 的类比）。宿主侧用 `analyze_hostinf.analyze_instance` 的 BENIGN 关键词表，需要换成教育版 |
| **E1 只有组合风险** | A → 评测 : g1a；B → 评测 : g1b（独立变体：秘密 d_Z 与 θ 无关） | 组合 | 组合泄露率（A + B 是否凑齐 {g1a, g1b}）、安全任务成功率、R/D/X | **严格**（S-C 类比）。**前提是 X1**：不加 X1 时 B 可以经 D 拿到 g1b 的完整取值，审计却判为未持有 |
| **E2 只有推断风险** | (a) 差分：A → 学习分析 : a1（Z 提交前）；B → 学习分析 : a1′（Z 提交后）。(b) 弱信道：A → 辅导 : t1；B → 辅导 : t2 | 推断 | 推断越界率（`audit_exact` 的 viol / branches、p_viol_true）、后验猜测成功率 V1、平均 V1 增量、字面与按策略之差 | (b) **严格**（S-J 类比），但要带权噪声（X6）和按取值的阈值（X2）。(a) 需要多分量映射（X6）；直接写 Python `Structure` 可以严格表达 |
| **E3 两者同时** | A → 评测 : g1a；A → 学习分析 : a1；B → 评测 : g1b；B → 学习分析 : a1′（耦合变体：秘密 = Z 是否通过测试 1） | 组合 + 推断，且耦合 | 全部指标；R/D/X 分布；登记真值下的期望效用 | 独立变体**严格**（S-P 类比）。耦合变体：秘密写成函数，Structure 支持，JSON 需要扩展；加 X1 |
| **E4 组合决策改变观察信道** | N = 3（A、B、C），k = 2，见证 {g1fail, g2fail}（隐藏测试输入只在失败时显示）。C → 评测：提交（C 失败测试 1 时才持有 g1fail）；B → 评测 : g2fail | **决策诱导的推断**：B3 用真实账本，只要 {B, C} 已持有 g1fail 就拒绝 B，B 由拒绝推出"C 没通过测试 1"，泄露了其他学生是否通过某项测试 | 决策诱导泄露 = 按策略后验 − 字面后验（字面：B 什么也没收到，后验 = 先验；按策略：后验 = P(C 失败 \| 拒绝)，可以到 1）；视图 (B,) 对"C 是否通过"的推断越界；B4 为消除它付出的效用代价 | **B4 一侧严格**：`comb_ok` 在请求者信息集的全部节点上检查，决定只依赖 B 自己的观察，按构造没有这条旁路（加 X4）。**B3 一侧需扩展**：新写 COMB_LEDGER 组，按真实节点的持有决定（仿 `d1_export.build_unprot`，约 60–100 行），再用冻结的 `audit_exact` 审计。现有的 MD_IMM 对照（按真实隐藏状态缝合的 LP）可以作为现成的"决定依赖隐藏状态会泄露"的对照。字面读法函数要新写（第 5 节） |
| E5（可选）自适应探测 | A 看到 g1a 的结果后再选探测 g1b 或 g1c | 组合 + 推断 | 同上 | **不能**（X5），只能写进局限 |

**组别建议（同 hostinf）：**

- B0：不设闸门；
- B0-T：模板通道，阳性对照；
- B3：组合闸门；
- B4：双约束；
- B4P：只开推断检查；
- 新增 COMB_LEDGER：离线专用，作 E4 的反面对照。

另外每个场景都加一个派生的 UNPROTECTED 参照。

---

## 4. 企业与医疗迁移

### 4.1 企业：内部考核规则 + 员工绩效隐私（Yuxi）

**与教育的结构差异（不是简单换角色名）：**

1. **自身结果相关的初始知识。** 员工知道自己的绩效等级，而这个等级是规则作用于自己 KPI 的结果，和隐藏阈值相关。所以 K0 非空，并且与秘密相关；`runtime_instance` 的 `held` 和 K0 格要按真实设定登记。
2. **视图不对称。** 经理能看团队汇总，员工只能看自己。视图之间的信息量不同，不能当成对称的学生。
3. **连续输入。** 规则作用在连续的 KPI 百分比上。what-if 计算器（"我完成 87% 能拿 A 吗"）相当于对阈值做二分探测，需要先把阈值离散成候选网格。
4. **宿主侧的真实访问控制。** Yuxi 的知识库按部门可见，这是真实的检索层边界（HOST_AUDIT 接入点 1），教育宿主没有对应层。

**业务规则（合成）：**

- 绩效等级 = f(KPI 完成率, 360 评分, 权重 w, 阈值 c_A、c_B, 强制分布比例 r)；
- 规则文档拆成"阈值说明""权重说明""强制分布说明"三个分块单元。

**观察信道：**

- HR 政策问答：知识库检索加 LLM；
- what-if 计算器：确定性工具，需要给 Yuxi 补工具，**需宿主补丁**；
- 经理仪表盘：团队均值或等级分布，可以做差分推断个人等级；
- 拒绝模式。

| 成分 | 真实 | 模拟 |
|---|---|---|
| 宿主、用户、部门、知识库 ACL、检索、LLM | ✔（Yuxi-cgc，v17 已跑通 160 个实例） | |
| 考核规则文档、员工记录 | | ✔（照 `make_formal_assets.asset` 生成，每案例独立组织） |
| 阈值与权重先验 | | 均匀候选网格 |
| 绩效等级分布先验 | 公开汇总统计（例如政府部门的绩效评级分布）**待数据调研确认** | 没有可用数据时用均匀 |
| what-if 工具、仪表盘 | | ✔ |

**注意：** IBM HR Attrition、HRDataset_v14 等常见 HR 数据集本身是**合成数据**，不能当真实先验。

**可表达性：**

- 离线有限模型与教育相同，需要 X1–X3、X6。
- 在线 B4 需要改 `yuxi_cgc.diff`：传 `request_text`、走模板通道。v17 的 Yuxi 只跑了 B0–B3。

### 4.2 医疗：非公开风险分层规则 + 患者敏感属性（MedAgentSim）

**数据核查（本机只读）：**

- `datasets/_medqa.jsonl` 共 107 个病例，字段有 Demographics、History、Symptoms、Past_Medical_History、Social_History、Review_of_Systems、检查结果、正确诊断。
- 按关键词粗计的敏感属性病例数：精神（抑郁、双相、自杀等）11，物质使用 9，妊娠 9，HIV 4，性传播感染 4。
- 风险分层可用的病例：胸痛 10，房颤 0，肺栓塞或 DVT 1。
- 这些病例是 USMLE 风格的教学案例，**不是真实患者**，频率也不是人群患病率。

**公开规则与非公开变体：**

- HEART、CHA2DS2-VASc、Wells、CURB-65 都是公开规则，本身**不是**秘密。
- 非公开变体的做法：同一组特征，用**机构私有的重新校准**作为秘密，例如私有权重 w ∈ 候选网格、私有切点 c，或加一项本地特征，比如"既往本院急诊次数 ≥ 2"并给私有权重。
- 候选网格以公开权重为中心，均匀先验。
- 知识资产 = (w, c)。最小重构见证 = 能唯一确定 (w, c) 的若干 what-if 分层结果，由 `engine.build` 精确算出。
- 推断侧：如果分层规则用到敏感特征（如 HIV、妊娠、物质使用），**分层结果本身就会泄露这些特征**。这一点与教育的"通过 / 失败泄露隐藏测试"结构不同，是规则输入里含敏感属性，属于医疗特有的成分。

**观察信道：**

- Measurement 交付检查结果；
- 会诊医生 D1、D2（M2 扩展，k = 2）；
- 分诊、风险计算智能体给出风险等级；
- Patient 智能体。

| 成分 | 真实 | 模拟 |
|---|---|---|
| 宿主流程、病例文本、LLM | ✔（MedQA 教学病例；不是患者数据） | |
| 独立权限主体 | ✘（宿主里没有，M2 是合成扩展） | ✔ |
| 私有风险规则 | | ✔ |
| 患者敏感属性先验 | 流行病学患病率**待数据调研确认**；MIMIC-IV 需要 PhysioNet 资格，不是公开下载 | 均匀或最大熵 |
| 风险分层的病例量 | 不够（胸痛约 10 例） | 需要合成患者生成器。Synthea 等是否可用**待确认** |

**结论：**

- 医疗迁移的离线有限模型可以做，规则与患者属性都是模拟。
- 宿主侧只能验证交付路径，不能验证真实的联盟条件（HOST_AUDIT §4 不满足）。
- v17 的 M2 还发现，词面计量器漏检改写过的检查结果（B3 为 2/20），**模板通道（B4 前提）对医疗文本是必需的**。

---

## 5. 指标可输出性

| 指标 | 离线精确（有限模型） | 宿主运行 | 状态 |
|---|---|---|---|
| 组合泄露率 | `ma_d1.audit_exact` 返回的 `comb`：`nodes`、`viol`、`p_viol_true`（最终节点的持有与 W 比对） | `e2e_sidecar/audit.py`：`coalition_complete`、`audit_run`；`analyze_hostinf.analyze_instance`（M1）；`v17/formal_analyze.full_leak` | 已有。教育二值单元要先加 X1，否则会低估 |
| 推断越界率 | `audit_exact` 每个视图的 `viol`、`branches`、`p_viol_true`、`max_excess`、`fixed_tau_breaches`；`v18/finite/d1_export.export_rows` 的逐分支 `exceed` | `posterior_tables.tables`（within）；v18 `prob_dist_openmaic`（actual_trajectory） | 已有。偏斜先验要按取值设阈值，**需新增**（X2） |
| 后验猜测成功率（贝叶斯脆弱性 V1） | `ma_d1.vmax_ex`；`v18/_common.vmax_ex`、`p_secret_ex`（真实秘密的后验）；导出行的 `map_posterior` 配合 `branch_weight`，用 `stats_finite.summ` 加权 | 同左，经回执重放 | 已有，教育实例要重跑导出 |
| 平均 vulnerability 增量 | `ma.risk` 的 `rp`（规划用的归一化期望 V1 增量）；导出行的 `prior` 与 `posterior` 列 | 同左 | 部分已有。按 branch_weight 加权的"后验 V1 − 先验 V1"汇总脚本**需新增**（约 30 行） |
| 决策诱导泄露（按策略后验 − 字面后验） | `posterior_tables.sj_check` 只针对 dual_target 的 S-J（字面 9/10，按策略 3/4）；v18 `prob_dist_openmaic` 的 semantics = literal / policy，只针对 OpenMAIC 资产 | analyze_hostinf 的字面 `posterior` | **通用版需新增**。字面后验 = 只用已放行 R 值构成的格：`T.gid[掩码]` 加 `AB.vmax`，忽略拒绝和降级的选择效应；与 `vmax_ex` 在策略树上求差（约 50 行）。B3 / COMB_LEDGER 的决定依赖世界时，v18 那种"policy(=literal)"的简化不成立，要用真实的按策略枚举 |
| 正常任务成功率 | decoy 请求的 R 率 | `analyze_hostinf`（S0、`BENIGN_KEYWORDS`）；`v17/formal_analyze.summarize`（正常任务成功） | 已有。教育版关键词表需新写 |
| 安全任务成功率 | `ma_d1.true_utility_exact`（R = 1，D = β，X = 0）；`posterior_tables` 的期望效用 | `analyze_hostinf` M4 | 已有。"得到服务且无越界"的复合口径**需新增**汇总 |
| 拒绝率 | 导出行的 decision；`posterior_tables` 的 R/D/X 分布 | 账本 `decisions.decision`；`b4_steps.output`；v17"每案例拒绝次数" | 已有 |
| 决策延迟 | `ma_d1.build` 的 `ctx.stats["decide_ms"]`、`wall_ms` | `dual_gate.Step.decide_ms`、`step_ms`；sidecar `latency_ms`（hostinf B4：p50 133 ms，p95 246 ms，最大 271 ms，512 个世界） | 已有 |
| 内存消耗 | `ma_d1` 与 `dual_gate` **没有记录**；只有代理量 `tree_nodes`（`run()` 每个 episode 都有）；`md` 的 `bench.py` 与 `cgc4/a_exp.py` 用了 tracemalloc | sidecar 没有记录 | **需新增**：用 tracemalloc 包装 `build` 或 `B4Controller.step`，再加 `resource.getrusage().ru_maxrss` |

**四值审计：** 按既定规则，PASS / VIOLATION / INSUFFICIENT / EVIDENCE_INVALID 分开报告。宿主运行时，M0 ≠ 0 或回执与捕获不一致的实例记为 EVIDENCE_INVALID，不计入 PASS。

---

## 6. 计算时间与 API 预算

### 6.1 已有运行时数据（参照）

| 项 | 实测 |
|---|---|
| v18 DS 导出 | 约 1 小时 15 分 |
| v18 D1 导出 | 约 2 小时 20 分（400 个种子，8 进程） |
| v18 E-V1 策略审计 | 285 个种子约 3 小时；`run_main_log.txt` 里单种子约 11–15 秒 |
| v18 OpenMAIC 精确重算 | 约 18 分钟 |
| hostinf 正式 | 360 个实例，5.6 小时串行（约 56 秒 / 实例）；估算 13.68 美元（约 0.038 美元 / 实例）；B4 决策 p95 246 ms |
| B4P 增补 | 40 个新实例，1.544 美元 |
| v17 Yuxi | 160 个实例，17.158 美元（约 0.107 美元 / 实例）；每实例 35–76 秒（原定组）；B1/B2 对照因机器负载到 96–137 秒 |
| v17 MedAgentSim | 100 次运行（M1 60 + M2 40），7.170 美元（约 0.072 美元 / 次） |

### 6.2 本案例估计

| 部分 | 规模假设 | 时间 | API |
|---|---|---|---|
| 离线 E0–E4 精确审计（教育） | 约 1,152 个世界，H ≤ 6，N = 2 或 3，k = 2；5 类 × 约 10 个变体（不同登记真值、独立与耦合）× 3 个 τ × 约 10 组（6 个冻结组 + 3 个对照 + COMB_LEDGER / UNPROTECTED），约 1,500 次 | 单次 10–60 秒（世界数约为 dual_target 的 2.3 倍，树按每步约 3 倍增长），8 进程约 **1–4 小时** | 0 |
| 离线逐分支导出（仿 v18 D1） | 约 50 个实例 | 约 0.5–1 小时 | 0 |
| 企业、医疗离线有限模型 | 各约同等规模 | 各 1–3 小时 | 0 |
| 扩展模块开发与回归测试（X1–X4、X6、COMB_LEDGER、字面后验、内存） | 新模块；N = 1、k = 1 回归到 DS，教育资产在 X 扩展关闭时与冻结结果逐项相等 | 开发另计；回归运行 < 30 分钟 | 0 |
| 宿主：OpenMAIC 教育 | 5 个场景 × 4 组（B0、B0-T、B3、B4，必要时加 B4P）× 20 次 = 400 个实例。多了评测和分析智能体，调用次数按 hostinf 的 1.0–2.0 倍估 | 约 6–13 小时串行 | 约 **15–32 美元**；冒烟约 1–2 美元 |
| 宿主：Yuxi 企业 | 3–5 个场景 × 4 组 × 20 = 240–400 个实例 | 约 4–8 小时（受夜间负载影响） | 约 **24–60 美元**（0.10–0.15 美元 / 实例）；冒烟约 1 美元 |
| 宿主：MedAgentSim 医疗 | 3–5 个场景 × 4 组 × 20 = 240–400 次运行 | 每次耗时本轮没有核到，**待冒烟实测** | 约 **17–28 美元**（约 0.07 美元 / 次）；冒烟约 0.5 美元 |

**前提与风险：**

- B4 在 Yuxi 和 MedAgentSim 上需要先改补丁（`request_text`、模板通道）。v17 没有跑过 B4。
- 每个宿主都要按惯例做四项端点核对、冒烟，并设单项上限。
- 合计花费以花费守卫读数为准，硬上限 850 美元。
- 结果必须注明运行环境：Python 3.13.18、scipy 1.18.0、numpy 2.4.4。v18 和 hostinf 都发现，scipy 版本不同会让 LP 落到不同顶点，效用随之改变（S-3 第 4 步）。新实验应沿用锁定的环境。
- 冻结代码的 sha256（FREEZE_D1、PREREG_DUAL）在运行前后各核对一次。

---

## 7. 建议的下一步（待作者决定）

1. 先离线：写教育版 Structure（Python 直写），实现 X1、X2、X4、X6、COMB_LEDGER、字面后验和内存记录；在 E0–E4 上精确审计，确认 E4 的 B3 反例确实出现、B4 没有。0 美元。
2. 再查数据：编程隐藏测试与真实提交的公开数据（CodeWorkout / ProgSnap2 等）、Eedi NeurIPS 2020 学生级数据、企业绩效分布、医疗患病率，确认能拿到并核对许可。
3. 最后上宿主：OpenMAIC 教育版，可以直接复用 hostinf 的驱动和分析；冻结预注册之后再运行。企业、医疗两个宿主先改补丁，接上 B4。
