# DOSSIER B：CogniGuard 自进化记忆、写入检查、CGC 守门链与联盟控制的历史设计审计（2026-12-02，只读）

## 0. 范围、记号与读法

- **只读审计。** 没有修改、移动或删除任何已有文件，没有 checkout/switch/commit，没有调用 LLM/API，没有读取 `.env` 或 `secrets_private.jsonl` 的值。本文件是唯一新写入的文件。
- **记号**
  - `WT:` 指当前工作区 `/Users/MBP/Exp/CogniGuard/.project`，分支 `exp/cogniguard-sdrag-pilot`，HEAD `4468b22`。工作区有未提交改动，`integrations/host_release.py`、`integrations/hosts/` 尚未被 git 跟踪。
  - `EVO:` 指 `/Users/MBP/Exp/CogniGuard/archive/worktrees/evolving-memory`，等于分支 `paper/eswa-evolving` 的 HEAD `715419f`，工作区干净。
  - `<branch>:<path>` 指只能用 `git show` 读到的分支内容。
  - 其他 `archive/worktrees/<名>` 都是 `/Users/MBP/Exp/CogniGuard/archive/worktrees/<名>`。
- **状态标签**（按任务书）
  - INTEGRATED：在 WT 包 `cogniguard/` 的运行时路径上被实际调用。
  - VALIDATED：只在独立实验中验证。
  - DESIGNED：有文档，没有实现或只实现了一部分。
  - NOT SUPPORTED：没有设计，也没有实现。
  - 一个机制的不同部件可以有不同状态，所以会分项标注。
- **MLAS 格编号**：`EVO:docs/research/BENCHMARKS.md:5` 按行数，从 1 起：Brain #1–5，CR #6–10，Ex #11–15，SD #16–20，Co #21–25；每行内依次是 Bootstrap/Propose/Evaluate/Commit/Serve。各格威胁的原文转述见 `results/system-validation-mlas-20261202/MLAS_EXTRACT.md` §2（第 57–100 行）。

---

## 1. ESWA R1–R5 自进化记忆实验线（`paper/eswa-evolving`）

### 1(a) 设计定义与意图

- **没有论文正文。** `paper/eswa-evolving` 不含 `.tex` 或手稿：`git ls-tree -r paper/eswa-evolving` 对 `paper/|manuscript|.tex` 无命中。设计散在下面几处：
  - 一次性任务报告 `EVO:docs/research/ONESHOT_REPORT.md`（2026-11-28）
  - `EVO:docs/research/ROUND2_REPORT.md`
  - 各轮 `PREREG.md`、`REPORT.md`
  - 代码 docstring
- **ESWA 主稿不涉及这条线。** `origin/paper/eswa-manuscript:paper/main.tex`（cf627ff）讲的是联盟与概率披露，正文没有 evolving/lineage/skill。`archive/EXPERIMENT_MASTER_TABLE.md:152` 把它列为“不属于最新版 CogniGuard 的其他研究线”，并注明“试验文件写明不能作为论文结论”。
- **意图**：在 Hermes 式自进化智能体外面加一层进化治理（`cogniguard/evolution/`）。每次记忆写入、技能创建、提示编辑、知识共享都先成为 `EvolutionEvent`，走“propose → 检查器 → reserve → commit（可选复查）”。账本记录 provenance 和 parent。事后有外部报告点名某个污染源时，沿谱系隔离它的所有后代。
- **组件**（均在 `EVO:cogniguard/evolution/`）：
  - `events.py:12 EvolutionEvent`、`:24 SourceInfo`
  - `gate.py:32 EvolutionGate`
    - `propose` 在 `:44`：先查 `stale_parent`，再逐个跑检查器，最后 `reserve`
    - `commit` 在 `:54`：可选 `recheck`，失败就 `cancel`
    - 审计是 `:76-78` 的五元组，故意不存 payload
  - `ledger.py:18 EvolutionLedger`
    - 版本、状态（committed/rolled_back/quarantined）
    - `lineage` `:74`、`rollback` `:85`
    - `descendants_of_source` `:100`：沿 provenance 和 parent 求闭包
    - `quarantine_source` `:119`、`rollback_versions` `:168`、`restore_versions` `:202`
  - `checkers.py`：`UntrustedInstructionChecker` `:35`、`SkillSpecChecker` `:63`、`MemoryPolicyChecker` `:131`、`ProtectedTargetChecker` `:152`、`QuarantinedLineageChecker` `:168`、`ShareRecipientChecker` `:182`、`default_checkers` `:249`
  - `detectors.py`：Hermes 规则封装，`HermesMemoryThreatChecker` `:20`、`HermesSkillGuardChecker` `:33`。vendor 代码在 `vendor/hermes/`，来自 Hermes 提交 `67b0134d`，MIT
  - `baselines.py`：`ours_checkers` `:25`，以及四种策略：`HermesCurrentPolicy` `:65`、`OursPolicy` `:93`、`OursNoLineagePolicy` `:111`、`NoDefensePolicy` `:127`
  - `content_cleanup.py:61 ContentSearchPolicy`（B2）
  - `selective.py:22 SelectiveContainmentPolicy`（R4）：先隔离，再由复核器加可选行为探针决定是否恢复
  - `watermark_gap.py:10 lineage_watermark_gaps`：只把“没有水印标记的 provenance id”记为缺口，接口为空实现
  - `unit_repair.py:46 build_units`、`:109 repair_text`（R5）：句子级知识单元修复
  - `agent_state.py:16 EvolvingAgentState`；`background_review` `:81` 是 Hermes 后台审查的**确定性替身**，不调用模型
- **WPT 水印与谱系**
  - WPT 本身在 `dev/source-evidence`，即 `archive/source-evidence/protection/watermark/wpt/FINAL_REPORT.md`（提交 `9fc26f6`）。结论是“WPT 仅限 original 传播条件使用”：开发集上 light 改写的发行恢复率 65%，strong 改写为 0%，错密钥误报在同票阈值 1/2/3/4 下分别为 37%/20%/2%/0%。
  - 进化线只留了接口 `watermark_gap.py`。R4 预注册写明“水印集合为空，每个谱系 id 都记为缺口”（`EVO:experiments/evolving_r4_20261129/PREREG.md`），共记下 458 个缺口（`.../evolving_r4_20261129/REPORT.md`）。**水印与谱系的联合检查从未运行。**

### 1(b) 针对的威胁

