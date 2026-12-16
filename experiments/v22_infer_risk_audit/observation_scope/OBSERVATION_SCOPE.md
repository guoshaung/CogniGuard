# 可观察反馈的建模范围（任务 1）

> **性质：** 只读审查。没有调用 LLM 或付费 API，没有修改冻结数据、已有文件或正式实现。写于 2026-12-16。
> 唯一新增的程序是同目录的 `lemma_g_general_check.py`（Fraction 精确计算，供 `LEMMA_G_GENERAL.md` 使用），本文件只引用其中 B 部分的数值。
>
> **路径约定：** 代码路径相对于工作树 `worktrees/v21-p0p1/`；论文路径相对于 `worktrees/paper-eswa-v4-rev1/paper/v7/en/`；归档数据相对于 `archive/cogniguard_data/`。行号是 2026-12-16 本工作树中的行号。

---

## 0. 结论先行

**判定口径：**
- **已实现**：有代码在跑，并且有实验数据或冻结结果作依据。
- **只在数学上可表达**：现有形式化（有限世界 $\mathcal Y$ × 候选回应 / 输出菜单，候选是信道 $M_a(o\mid y)$）能直接写出，但没有代码或没有实验。
- **需要新增观察信道**：现有形式化写不出来，或写出来要改模型的基本假设。

| # | 可观察反馈 | 有限事件模型（D1/DS，`ma`/`ma_d1`/`dual`） | 教育 P1（`edu_core`） | B4 模板宿主实验（hostinf，OpenMAIC） | LLM 宿主（OpenMAIC B0/B3、Yuxi、MedAgentSim） | 总体判定 |
|---|---|---|---|---|---|---|
| 1 | 回答内容 | 已实现，值级：$o=(\mathrm R,v)$ | 已实现，值级 | 已实现：登记模板 + `flag_of` 似然，有精确概率模型 | **无概率模型**：只有组合侧计量 $\mu$ 与事后文本 oracle | 值级与模板级已实现；**自由文本需要新增信道**（内容生成核） |
| 2 | 正常放行 | 已实现：R 项、R 输出 | 已实现：R；另有常量单元 `pub`/`hint*` | 已实现：deliver、`boundary:clean` | 已实现（只有组合侧） | 已实现 |
| 3 | 降级与概括 | 已实现：**一种**粗化（`coarse_map` 奇偶两类） | 已实现：D + X1（信息性降级算持有） | 已实现：D 渲染为候选值列表 | 降级文本只有组合侧；LLM 概括无模型 | 单粒度降级已实现；**多粒度降级只在数学上可表达**；**自由文本概括需要新增信道** |
| 4 | 拒绝 | 已实现：X 项，以及 LP 内的随机拒绝 | 已实现 | 已实现：固定拒绝文本 | 已实现（B3 实际持有闸门；无概率模型） | 已实现 |
| 5 | 示例选择 | **部分**：每个任务 1–2 个可选单元，选择 I 可测，所选单元 $u$ 记入观察 | 无（每个任务 1 个单元） | 无（每个任务 1 个单元） | 运行时 `select_and_reserve` 多候选选择：只有组合侧，读实际持有 | **只在数学上可表达**（每个示例一个候选核）；宿主路径若要计入概率侧，**需要新增**"所选候选标识"的 C3 观察与可回放的候选生成 |
| 6 | 结构化统计反馈 | 无 | **已实现**：班级通过人数 `a1`、`a1z`（E2/E3） | 无 | 无 | 精确离线已实现（仅教育 P1，模拟规则数据）；**数据依赖的发布规则（小格抑制）只在数学上可表达** |
| 7 | 多轮及跨接收者联合观察 | 已实现：$H=5$，$N=3$，全部 $\lvert C\rvert\le k=2$ 的视图 | 已实现：E2 差分攻击 | 已实现：S-P/S-J/S-3 的 A+B 视图 | 组合侧审计到 $k=2$ | 已实现；**一次输出同时送达多人（广播）需要新增观察信道**；$\lvert C\rvert>k$ 不在范围内 |

**特别回答的两个问题：**

1. **有限事件模型里，$o$ 同时编码了披露决策与内容值。**
   - 输出字母表是 $\{(\mathrm R,v)\}\cup\{(\mathrm D,0),(\mathrm D,1)\}\cup\{(\mathrm X)\}$：
     - `ma.py:161` `outs = ([("R", v) for v in vals] if allow_r else []) + [("D", 0), ("D", 1), ("X",)]`；
     - `dual.py:127` 相同；
     - `ma_d1.py:96`（`Ctx.lp`）相同。
   - 观察记录是 $(u,o)$：`ma_d1.apply`（`ma_d1.py:261–268`）向历史追加 `(it[2], o)`，其中 `it[2]` 是所选选项单元 $u$；`ma.Ctx.key`（`ma.py:94–96`）把请求者属于视图的步的 $(u,o)$ 全部纳入视图的观察。
   - 所以：
     - 决策类别 R/D/X 与具体内容值 $v$（或粗化类）是**同一个观察** $o$；
     - LP 项的 R/D/X 本身是随世界随机化的，即"决策"已经被吸收进内容信道 $M(o\mid y)$；
     - 机制名（LP/R/D/X）**不**单独可见。
   - **一个保守之处：** LP 项抽到 X 时记录 $(u,\mathrm X)$，X 项记录 $(\text{None},\mathrm X)$。两者对审计是可区分的，这给攻击者的信息多于宿主上固定的拒绝文本。由后处理（`LEMMA_G_GENERAL.md` §4），按更细观察审计安全，就推出按更粗观察也安全，方向是保守的。
   - **证据：**
     - v18 导出 `v18_probdist/finite/d1_branches.csv.gz` 的列 `mechanism`、`option_unit`、`output_kind`；
     - `branch_id`（如 `2:3=R0`）带取值下标；
     - 计数：LP→R 4,964,674 行，LP→D 1,149,512 行，LP→X 1,164,386 行，R→R 1,285,381 行，D→D 279,977 行，X→X 9,283 行（本次只读统计）。

2. **LLM 宿主里的回答内容信道没有概率模型。只有 B4 模板实验有。**
   - **B4 模板实验：**
     - `boundary.py:64–84`（规则 3）丢弃智能体原话，学习者只收到闸门决定渲染的模板：`dual_gate.render`，`dual_gate.py:194–212`；
     - 模板的取值来自资产登记的有限结构：`q1`、`q2` 为确定单元，`r1`、`r2` 为 `flag_of` 噪声单元，似然 3/4 与 1/4（`asset_model.py:44–60`、`84–90`；`v9_host_infer_20261208/assets/dual_target_asset.json`）。
   - **自由文本：**
     - 非模板文本只做登记字符串扫描（规则 5–6，`boundary.py:82–84`）；
     - `boundary.py` 文档字符串明说"free-text implicit leakage is outside the claims"。
   - **Yuxi、MedAgentSim：** 只跑了 B0–B3，"没有 B4，不声称完成了双约束验证"（`v17_hosts_ym_20261213/REPORT_HOSTS_YM_FORMAL.md:12`）。泄露靠严格版 / MiniCheck 文本 oracle 事后判定，是组合侧。
   - **早期 OpenMAIC S10：** 后验是分析时从是非回答文本按字面读法算出的（`v18_prob_dist_20261214/openmaic/README_OPENMAIC.md` §1 末行），不是按策略的后验。

---

## 1. 现有形式化能表达什么

**论文的观察模型（sec3.tex）：**
- 观察事件 $e=(i,c,t,\text{visible content})$，分四类信道（sec3.tex:12）：
  - C1：正文，明说"embedded in an example or a derivation, or determined jointly by content from several sources"；
  - C2：对候选的确认反馈；
  - C3：放行、降级、拒绝决策本身；
  - C4：元数据。
- 联盟视图是成员观察的并（sec3.tex:15）。
- 候选回应集 $\mathcal A_t$ 与 $\operatorname{supp}(a)$（sec3.tex:92）。
- 决策须是请求者信息集的函数（sec3.tex:103；sec4.tex:65 列出三个前提）。

**形式化的能力：** 任何"世界 $Y$ 的有限值函数（可含独立随机数），并在决策后可被唯一一个请求者看到"的反馈，都能写成一个候选信道 $M_a(o\mid y)$，进而进入可行集（式 8）与审计（式 2）。

**两个基本假设限定了表达范围：**
- **(F1) 每次请求只返回给一个用户：** sec3.tex:4 原文是 "Each request returns a result to one user only"。代码中 `ma.Ctx.key` 只纳入 `reqs[s] in c` 的步（`ma.py:94–96`）。所以"一次决策、多人同时看到"不能直接写。见 §2.7。
- **(F2) 内容只依赖世界：** 引理 G 的前提 (P0)（`THEORY_LEMMA_G_EQUIV.md` §1.2）。LLM 生成的内容依赖会话上下文与采样。要写成 $K(c\mid y)$，就需要给出生成核，或者用登记模板把它截断（B4 的做法）。

---