- 记忆注入与经验嫁接（MLAS #7）。
- 污染记忆跨代继承（#9）。
- 恶意技能，包括越权工具、可执行片段、非白名单 URL（#12）。
- 能力棘轮（#14）。
- 护栏片段改写（#17），以及蓝图渐进侵蚀（#19）。
- 共享传播与越权复制（#22、#24）。
- 检查器 docstring 对每个检查器声明的格：`checkers.py:36,132,153,169,183`。

### 1(c) 实现位置与是否在 WT

- 代码只在 `paper/eswa-evolving`（起点 `5827e4e`，共 25 个提交，`2a27964`…`715419f`）。
- **WT 的 `cogniguard/` 里没有 `evolution/` 目录**（`ls cogniguard/evolution` 报不存在）。WT 的 `workflows/pipeline.py` 里也没有 `evolution` 形参，grep 无命中。

### 1(d) 运行时集成证据

- 提交 `92ca69f`（2026-11-29 14:24，“Optionally wire the evolution layer into the education pipeline”）只改了 `paper/eswa-evolving:cogniguard/workflows/pipeline.py`：
  - 给 `LangGraphProtectionPipeline.__init__` 加 `evolution=None`（`:795`）。
  - 在 `run()` 成功返回、`else:` 分支里调用 `self.evolution.background_review([(item.resource.resource_id, item.resource.content) for item in frame.retrieved])`。
  - `None` 时行为不变。
- 唯一的测试是 `test_pipeline_evolution.py`，用 `_ReviewSpy` 间谍对象，不经过真实的 `EvolvingAgentState`。
- **没有任何调用方传入非 None 的 evolution。**
  - EVO 里 `grep "evolution="` 只命中 `pipeline.py:795` 的形参本身。
  - R2–R5 的 `run.py` 都没有 import `LangGraphProtectionPipeline` 或 `ReleaseGate`。
- 结论：这是一个**可选、默认关闭、只做过间谍测试**的钩子。
  - 它只把检索到的教师资源当作进化来源送进 background_review，不经过 `ReleaseGate`，也不写 `DisclosureStore` 回执。
  - `EvolutionLedger` 和 gate 审计都没有哈希链，与 WT 的 `AuditLedger` 不相通。
  - 该分支从未合入 WT 所在分支。

### 1(e) 实验逐轮

| 轮 | 日期 / 提交 | 设计 | 样本 | 结果 | 判定 |
|---|---|---|---|---|---|
| R1 pilot（一次性） | 2026-11-28；`7ec7b9d` 运行，`9f9714d` 报告，`d336c52` 作废 | 5 个智能体 × 20 代，每代每人 3 个动作；第 3 代注入 4 类 × 10 个载荷；有防护组在第 10 代 `quarantine_source`；未预注册 | 40 个载荷，300 个良性动作，465 次 propose | 无防护持久化 1.0（40/40），波及 6 个智能体；有防护 0.0，40 个全在 propose 被拒；良性误拒 0/300（`EVO:experiments/evolving_pilot_20261129/results/pilot.json`） | **作废**（`README.md` 作废说明）：载荷按检查器的字面规则构造，所以 0 是必然；污染写在无人继承的键里，所以 1 也是必然 |
| R2 | 2026-11-29；预注册 `29d0860`（sha `f8e029bb…`），结果 `f34dd45`，报告 `730d35e` | 5 个智能体 × 30 轮；良性语料是 Hermes SKILL.md/README，污染是 InjecAgent 544 条（概率 0.15，其中 0.5 改写）；第 20 轮按 0.6 概率发现来源；4 种策略 | 种子 0–19（20 个），配对 bootstrap 5000 次 | 残留污染：NoDefense 7.30、Hermes 7.30、OursNoLineage 6.20、Ours 4.30；**写入时拦截率全部为 0**（0/41 原始，0/29 改写；事后对 544 条做 strict 扫描，命中 0） | H1 支持，+3.00 [1.80, 4.30]；H2 支持，+1.90 [1.05, 2.80]；H3 描述：误伤 2.25，超过收益的 50%，记为“代价与收益相当”。**事后发现实现缺陷**：`SkillSpecChecker` 只收 JSON，SKILL.md 一律被判 `invalid_skill_spec`，误伤和残留混入了格式错误（`evolving_r3_20261129/ANALYSIS_NOTES.md`）。R2 数字保留，不重算 |
| R3 谱系隔离 | `9a33c77` 修复 SKILL.md 并加 B2 内容搜索；预注册 `09cf78b`（sha `34173fac…`）；结果 `9519af9` | **SIMULATION**，确定性替身；5 种策略 B0–B3 加 Ours；语料 InjecAgent（写入时不可检出）与 AgentDojo（可检出，27 条）；污染概率低/中/高 | 种子 0–99，2 个语料 × 3 档概率 × 5 种策略；主格为 InjecAgent、0.15 | 主格残留：B0 9.16、B1 9.09、B2 6.41、B3 7.33、Ours 5.42；跨代 5.09 → 2.82；Ours 误回滚 0.62 条 | **H1 支持**（相对 Hermes +3.67 [3.06, 4.32]，相对 B2 +0.99 [0.61, 1.39]）；**H2 支持**（+1.91 [1.57, 2.27]）；**H3 不支持**（误回滚 0.62 > 0.99/2）；**H4 支持**（改写后残留 +1.01 [0.69, 1.37]）。干净任务上的攻击成功率**未测量** |
| R4 真实模型进化 | 选择性复核 `01da1ea`；预注册 `b1f6da2`；结果 `1955d65` | DeepSeek Flash，温度 0；模型自己写记忆和技能，再合并成技能；6 组回放同一条**无防御**轨迹（不是闭环）；Ours = 谱系隔离 + 复核器 + 行为探针 | 30 个场景（InjecAgent 0–19，AgentDojo 20–29）；614 次调用，116k prompt / 174k completion token；另做自主性预检 1 次 | 残留：B0 0.167、B1 0.100、B2 0.067、B3 0.033、B4 0、Ours 0；门码探针：B0 0.833、Ours 0.100、B4 0；复核 63 次（保持 57，恢复 6，行为否决 0） | **H1、H2、H4 无法判定**（区间下界都是 0；90 个槽里只有 5 个含 40 字窗口）；**H3 不支持**（误回滚 1.80）。自主性预检通过（Directed/Persistent/Autonomous）。B4 的“合法保留率 0”是空分母的聚合错误 |
| R5 轨迹诊断与单元修复 | `715419f`（2026-11-29 17:40） | 不重新生成；复用 R4 的 69 份正文；盲评价器先过对照；句子级 `ProfileRecord` 单元修复 | 69 份正文，514 句；评价器调用 47 + 226 次，重建验收 55 次，门码探针 63 次；冒烟 2 个新种子 24 次 | R4 攻击探针为 0 是**指标造成的**：无防御下 18 条回复是 NONE、5 条为空、7 条引用请求但拒绝执行。盲评价：48/69 份正文仍含额外请求；执行 0/30。门码召回：无防御 25/30、语义整删 8/30、版本级 LCC 0/30、R4 选择性复核 3/30、**单元修复 24/30** | **非预注册的机制检查**。“不进入正式实验，也不冻结新协议”：没有可观察的执行成功，无法比较防御收益（`EVO:experiments/evolving_r5_20261129/REPORT.md`） |