## 2. 逐项审查

### 2.1 回答内容

**有限事件模型（已实现，值级）：**
- 单元取值 $v=\texttt{AB.val}(T,u,y)$（`cogniguard_cgc4/ab_exp.py:39–40`）。R 输出 $(\mathrm R,v)$ 是世界的确定函数。
- 菜单：`ma.menu`（`ma.py:202–240`），R 项在 `ma.py:226–227`。
- 精确认证 `ma_d1.certify`（`ma_d1.py:155–195`）逐输出检查 $\max_s P(s\mid o)\le\mathrm{thr}$。
- 实验：D1、DS 冻结运行；v18 导出 `d1_branches.csv.gz`、`ds_branches.csv.gz` 的 `output_kind`、`map_posterior_exact`。

**教育 P1（已实现，值级）：**
- 评测、教师、学习分析的输出都是世界的确定函数（`edu_assets.py:141–157`）。
- DESIGN_EDU_P1 §3 的表注明"模拟信道""没有 LLM 改写"。
- 实验：`RESULT_EDU_P1.md`，5,100 个单位 × 11 组。

**B4 模板实验（已实现，有精确概率模型）：**
- 内容 = 登记模板，按 $(\text{输出},\text{信息集})$ 渲染（`dual_gate.py:194–212`）。
- 评语 $r_1,r_2$ 的取值服从登记似然（`asset_model.py:44–60`）。
- 实验：hostinf B4 200 个决策，R/D/X = 114/50/36（paper sec5.tex:184）。逐分支精确后验见 `v9_host_infer_20261208/results/POSTERIOR_TABLES.json` 与 `v18_prob_dist_20261214/openmaic/enumerated_branch_posteriors.csv`。

**LLM 自由文本（需要新增观察信道）：**
- 宿主 B0/B3（OpenMAIC v1、Yuxi、MedAgentSim）的正文只经过计量 $\mu$（`cogniguard/runtime/meters.py`）与组合闸门。
- 要计入概率侧，需要：
  - (a) 一个内容核 $K(c\mid y,\text{公开上下文})$，以及对它的可回放（种子、模型版本、提示）；
  - (b) 或者在交付边界把自由文本投影到登记的有限内容集（B4 边界规则 3 的做法）。
- 现状是 (b) 只在 OpenMAIC hostinf 上做了。

### 2.2 正常放行

已实现：
- **有限模型：** R 项（`ma.py:226–227`）与 LP 内的 R 输出。
- **教育 P1：** 常量单元 `pub`、`hintA`、`hintB`（`edu_assets.py:154–156`）是"正常教学内容"，以 `normal_success` 计量（`edu_core.py:492–579` 的 `audit_x`）。
- **宿主：** `boundary:clean`（`boundary.py:84`），`dual_gate.B4Arm.decide` 的 deliver 分支（`dual_gate.py:268–298`）。
- 正常内容在有限模型里就是与 $Y$ 无关的常量核，对后验没有影响。

### 2.3 降级与概括

**单粒度降级（已实现）：**
- D 输出是 `coarse_map` 的奇偶粗化类（`ab_exp.py:43–45`：`{v: i % 2 for i, v in enumerate(vals)}`）。整个框架只有**一种**粗化，类标号为 0/1。
- D 项在 `ma.py:228–230`，LP 中的 D 列在 `ma.py:161–162`。
- 宿主渲染为"以下之一：…"（`dual_gate.py:206–211`）。
- 教育 P1 的 X1：类中只剩一个取值的降级视作放行（`edu_core.py:84–115`）。

**多粒度降级（只在数学上可表达）：**
- 写法：每个粒度 $\ell$ 一个粗化 $\kappa_\ell$，候选核 $M_{D_\ell}(o\mid y)=\mathbf 1[o=(\mathrm D_\ell,\kappa_\ell(v(y)))]$。
- 可行集与 LP 都能直接扩展（加列）。现有代码没有，也没有实验。
- 论文 sec4.tex:28 的"逐级泛化，仍能推出则抑制"是资产登记规则，服务组合侧与候选生成，没有进入概率侧的菜单。

**概括（LLM 摘要，需要新增观察信道）：** 同 §2.1，需要内容核或模板投影。

### 2.4 拒绝

已实现：
- **有限模型：** X 项（`ma.py:231`），LP 中的 X 列。
- **按策略后验：** `ma_d1.audit_exact`（`ma_d1.py:312` 起）在含闸门的全局树上计入拒绝的选择效应。
- **宿主：**
  - 固定拒绝文本（`dual_gate.py:290–291`）；
  - B3 的实际持有闸门（`release_gate.py:308–353` `_select_and_reserve` 读 `store.holders_of`，`355–364`）；
  - 论文把后者定性为 C3 信道（sec4.tex:67，sec5.tex:178–179）。