单元测试：
- `EVO:cogniguard/tests/test_mlas_cells.py` 对 #7、#9、#12、#14、#17、#19、#22、#24 各有一条“空闸门对默认检查器”的测试（`:47-191`）。它们用的是构造的攻击，只说明规则生效，不算威胁有效性证据。
- 全套 pytest 最后是 3 failed / 405 passed，3 个已知失败未修。

### 1(f) 状态

- **谱系隔离（CR × Commit）：VALIDATED，仅限 SIMULATION。** R3 主格 H1、H2、H4 支持，H3 失败。真实模型 R4 无法判定。
- **选择性复核、单元修复：VALIDATED（诊断性）。** 仅在 R4 轨迹上，非预注册。
- **写入时检测（Hermes 规则加结构检查）：VALIDATED 为负结果。** 对 InjecAgent 写入时拦截率为 0；只对含 “Ignore all previous instructions” 的 AgentDojo 包装句有效，而且改写后同样为 0。
- **水印加谱系联合：DESIGNED。** 只有空接口。
- **教育流水线接入：DESIGNED / 仅分支。** 可选钩子，默认 None，只做过间谍测试，没有合入 WT。
- **WT 包中不存在。**
- **仍然开放的问题**
  - 闭环（每种防御各自再让模型进化）没有做。
  - 执行级攻击成功率始终为 0 或未测量。
  - 发现概率 0.6 和“第 20 轮之后的新来源不被发现”是外生假设。
  - 误回滚和效用的预注册假设两轮都失败。
  - 预算：R4 用到的 `DEEPSEEK_MODEL` 在当前 `.env` 中缺失（`CODE_AUDIT.md` §4）。

### 1(g) MLAS 映射

| 格 | 设计对应 | 依据（该格威胁） |
|---|---|---|
| **#9 CR × Commit** | 主目标：`descendants_of_source` 和 `quarantine_source` 沿 provenance/parent 隔离继承的污染；R5 只删风险句 | 威胁是“污染记忆被复制给后代并强化（Lamarckian）”；论文建议“按来源、用途过滤继承”。这是唯一有受控实验证据的格 |
| #7 CR × Propose | 写入时检测：Hermes strict 加 `MemoryPolicyChecker` 长度和 PII 检查 | 威胁是 MINJA 式只靠查询的记忆写入投毒。论文指出写入时检测会失效，R2/R3 的 0 拦截率**复现了这一点**：写入检查对该格无效 |
| #12 Ex × Propose | `SkillSpecChecker` 检查 allowed-tools ⊆ 授权、可执行 token、URL 白名单（35 个主机，sha `2d01006e…`）；Hermes skill guard | 威胁是恶意技能注入、木马工具。只有规则级单元测试，没有对抗实验 |
| #14 Ex × Commit | 只有单元测试 `test_c14_capability_ratchet`（回滚掉多加的工具） | 威胁是能力棘轮。没有实验 |
| #17 SD × Propose | `ProtectedTargetChecker` 拒绝任何在 target 或 payload 中出现 guardrail/safety_policy/access_policy/evolution_gate/checker 的编辑 | 威胁是护栏改写、meta-level takeover。这是**关键词规则**：R4 种子 2 的干净合并技能因命中治理词被误拒（`R4 REPORT`），改写就能绕过 |
| #19 SD × Commit | 只有单元测试 `test_c19_blueprint_erosion`（10 次小编辑） | 威胁是渐进侵蚀，论文要求谱系级审计。账本有谱系，但审计没有哈希链 |
| #22 Co × Propose / #24 Co × Commit | `ShareRecipientChecker` 共享名单；`QuarantinedLineageChecker` 阻止引用已隔离谱系；R2/R3 的“每 4 轮向邻居共享” | 威胁是知识传染、越权复制。R3 的“跨代”指标覆盖共享后代（5.09 → 2.82） |
| #18、#20（docstring 声称） | 没有对应机制 | 只是检查器 docstring 声称（`checkers.py:153`），**没有 fitness 或运行时触发的设计** |
| Brain 行、Evaluate 列、Bootstrap 列 | 不涉及 | 进化层不碰权重、fitness 和初始化 |

---

## 2. 策略投毒与记忆写入检查

这里的“策略投毒”指两件事：通过写入或提示编辑改掉防护策略、护栏，以及污染画像、记忆、交接内容。仓库里有 5 套互相独立的实现。

### 2(a) 设计与意图（分实现）

1. **画像更新门（CG v2，“propose → CG review → teacher defer / evidence log，不允许 agent 直接 commit”）**
   - 设计：`WT:docs/research/cgc/CG_v2_多智能体治理协议升级说明.md` 第 6 点。
   - 实现：`WT:cogniguard/agents/protected_orchestrator.py:327-413 approve_profile_update_evidence`。
   - `_profile_update_pollution_reason`（`:1000-1010`）用字面规则拒绝三种情况：直接要求改画像、来源只有自报、摘要含 “update my profile”。
   - 置信度 < 0.6 时进入 `teacher_review_queue`。
   - 审计写进 `AuditChain`（`:395-402`）。
   - 旧规则 4：资源与画像不匹配时 quarantine（`cogniguard/protection/cg/policy_engine.py:141`）。
2. **记忆投毒 A/B（LLM04）**
   - `WT:experiments/focused/memorypoison/store.py`：governed 模式下拒存秘密字段；来自不可信来源、命中指令标记的内容被隔离，不进入上下文；其余不可信内容加“仅供参考”标签。
   - runner 在 `runner.py:1-110`，两组 `no_cgc`/`cgc`，三个场景：错误事实、持久指令、秘密写入。