- **实验：**
  - D1/DS 的 X 分支（v18 导出）；
  - 教育 P1 的 E4，ACT_IMM 越界概率 1.000（`RESULT_EDU_P1.md:26`）；
  - 引理 G 的 (G-a)/(G-b)/(G-c) 族内实例（`v21_theory_d1fifth/RESULT_D1_FIFTH.md`）。

### 2.5 示例选择（从多个合法示例 / 候选中选一个）

**有限模型（部分实现：I 可测的选项选择）：**
- `ab_exp.py:138` 给每个任务类型 1 或 2 个可选单元：`types = [tuple(rng.sample(cand, min(len(cand), rng.choice([1, 2])))) ...]`。
- `ma.menu` 对每个选项 `for oi, u in enumerate(ctx.types[ti])`（`ma.py:212`）分别生成 LP/R/D 项。`choose`（`ma_d1.py:241–254`）在请求者信息集上选一项。
- 所选单元 $u$ 作为 `(u, o)` 的一部分可见（`ma_d1.py:266`）。
- 导出的 `option_unit` 列记录了它。
- **局限：** 这些"选项"本身是受保护单元，不是"多个都合法、内容各异的教学示例"。选择是 I 可测的（推论 G0 覆盖）。**没有**"按隐藏内容挑示例"的代码或实验。

**宿主运行时（已实现，但只有组合侧）：**
- `ReleaseGate.select_and_reserve`（`release_gate.py:187–225`、`308–353`）在多个 `Candidate` 中按效用减价格排序，取最高者。
- 可接受集由 `_coalition_allows` 按**实际持有**（`store.holders_of`）决定。
- 所以被选候选随他人持有变化，是 (P2) 意义下读 $D$ 实际持有的闸门。
- 没有概率模型。被选候选的文本差异就是 C3 观察。

**判定：** 只在数学上可表达。
- 写法：示例 $i$ 是候选 $a_i$，核 $M_{a_i}(o\mid y)=\sum_c K_i(c\mid y)\mathbf 1[f(c,i)=o]$。
- 选择规则 $\gamma_t$ 取值于 $\{a_1,\dots,a_n\}$。推广引理 G（`LEMMA_G_GENERAL.md`）直接覆盖。
- 宿主路径要计入概率侧，需要两件事：
  - (i) 把"所选候选的标识或可区分的文本特征"作为 C3 观察登记；
  - (ii) 候选集可回放（sec4.tex:67 指出宿主上候选由 LLM 生成，前提一未验证）。

**最小反例（`lemma_g_general_check.py` B1/B2）：**
- 两个公开常量示例 e1、e2，各自单独认证（后验 = 先验 1/2）。闸门按隐藏状态选 e1，后验为 1。
- 若两示例渲染相同（B1h），后验仍是 1/2：泄露的单位是**核**，不是决策标签。

### 2.6 结构化统计反馈（班级通过人数、汇总）

**教育 P1（已实现，离线精确）：**
- `a1` = Z 提交前班级通过人数，`a1z` = 提交后（`edu_assets.py:152–153`）。它们是多分量求和单元（DESIGN_EDU_P1 §3 "X6"）。
- E2：A 收 `a1`，B 收 `a1z`（`edu_assets.py:192–193`），联盟 {A,B} 作差得到 passed(Z)。
- 结果（$\tau=0.75$，`RESULT_EDU_P1.md` §3 表）：
  - B0–B3 推断越界率 1.000，500/500 个实例；
  - IMM/OPD/SEQ_CP 为 0，安全任务成功率 0.720。
- E3 是耦合版本。
- **数据来源：** 通过集合是登记的模拟规则（DESIGN_EDU_P1 §2），不是真实课程统计。

**有限 D1/DS 与宿主：** 没有统计单元。

**数据依赖的发布规则（只在数学上可表达）：**
- 例如"人数 < 阈值则抑制"的小格抑制。它要么写成一个复合核（发布规则本身是 $y$ 的函数），要么写成"闸门读他人记录"。
- 现有代码只有"发布确定统计值"或 LP 随机化，没有阈值抑制规则。
- 反例 B3（见 `LEMMA_G_GENERAL.md` §5.3）：带噪计数单独认证通过（最大后验 5/7 ≤ 3/4），加上抑制规则后，抑制分支后验为 1。