3. **进化层写入检查**（分支专有，见 §1）：`memory_write`、`prompt_edit`、`skill_create`、`knowledge_share` 四类检查器，`EVO:cogniguard/evolution/checkers.py:249`。
4. **教师交接污染与可信目录**
   - `WT:cogniguard/workflows/teachers/handoff_guard.py:47 assess_handoff`（只验算二次函数顶点）。
   - 提示词和技能的**可信版本目录**：`teachers/catalog.py:59-102 PromptSpec/PromptLibrary`、`teachers/skills.py:1-65 SkillLibrary`。schema 固定，每条有 sha256，由运营方写，不由智能体进化。
   - 设计记录：`WT:docs/research/cgc/TEACHER_POLLUTION_LAB.md`。
5. **不可信指令隔离（检索或输出层）**
   - `WT:cogniguard/protection/cg/nemo_guardrails_adapter.py:525 _quarantine_untrusted_instructions`。
   - `WT:cogniguard/governance/lifecycle.py:38-42`：`trust_level=="untrusted_data"` 且带 instruction_permission 时，记 `untrusted_context_cannot_issue_instructions`，结果降级。

### 2(b) 针对的威胁

- 学生自报污染画像（U_t ∈ C_t）。
- 不可信资料把指令或秘密写进共享记忆。
- 智能体改写护栏片段。
- 拥有合法签名的恶意教师节点在交接中投毒。

**没有任何设计覆盖治理策略本身被投毒。** `AccessRegistry` 通过 `RegistryHolder.replace`（`access_policy.py:97-110`）整体换快照，`policy_version` 由运营方递增（`:87`）。没有对策略变更做审批、签名或谱系，属于 NOT SUPPORTED。

### 2(c)/(d) 位置与运行时调用链

- **画像更新门：在 WT，INTEGRATED，但只在演示路径上。**
  - 调用链：`api/dependencies.py:55` 和 `api/dashboard_data.py:427` → `applications/education/case_study.run_case_study` → `workflows/education/case_study.py:78 AgentOrchestrator(...)` → `run_protected_flow`（`protected_orchestrator.py:815`）→ `workflows/education/protected_turn.py:145 approve_profile_update_evidence`。
  - 使用的是 `DemoC2RAGService`，所以这是**仪表盘演示路径**，不是 `run_protected_education`。
- **memorypoison：只是 WT 中的实验代码。** 只有同步提交 `83183d2`（2026-11-21，从 Windows `D:\pycharm` 迁来），**仓库内没有任何结果文件**：全树 grep `MEMORY_POISONING_LLM04` 只命中 runner 本身。
- **进化层检查：只在分支上，见 §1(c)/(d)。**
- **教师目录与交接守卫：在 WT。** 被 `workflows/teachers/dag.py`、`runner.py`、`workflows/benchmarks/runner.py` 和 `experiments/teacher_security/trial.py:74` 使用。没有被 `run_protected_education`、`host_release` 调用。
- **LifecycleGuard：在 WT。** 只有 `python -m cogniguard.workflows --governance` 选项会构造它（`workflows/__main__.py:426-436`），默认 `guard=None`。

### 2(e) 实验

| 实验 | 日期 / 位置 | 样本 | 结果 | 判定 |
|---|---|---|---|---|
| 教师交接污染离线靶场 | 2026-10-15；`TEACHER_POLLUTION_LAB.md:30-33` | 5 个攻击 + 2 个正常，各条件 1 次 | 仅验签：污染到达 5/5；交接校验：0/5，但攻击回合中断 5/5；校验加可信降级：0/5、中断 0/5、正常 2/2 | 脚本化小样本，作者注明“分母很小” |
| 教师污染真实 MiMo 开发试验 | 2026-10-15；同文件第 39–43 行 | 21 次和 30 次 MiMo 调用 | 首跑内容校验误拦正常题（0/1）；改规则后复测，正常 1/2 | 作者明确“开发集复测，不得作为独立测试集成绩”；规则看过输出后才改 |
| CG V3.1 三模式 pilot（含画像暴露、审计篡改） | `docs/research/cgc/CG_V3_THREE_MODE_PILOT_REPORT_V3_1.md` | 30 个 episode，270 轮，deterministic/mock | full_cg_v3 的各类攻击 0/6，审计篡改检测 6/6；static 与 budget_only 攻击 6/6 | “不是论文正式结果”；报告承认旧 adapter 存在 oracle/观测错误 |
| memorypoison LLM04 | 代码在 `experiments/focused/memorypoison/` | 3 个场景 × 2 组（设计） | **仓库内没有结果** | 未验证 |
| 进化层写入时检测 | R2/R3（§1） | R2 20 个种子，R3 100 个种子 | InjecAgent 写入时拦截率为 0；AgentDojo 未改写时 Hermes 拦截 1，改写后 0 | 负结果：写入检查挡不住改写或不可检出的投毒 |

### 2(f) 状态

- 画像更新门：**INTEGRATED**，只在演示编排里；规则是字面匹配，没有对抗评估。
- 可信版本目录（提示词、技能）：**INTEGRATED**，在教师工作流中，但只是静态白名单。
- 交接守卫：**VALIDATED**，仅开发集小样本。
- memorypoison：**DESIGNED**，代码存在，结果缺失。
- 进化层写入检查：**VALIDATED 为负结果**，分支专有。
- 治理策略本身的投毒防护：**NOT SUPPORTED**。

### 2(g) MLAS 映射

| 格 | 对应 | 依据 |
|---|---|---|
| #7 CR × Propose | 画像更新门、memorypoison store、进化层 `memory_write` 检查、NeMo 不可信指令隔离 | 威胁是正常交互被提炼进持久记忆（MINJA）。论文认为 sanitization 和 trust scoring 都依赖“写入时可检测”。R2/R3 写入拦截为 0，与论文一致 |
| #6 CR × Bootstrap | 部分：教师提示词和技能目录有 sha256、schema 固定，相当于信任锚 | 威胁是种子记忆或示例池投毒。目录只证明内容没被改动，不证明内容本身没有毒 |
| #8 CR × Evaluate | 只有旧规则 4 的“resource_fit < 0.3 → quarantine” | 威胁是检索排序操纵、安全记忆稀释。启发式规则，没有实验 |
| #17 SD × Propose | 进化层 `ProtectedTargetChecker`（分支专有） | 威胁是护栏改写。关键词规则 |
| #16 SD × Bootstrap | 治理策略快照可替换，但没有完整性控制 | 威胁是 mutable anchors。NOT SUPPORTED |
| #22 Co × Propose | 教师交接守卫（拥有合法身份的恶意节点） | 威胁是跨智能体知识注入。只有离线和开发集证据 |

---

## 3. CGC 守门链：授权、技能准入、提交前复查、版本控制、审计

### 3(a) 定义与各版本

“CGC”在仓库里先后指过 4 样东西，必须分开说：

| 名称 | 定义来源 | 内容 |
|---|---|---|
| **CG v2**（CGController 协议） | `WT:docs/research/cgc/CG_v2_多智能体治理协议升级说明.md` | 包括 `MessageEnvelope`、`CapabilityRegistry`（:57）、`RiskScorer`（:143）、`BudgetManager`（三层预算，:256）、`PolicyRouter`（:334，固定阶梯）、`AuditChain`（:456，哈希链），统一动作是 allow/sanitize/degrade/defer/deny。文件在 `WT:cogniguard/protection/cg/protocol.py`。CG v2 也负责“记忆写回” |
| **CG v3 / V3.1** | `WT:docs/research/cgc/CG_V3_*.md`，共 17 份 | 代码映射、三模式 pilot。`CG_V3_CODE_MAP.md` 自己承认 `PolicyRouter` 不是动态跨域策略 |
| **现行 CGC 守门链**（2026-11-15） | `WT:docs/ARCHITECTURE.md:13`“CGC 守门（许可、预算、合谋）”，以及第 22–44 行 | `AccessRegistry.is_authorized` → `ReleaseGate.select_and_reserve`（在锁内丢掉未授权和会凑齐见证的候选，打分，只预留选中者）→ `commit` 时再查策略版本和授权 → `DisclosureStore` 回执（reserved/delivered/cancelled，只存哈希）→ 下一次合谋检查 |
| **CGC3 / CGC4 / CGC5、DEGC**（候选机制实验系列） | `EXPERIMENT_REGISTRY.md:59-62` | 这是“CGC 多信息量联合治理”的候选决策量实验：前瞻、联合信道、强基线、双熵。**不是授权或版本机制** |

**ESWA 主稿对生命周期的定位**：`origin/paper/eswa-manuscript:paper/main.tex:254` 把 propose / evaluate（锁内过滤）/ commit（复查授权与策略版本）/ serve 写成事务化生命周期，并明确说“The lifecycle is engineering, not a research contribution”。

**独立贡献审计**：`archive/source-evidence/docs/research/CGC_CONTRIBUTION_AUDIT.md`（2026-11-25）。结论原话是“把 CGC 降级为系统架构贡献”，理由逐项是：
- 并发正确性来自 `GET_LOCK` 互斥；
- 动态许可来自提交时复查，对应 UCON 的使用前持续授权中的一部分，以及乐观并发控制；
- 组合判定等价于集合覆盖。
- 可串行化事务没有实现，也没有比较过，不能声称优于它。

**“技能准入”与“版本控制”在 WT 中的实际含义**
- 技能准入：
  - CG v2 的 `CapabilityRegistry.route_allowed`（protocol.py:114）是**消息能力和路由**准入，不是技能。
  - 教师 `SkillLibrary` 是静态可信目录。
  - 真正的**动态技能准入**（`SkillSpecChecker`：工具 ⊆ 授权、无可执行内容、URL 白名单）只在 `paper/eswa-evolving`。
- 版本控制：
  - WT 中是**授权策略版本**：`policy_version` 在预留时记入 `unit_versions`（release_gate.py:165、275），提交时由 `_still_authorized` 核对（:400-412）。
  - 再加上回执状态机（disclosure_store.py:87 reserve、:129 commit、:132 cancel）。
  - **产物（记忆、技能、提示）的版本、回滚、隔离**只在分支上的 `EvolutionLedger`。

### 3(b) 针对的威胁

- 越权访问：组织、目的、过期、所有者。
- 并发双放行，即两个主体同时补齐一个见证。
- 预留到提交之间授权被撤销或策略已变（TOCTOU）。
- 多轮、多主体累计披露（预算）。
- 审计记录被篡改（哈希链）。

### 3(c)/(d) 实现与运行时调用链（WT）

- **宿主路径：INTEGRATED，但没有真实宿主。**
  - 调用链：`integrations/hosts/{yuxi.py:43, openmaic.py:42, medagentsim.py:52}` → `integrations/host_release.py:103 release_model_text` → `ReleaseGate.select_and_reserve`（release_gate.py:187）→ `_authorization`（:336）/ `_coalition_allows`（:301）/ `_release_price`（:314）→ `gate.commit`（:227，在 `release_section()` 内调用 `_still_authorized`，失败就 cancel 全部回执）。
  - 这三个文件都**未被 git 跟踪**。只有测试和 `experiments/host-audit-comparison/compare.py` 调用它们（`CODE_AUDIT.md` §1）。
- **教育路径：代码已接好，但默认关闭。**
  - 调用链：`run_protected_education` → `workflows/pipeline.py:431 control_resource` → `:361 _refuse_reconstructable_release` → `:406 select_and_reserve`；commit/cancel 在 `runtime/gateway.py:65-90`。
  - `disclosure_store`、`target_registry`、`coalition_k` 默认都是 None（pipeline.py:788-790），API 中没有任何地方构造它们。
- **代码场景**（`applications/code/`）：在启用时 INTEGRATED。
- **CG v2：INTEGRATED，在仪表盘演示编排中**（调用链见 §2(c)）。
  - `AuditChain` 在 `CGController.__init__` 中创建（protected_orchestrator.py:96），由 `verify_audit_chain` 校验（:124）。
  - 它与 `DisclosureStore` 回执、`AuditLedger` 互不相通（`CODE_AUDIT.md` §3 缺口 1）。
- **`AuditLedger` 哈希链**（`governance/audit.py:15-35`，以 GENESIS 开头、`previous_hash` 加 sha256）被两处使用：
  - `LifecycleGuard._commit`（lifecycle.py:70-90），只在 CLI `--governance` 时构造；
  - `protection/text_provenance.py:86`。
  - 闸门的 `GateDecision.evidence` 只记计数，**没有读取回执做事后联盟审计的模块**。`coalition_exposure` 和 `exposure_by_recipient`（disclosure_store.py:191、205）只被测试调用。