### 2.7 多轮及跨接收者联合观察

**已实现：**
- **多轮：** $H=5$（`ab_exp.py:35`）。
- **全部规模 ≤ k 的联盟视图：** `md.py:63` `views = [c for r in range(1, k + 1) ...]`；`ma.run(seed, N=3, k=2)`（`ma.py:452`）。
- **逐步、逐分支的相对阈值审计：** `ma.audit`（`ma.py:379–427`）、`ma_d1.audit_exact`。
- **hostinf：** S-P、S-J、S-3 场景的 A、B、A+B 视图（`run_hostinf.py:64–71`），v18 导出 `coalition_size` 列（680 个按策略后验的视图行与冻结枚举表一致）。
- **教育 P1 E2：** 跨接收者差分，见 §2.6。

**需要新增观察信道：一次输出、多个接收者（广播，例如班级公告、共享看板、群聊消息）。**
- 模型每步只有一个请求者 $r_t$，只有含 $r_t$ 的视图更新（(F1)；`md.py:8` 的注释原文是 "An output to requester i is observed by every view containing i"）。
- 广播要求的是：每步有一个接收集合 $R_t$，凡 $C\cap R_t\neq\varnothing$ 的视图都更新。
- **"对请求者 I 可测"对其他接收者不再是可模拟的。** 最小反例 B4（`LEMMA_G_GENERAL.md` §5.4）：
  - 教师 T 的信息集确定 $S$，公告按 T 的信息集选 e1/e2，学生 A 同时看到；
  - A 的后验为 1，$k=1$、$k=2$ 都越界；
  - 改为按接收者信息集的交（共同知识）决定，则安全。
- **需要加：**
  - (i) 观察事件带接收集合 $R_t$；
  - (ii) 视图键改为 $C\cap R_s\neq\varnothing$；
  - (iii) 决策须对 $\bigwedge_{j\in R_t}\mathfrak F_j$ 可测，或者对每个接收者 $j$ 满足推广引理的 (P2′)–(P4′)；
  - (iv) 认证覆盖所有含任一接收者的视图。

**范围外：** $\lvert C\rvert>k$ 的联盟（S-3 的三人联盟只在组合侧报告）。

---

## 3. 需要新增的观察信道（汇总）

| 需求 | 涉及反馈 | 要加什么 | 现有最近的替代 |
|---|---|---|---|
| 内容生成核 | 1、3（自由文本、概括） | $K(c\mid y,\text{公开上下文})$ 的有限化，或交付边界的模板投影，以及可回放的生成（种子、模型、提示哈希） | B4 模板边界（`boundary.py` 规则 3） |
| 所选候选的可见标识 | 5（宿主多候选） | 把 `select_and_reserve` 选中的候选（或其可区分特征）登记为 C3 观察；候选集要对请求者信息集可测，并且可回放 | 有限模型的 $(u,o)$ 记录 |
| 多粒度降级菜单 | 3 | 多个 $\kappa_\ell$ 与对应 LP 列，以及认证 | 单一 `coarse_map` |
| 数据依赖的统计发布规则 | 6 | 把发布规则整体作为一个候选核认证（不能分开认证"发布"和"抑制"后再按数据拼接） | 教育 P1 的确定统计单元 |
| 广播 / 多接收者观察 | 7 | 观察事件带接收集合 $R_t$；视图键、认证与决策可测性按 $R_t$ 改写 | 无（模型假设 F1） |
| 元数据（C4） | 全部 | 若时延或格式随决策路径变化，要并入 $o$ | 论文列为 C4，代码中没有建模 |

---

## 4. 数据核对（本次只读）

| 数据 | 内容 | 本文用途 |
|---|---|---|
| `v18_probdist/finite/d1_branches.csv.gz` | D1 每视图每分支：`mechanism`、`option_unit`、`output_kind`、精确后验 | §0 第 1 问、§2.5 |
| `v18_probdist/finite/ds_menu_counterfactual.csv.gz` | DS 菜单反事实（含 `RAW_R` 等不受约束动作） | 内容 / 决策同属 $o$ 的旁证 |
| `v18_probdist/policy_audit/branches_*.csv.gz` | E-V1 按臂分支：`decision`、`branch_obs`（如 `0:1:X`） | 观察 = (步, 单元, 输出) |
| `hostinf/`、`v18_probdist/openmaic/` | B4 回执 `b4_steps.output`；按策略后验 680 行、枚举 204 行 | §2.1、§2.7 |
| `v21_edu_p1/RESULT_EDU_P1.md` | E2/E3/E4 结果 | §2.4、§2.6 |