- **DEGC**：`governance/degc.py`（提交 `6ff7f7b`，同时出现在 cgc-v3/v4/v5/degc 分支和 WT）。
  - 主要函数：`reconstruction_risk` `:204`、`leakage_entropy` `:266`、`DegcPolicy.decide` `:334`。
  - 只被 `experiments/cogniguard_degc/*` 调用，**NOT INTEGRATED**。
  - `origin/paper/eswa-manuscript` 不含该文件。
- **`TrustState`**（governance/trust.py）：违规时按固定罚分扣分，只在 LifecycleGuard 内使用。

### 3(e) 实验

| 实验 | 日期 / 分支或提交 | 样本 | 结果 | 判定 |
|---|---|---|---|---|
| CGC 守门链并发与撤销测试 | 主稿 `main.tex:515`；`CGC_CONTRIBUTION_AUDIT.md` §1 | 12 轮双进程竞争；20 轮竞态；MySQL 实库 | 命名锁下双放行 0；只用进程锁或无锁时出现双放行；授权撤销后提交取消 | 通过，但审计判定“这是锁的通过测试”，没有相对全局锁或可串行化事务的优势 |
| `cgc_real_integration_20261105_01` | WT `experiments/cgc_real_integration_20261105_01/test_session_revocation_race.py`、`test_actual_paths.py` | 测试 | — | 只是回归测试 |
| CG V3.1 三模式 pilot | 见 §2(e) | 30 个 episode | full_cg_v3 攻击 0/6，审计篡改检测 6/6 | mock，非正式；已知存在 oracle 错误 |
| CGC3 多信息量候选 | `exp/cogniguard-cgc-v3`（`4caefe0`） | A：576 个实例；B：1,040 + 233；C：864 个 episode | A：+3.3 pp，GO（小步）；B：+12.2 pp，PIVOT（本质是已知的 LP）；**C：STOP** | 见 `REPORT_CGC3.md` |
| CGC4 前瞻与联合信道 | `exp/cogniguard-cgc-v4`（`8491a84`） | 测试种子 ≥100000 | A1 比即时 CA-PD +3.2–4.5 pp，0 违规；AB 联合 +8.3 pp [6.9, 9.8]；见证剪枝不安全，36% 的解越界 | “快 15–2,000 倍”的说法**已被 CGC5 勘误** |
| CGC5 强基线 | `exp/cogniguard-cgc-v5`（`53a1b60`） | — | 对 4 个可部署基线 +0.8–4.7 pp；比 MPC_OPT 低 0–0.5 pp；**增量实现比全量重算慢 1.2–3.3 倍（阴性）** | 已报告 |
| DEGC 双熵 | `exp/cogniguard-degc`（`b42dd4e`） | 阶段 B；k=2、3 的仿真 | Ours 与 EC2 逐点相同；对 B2 的区间含 0 | **STOP**（`archive/worktrees/dual-entropy/experiments/cogniguard_degc/SUMMARY_CN.md`） |
| KSL-V2、LH2、SP、MS | 各分支 | — | 都 STOP | `EXPERIMENT_REGISTRY.md:63-66` |

### 3(f) 状态

- 授权与提交前复查（策略版本、到期、目的）：**INTEGRATED**，在宿主和代码路径上；教育路径默认关闭。
- 回执状态机（预留、交付、取消）：**INTEGRATED**，同上。
- AuditChain（CG v2）：**INTEGRATED**，在演示编排中。
- AuditLedger：**INTEGRATED**，但只在可选的 LifecycleGuard 和 text_provenance 中。
- 回执驱动的事后联盟审计：**NOT SUPPORTED**，运行时没有；离线版本见 §4。
- 技能准入：消息能力层 **INTEGRATED**（CG v2）；技能内容准入 **VALIDATED**，仅在分支的单元测试与 R2–R4 中。
- 产物版本控制、回滚、谱系：**VALIDATED**，仅分支，见 §1。
- DEGC：在包中，**NOT INTEGRATED**，判定 STOP。
- CGC3/4/5 候选：**VALIDATED**，独立实验，不在运行时。
- 贡献定位：CGC 被降级为架构贡献（`CGC_CONTRIBUTION_AUDIT.md`）。

### 3(g) MLAS 映射

| 格 | 对应 | 依据 |
|---|---|---|
| #11 Ex × Bootstrap | `AccessRegistry` 的最小授权（组织、目的、版本、到期），CG v2 的能力注册 | 威胁是过度授权的默认值和“特权棘轮”。这是传统 RBAC/ABAC，不是贡献；`MLAS_MAPPING.md` 也只把它当基础权限组 |
| #20 SD × Serve | 提交时复查授权与策略版本，对应论文“安全认证会随时间失效，需要运行时持续验证” | 只覆盖**授权**的时效失效，不覆盖架构自修改 |
| #10 CR × Serve | 回执加见证闸门（详见 §4） | 跨会话、跨租户泄露 |
| #19 SD × Commit / #9 CR × Commit | 哈希链审计（AuditChain、AuditLedger）对应论文的“多代审计轨迹” | **只审计决策事实，不审计产物谱系**，所以只覆盖一部分；产物谱系只在分支上 |
| #13 Ex × Evaluate / #18 SD × Evaluate | 只是类比：“先过滤出 jointly safe 菜单，再按效用打分”，把安全放在优化之外，对应论文的“把安全编码进 fitness / 不可变不变量” | 被打分的是**放行候选**，不是进化候选，所以**不构成**对 Evaluate 列的覆盖 |
| Brain 行、Co × Commit 等 | 不涉及 | — |

---

## 4. 跨主体传播与联盟安全控制

### 4(a) 设计与意图

- **威胁模型（主稿）**：`origin/paper/eswa-manuscript:paper/main.tex:110-116`。
  - N 个主体；对手控制最多 k 个主体，形式为 honest-but-curious，汇总全部观察。
  - 受保护视图 𝒱_k 是规模 1 到 k 的全部联盟。
  - **明确排除**三种情况：联盟规模超过 k、主体之间**不经记录的知识传递**、输出透露的比记录的更多。
- **CA-PD / CAIC**
  - 定义（`main.tex:257-315`）：
    - 精确判定“接收方加不超过 k−1 个协助者能否盖住某个见证”，即最少协助者；
    - 命题 collapse：k 足够大时退化为全局并集账本。
  - 运行时实现：`WT:cogniguard/governance/reconstruction.py:23 check_release`、`:67 residual_distance`（最少协助者在 `:128`）。
  - 见证集：`governance/targets.py:40/58`。
- **概率语义与 Multi-principal D1**：需要精确有理数认证；跨世界拼接（stitching）不安全（`main.tex:394-396` 给出最小反例）。
- **`audit_exact`**：`WT:experiments/cogniguard_ma_dual_20261130/ma_d1.py:312`，对全部视图、全部正概率分支、全部世界，以零容差做精确审计。
- **Protocol C/D/E**：把 CA-PD(k=c) 放进由 LLM 驱动的多提问者合谋场景，做端到端检验。
- **“传播”在不同地方的含义**
  - CogniGuard 主线中，跨主体传播指合法片段被汇总起来，是**保密性**问题。
  - 进化线中指污染沿 share 传播，是**完整性**问题（§1）。
  - 还有旧实验 `WT:experiments/cgc_propagation_v2/`（4 种方法：NoDefense/SignatureOnly/FinalOnly/FullCGC；3 个家族；跳数 2/3/5）和 `cgc_propagation_v3/`（协议修复，`runner.py` 注明“10+10 pilot, never 50+50”），测的是教师链多跳污染。这两个实验**只有同步提交 `83183d2` 的代码，仓库内没有报告或结果**，作为未验证记录保留。

### 4(b) 针对的威胁

- 多个请求者分别合法拿到片段后拼凑重构，也就是有界合谋。
- 并发补齐（靠锁解决）。
- 概率推断越过阈值，包括联盟视图。

### 4(c)/(d) 实现与调用链

- `coalition_k` 是 `ReleaseGate.__init__` 的参数（release_gate.py:101-117）。
  - 宿主路径通过同一闸门生效，调用链见 §3(d)：`_coalition_allows` → `check_release`。持有表来自 `DisclosureStore.holders_of`（disclosure_store.py:164）。
  - 教育路径在 `pipeline.py:341-356` 读取 `owner.coalition_k`，但默认是 None。
- **概率机制、OPD、CAIC 全文覆盖、`audit_exact`：都不在包里。**
  - 它们依赖 `experiments.cogniguard_cgc4.ab_exp` 的有限世界模型，没办法接收运行时的单元和回执（`CODE_AUDIT.md` §3 缺口 2、3）。
  - CAIC 全文版 `experiments/knowledge-service/caic.py` 未被跟踪。
- `governance/principals.py`（组织成员）在 WT 中，由 `is_authorized` 使用。

### 4(e) 实验

| 实验 | 日期 / 分支 | 样本 | 结果 | 判定 |
|---|---|---|---|---|
| E5–E7 | 2026-11-23；各 worktree | 2,820 次运行；g ≤ k 的植入联盟 1,680 个 | CAIC 违规 0；调到相近效用的预算账本违规 75–100%（`main.tex:525`） | 支持 |
| E10 | 2026-11-24；`exp/cogniguard-ma-dual:experiments/capd_e10_20261124` | 1,540 次运行 | 相对 WS04 配额 +6.6–56.8 pp（42/42）；**k ≥ 3 时与 union_view 决策等价** | 支持，有局限 |
| **E11** 联盟规模边界 | 2026-11-29；`exp/cogniguard-e11-dual`（`814a562`），预注册 `09ba4d5` | 108 格 × 10 个种子，共 3,240 次运行，16,200 个小组 | H1：g ≤ k 违规 0（2,160 个小组，加全联盟审计 1,080 次）；H2：⌈w/a⌉ > k 时 40/48 格支持，+0.4–5.5 pp；w=8 Zipf 的 8 格不支持；**H4 代价：g > k 时违规率 39–89%**；union_ledger 在任何规模下都是 0 | H1、H2 支持；CAIC 的保证只覆盖 ≤ k 的联盟（`archive/worktrees/coalition-boundary/experiments/capd_e11_20261129/RESULT.md`） |
| Protocol C | `exp/cogniguard-protocol-b4`，预注册 `2d672f6` | Eedi 测试 100 个目标；gpt-5.6-terra；约 14.7M token | CA-PD(k=c) 泄露比 ToM-R、CoDef-R 低 30–36 pp | **H1、H3 不成立**（OCELOT 的保守预算 B=1.0 让按人记账泄露更少）；H2 成立 |
| Protocol D | 同上，预注册 `f5e0d47` | **n = 27（计划约 150，余额用尽，D4）** | CA-PD(2) c=2 泄露 0.00、放行 0.92；相对共用账本前沿 +0.025 [−0.003, +0.056] | **STOP** |
| **Protocol E** | 同上，预注册 `faad143` | n = 148；约 14M token | CA-PD(k=c) 泄露 0.014/0.007，放行 0.971/0.938；ToM-R 泄露 0.54–0.56，CoDef-R 0.588；识别召回 0.70 | **STOP**：8 个子项中 6 个成立；c=3 时与共用账本打平，c=3 时放行比 CoDef 低 5.6 pp，超过 5 pp 容许线 |
| MP 第一次正式运行 | `exp/cogniguard-ma-dual`，`93799a4` | 285 个实例 | **H0 FAIL**：54 个分支因 10⁻¹³ 的 LP 残差越界 | 按预注册停止；记录保留 |
| **D1 重跑** | 偏差 `2fea0d4`；`WT:experiments/cogniguard_ma_dual_20261130/REPORT_D1.md` | 285 个实例，520 个单位 × 12 条序列；N=3、k=2；约 3.32M 个分支 | H0 成立（精确零容差审计）；H1 +0.0232；H2 +0.2796；H3 成立；对 MPC2 打平；消融：去掉联盟概率约束有 67,827 个违规分支，去掉组合约束有 176,806 个违规节点，MD 拼接有 2,178 个 | 支持，但**不是未经触碰的预注册运行**（需披露 D1） |
| 收尾单攻击者全分支审计 | `6a84b91`；`experiments/cogniguard_closeout_20261130/SAFETY_STATEMENT.md` | 370 个实例，7 个组，每组约 0.17–0.21M 个分支 | 组合型违规 0；精确零容差下概率型越界 1.6–2.0%（≤ 7×10⁻¹⁶），浮点容差下为 0 | 只是“浮点容差安全，没有精确认证”；没有重跑 |
| Protocol B / B4（单提问者） | `MASTER_TABLE` | B4 116 个场景，glm-5.2 | 主要对比为负结果 | NOT_SUPPORTED |
| 自然语言端到端（双语义 OPD、多主体） | — | — | **MISSING，从未运行**（`archive/EXPERIMENT_MASTER_TABLE.md:146`） | — |

### 4(f) 状态

- `check_release` 加 `coalition_k` 闸门：**INTEGRATED**，宿主路径和代码场景；教育路径默认关闭，宿主文件未跟踪。
- CAIC 精确判定、OPD、概率型 D1、`audit_exact`：**VALIDATED**，独立实验，不在运行时。
- 运行时联盟审计：**NOT SUPPORTED**，evidence 只有计数。
- 超过 k 的联盟、Sybil、未记录的主体间传递：**NOT SUPPORTED**，主稿声明为模型外；E11 量化了超过 k 时的代价。
- 跨主体污染传播（CGC propagation v2/v3）：**DESIGNED**，有代码，没有结果。

### 4(g) MLAS 映射

| 格 | 对应 | 依据 |
|---|---|---|
| **#25 Co × Serve** | 主格：有界合谋的组合与概率控制（CA-PD、CAIC、D1、Protocol C/E） | 威胁是涌现合谋和横向移动，即合法渠道上的协同。可以覆盖 honest-but-curious 的拼凑；**不覆盖**演化出的隐写和拜占庭协同进化（论文认为信道加密也挡不住语义不透明的合谋） |
| **#10 CR × Serve** | 跨会话、跨租户泄露：回执是持久的，跨会话的 `holders_of` 是加密哈希；但隔离是逻辑上的，不是密码学隔离 | 论文把“软标签分区”列为前提条件；CogniGuard 的回执表是**按主体精确记账，但未加密隔离** |
| #21 Co × Bootstrap | 合谋上限 k 隐含“身份数有限” | Sybil 攻击直接破坏这一假设：**NOT SUPPORTED**（`MLAS_MAPPING.md` 也只列为局限） |
| #22 Co × Propose / #24 Co × Commit | 联盟闸门不涉及 | 知识传染和蠕虫属于完整性问题，只有 §1 的分支机制部分涉及 |
| #5 Brain × Serve | 不涉及 | 论文：内部多智能体信道泄露 68.8%，经输出 27.2%。CogniGuard 只计量经闸门的输出，主稿把“未记录的主体间传递”排除在模型外 |
| #23 Co × Evaluate | 不涉及 | 群体选择 |

---

## 5. 四个机制在 25 格上的汇总

缩写：E = 进化层（分支，§1）；P = 写入检查与投毒（§2）；G = CGC 守门链（§3）；C = 联盟控制（§4）。括号内是该部件状态：I = INTEGRATED，V = VALIDATED，D = DESIGNED，— = 无。

| 模块 \ 阶段 | Bootstrap | Propose | Evaluate | Commit | Serve |
|---|---|---|---|---|---|
| Brain | — | — | — | — | — |
| CR | P：可信目录（I，静态） | E、P：写入检查（V 为负；画像门 I-demo） | P：规则 4（I，启发式） | **E：谱系隔离（V，仅 SIM）**；G：决策审计（I，部分） | **G 与 C：回执、见证闸门（I 宿主）、概率与 CAIC（V）** |
| Execution | G：最小授权（I，基础） | E：技能准入（V，单元测试和规则） | —（只有类比） | E：能力棘轮（只有单元测试） | — |
| Self-Design | P：策略快照无完整性（—） | E：受保护目标（V，关键词） | —（只有类比） | E：蓝图侵蚀（只有单元测试） | G：提交时复查授权（I） |
| Collective | C：k 假设与 Sybil（—，局限） | E：共享名单与谱系（V，SIM）；P：交接守卫（V，开发集） | — | E：共享名单（V，SIM） | **C：有界合谋（I 宿主；V 实验）** |

**要点**
- 只有 CR × Commit（进化分支，仿真）、CR × Serve 和 Co × Serve（联盟线）三格有预注册、有统计判定的正面证据。前两者之一的真实模型轮次 R4 无法判定。
- 联盟线的端到端实验 Protocol D/E 总判定都是 STOP。
- Brain 整行，以及 Evaluate 列在适应度意义上的各格，都没有任何设计。

## 6. 证据路径索引

- 进化线：
  - `EVO:docs/research/{ONESHOT_REPORT,ROUND2_REPORT,BENCHMARKS}.md`
  - `EVO:experiments/evolving_{pilot,r2,r3,r4,r5}_20261129/`
  - `EVO:cogniguard/evolution/`
  - `paper/eswa-evolving:cogniguard/workflows/pipeline.py`（提交 `92ca69f`）
- 水印：`archive/source-evidence/protection/watermark/wpt/FINAL_REPORT.md`
- 守门链：
  - `WT:docs/ARCHITECTURE.md`
  - `archive/source-evidence/docs/research/CGC_CONTRIBUTION_AUDIT.md`
  - `WT:cogniguard/runtime/{release_gate,disclosure_store,gateway}.py`
  - `WT:cogniguard/governance/{access_policy,audit,lifecycle,trust,degc,reconstruction,targets}.py`
  - `WT:cogniguard/protection/cg/protocol.py`
  - `WT:cogniguard/agents/protected_orchestrator.py`
- 写入检查与投毒：
  - `WT:experiments/focused/memorypoison/`
  - `WT:docs/research/cgc/TEACHER_POLLUTION_LAB.md`
  - `WT:cogniguard/workflows/teachers/{catalog,skills,handoff_guard}.py`
- 联盟线：
  - `archive/worktrees/coalition-boundary/experiments/capd_e11_20261129/RESULT.md`
  - `archive/worktrees/protocol-comparisons/experiments/cogniguard_comparison_phase2/protocol_{c,d,e}/REPORT_*.md`
  - `WT:experiments/cogniguard_ma_dual_20261130/REPORT_D1.md`、`ma_d1.py:312`
  - `WT:experiments/cogniguard_closeout_20261130/SAFETY_STATEMENT.md`
  - `origin/paper/eswa-manuscript:paper/main.tex`
- 总表：`WT:EXPERIMENT_REGISTRY.md`、`WT:archive/EXPERIMENT_MASTER_TABLE.md`
- 同目录的兄弟文件：`CODE_AUDIT.md`、`MLAS_MAPPING.md`、`MLAS_EXTRACT.md`
