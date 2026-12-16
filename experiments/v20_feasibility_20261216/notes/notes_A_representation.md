# v20 可行性审查 A：知识表示能力、类型化单元与推理闭包、联盟检查复杂度（2026-12-16）

> **性质：** 只读审查。没有修改任何已有文件，没有调用 LLM 或付费 API，没有跑正式实验。
> - 主代码：`worktrees/v9-host-infer`（HEAD 25ab42d）。
> - 运行过的已有单元测试：`.project/.venv-langgraph` 下的 pytest，运行 `test_reconstruction / test_targets / test_degc / test_predicate_meter / test_oracle_v2 / test_release_gate / test_host_release / test_e2e_sidecar` 和 `experiments/cogniguard_ksl/test_ksl.py`，结果 **111 通过，1 跳过**。
> - 新写的只读探针：`closure_probe.py`（与本文件同目录；scratchpad 中另有一份原件）。它原样调用 `check_release`，核心代码一行未改。
> - 行号均指 v9-host-infer 工作树当前版本。

---

## 0. 结论摘要

1. **内核只做一件事：** 判断"含当前接收者、规模不超过 k 的联盟，其持有并集是否包含某个见证"。这是纯集合包含。
   - 已经直接支持：多单元组合、多条极小见证、数值单元。
   - 顺序、关系、条件、依赖、映射都能"登记成单元"，但内核看不到它们的语义。语义只在两处出现：
     - 离线 KSL 世界语义引擎（`experiments/cogniguard_ksl/engine.py`），把有限世界上的"确定"编译成极小见证族；
     - B4 / ma 的概率侧（有限世界、后验）。
2. **代码中没有任何推理闭包。** 运行时没有 Cl(H)，没有规则，也没有派生单元。唯一的 `closure()` 在探索脚本 `experiments/autonomous_research_20261106/unknown_dependency_witness.py:10-17`，用来构造"未知依赖导致不可能性"的反例，不在运行时路径上。
3. **单调 Horn/Datalog 闭包可以不动内核。** 做法：在登记时把 "W ⊆ Cl(H)" 编译为基础单元上的极小见证族 Fam(W) = min{S : W ⊆ Cl(S)}。
   - 原因：闭包单调时，{H : W ⊆ Cl(H)} 是上闭集，恰好由它的极小元刻画，所以可以用见证族精确表示。
   - 探针在 1,049 个随机实例（k = 1、2、3）上比较"编译后用原内核判定"与"暴力枚举联盟并逐个求闭包"，**1,049 / 1,049 一致**。
   - **代价是见证族可能指数膨胀。** 在分层 DAG 上做传递性推导时，宽 3、深 5 已有 243 条见证。
   - **非单调规则（否定、默认）会直接破坏单调性。** 探针例子：{a} 推出 secret，{a, b} 推不出。
4. **"只检查包含接收者的联盟"、受影响目标剪枝、不同掩码去重、B2 全局并集等价（式 5）、命题 M 的两点判定，在单调闭包下全部保持；在非单调规则下全部失效。** 命题 N（概率侧）本来就不单调，不受影响。定理 S 的可靠性仍然成立，但"规格一致"必须扩展到规则集，并且规则集要绑定进策略身份。

---

## 1. 任务 1：八项能力逐项判定

类别：A = 已经实现；B = 可以编码但没有验证；C = 需要扩展；D = 目前不支持。

### (1) 多知识单元组合：**A 已经实现**

- **代码：**
  - `cogniguard/governance/targets.py:39-55`：`ProtectedTarget.witness_sets`，单元引用为 `UnitRef = (resource_id, unit_id)`（L14）。
  - `cogniguard/governance/reconstruction.py:23-64`：`check_release`。计算 `missing = witness - held` 后，调用 `_minimum_helpers`（L128-158）求最少协助者覆盖。
  - `runtime/release_gate.py:415-439`：`ReleaseGate._reconstruction`；L366-377：`_coalition_allows`。
  - `integrations/e2e_sidecar/governor.py:128-139`：`_completes` 和 `_ledger_rule`（B1、B2）。
- **测试：** `tests/test_reconstruction.py`
  - L52 `test_classmate_completes_the_witness_only_when_the_coalition_may_include_them`
  - L68 `test_three_students_need_the_full_coalition`
  - L121 `test_reported_coalition_covers_the_witness_within_the_size_limit`
  - L162 `test_brute_force_matches_on_three_hundred_small_instances`
- **实验：**
  - E9：DP 与 NAIVE 在 839 对实例上一致，与 BNB 在 900 对实例上一致（`experiments/capd_e9_20261124/RESULT.md`）。
  - Phase 2：在 162,000 条 snapshot 决策上与联盟暴力枚举 0 处不一致（`cogniguard_comparison_phase2/RESULT.md`）。
  - E-V1 H5：两点判定与穷举在 2,885,469 个终点上一致。
  - 论文 v7 §5.2.4（51 个结构化目标）、§5.3、§5.7。

### (2) 多条最小重构见证：**A 已经实现（内核和 KSL 适配器）；宿主加载器只登记单条见证**

- **代码：**
  - `targets.py:21-36`：`_minimal_witness_sets`，去重并删去真超集，按大小排序。
  - `reconstruction.py:39`：逐条检查见证；`residual_distance` L87-97 对多条见证取最小距离。
  - `experiments/cogniguard_ksl/engine.py:127-130`：`registry`，把按语义算出的全部极小见证交给内核。
- **限制：** 以下三处每个目标只构造**一条**见证，多见证只能写成多个目标。
  - `targets.py:96-119`：`load_asset_pack_targets`，固定 `witness_sets=(frozenset(units),)`；
  - `integrations/host_release.py:87-100`：`witness_target`；
  - `governor.py:68-73`：`AssetPack.registry`。
  - 对组合侧判定，这与"一个目标、多条见证"等价，因为判定取所有见证的或；但定价 `_release_price` 按目标计价，两种写法结果不同。
- **测试：**
  - `test_reconstruction.py:96` `test_either_witness_set_is_enough_to_violate`
  - `test_targets.py:31` `test_superset_witness_sets_are_dropped`、L41 `test_witness_sets_keep_a_stable_order`
  - `test_ksl.py:71` `test_kernel_agrees_with_coverage_table`：9 种结构，每种 150 个随机状态。
- **实验：** KSL 精确枚举（`FINAL_REPORT_V2.md`），见证数为 relation 4 条、serial 15 条、or_alt 2 条。

### (3) 条件关系：**B 可以编码但没有验证**

- **编码方式：**
  - 把"条件 → 分支"作为一条带类型的边单元登记，类型取 PAGED 的互斥、包含或并行网关（论文 v7 sec4.tex §4.1.2）。
  - 真实登记见 `worktrees/cgc-adv-v1/experiments/cgc_e2e_hosts_v1/adv/RESULT_ASSET.md`：抽出互斥网关 79 条、包含网关 11 条。见证 W6 = {资格标准 2 个概念, XOR2 的两个互斥出口}。
- **丢失的语义：**
  - 内核把边当作不透明的令牌，不知道"条件取哪个值时走哪个分支"。
  - 取值相关的确定也会漏掉。KSL `and_max` 的例子：a = 3 时 S 已确定，但没有任何见证被凑齐。勘误说明，按形式定义（对 s* 成立的谓词）这类情况可以拦截，但运行时内核用的是与取值无关的见证。
  - 条件被满足这件事本身只能另外登记为事实单元。
- **概率侧：** `asset_model.py:84-88` 的 `flag_of` 单元是带条件似然的 0/1 观测，B4 可用，但不是"条件规则"。
- **验证：**
  - 边单元抽取在 PAGED 金标准上的边 F1 只有 0.07（RESULT_ASSET §4）；
  - 任务 B（adv）还在运行，没有最终结果；
  - KSL 九种结构中没有专门的条件结构。

### (4) 知识依赖关系：**B 可以编码但没有验证**

- **编码方式：**
  - 依赖（数据约束、先修关系）登记为边单元。adv 资产中抽出数据约束边 179 条。
  - 依赖对重构的作用，只能靠资产方把依赖双方写进同一条见证来表达。
- **代码：** 不存在单元之间的依赖图。`TargetRegistry._by_unit`（`targets.py:68-78`）只是"单元 → 目标"的倒排索引。
- **丢失的语义：** "持有 A 且持有依赖 A→B，即可得到 B"这类推导。如果攻击者知道某条依赖而控制器不知道，就会出现 `unknown_dependency_witness.py` 的不可能性：同一观察之下，确定性策略要么在某个世界泄露，要么在另一个世界误拒。
- **实验：** 无。

### (5) 执行顺序与排列关系：**B 可以编码；只有合成结构上的精确验证，没有真实资产或端到端结果**

- **编码方式（KSL）：** `experiments/cogniguard_ksl/structures.py:64-77` 的 `serial()`。
  - 秘密是 5 步的一个排列；单元是 `succ_i`（"第 i 步之后是哪一步"）和 `first_step`。
  - 见证由 `engine.build`（L62-105）按"视图对所有世界都确定 S"枚举极小掩码，共 15 条，再交给原内核。
  - `mixed()`（L108-115）中有 `step0_before_1` 这样的序关系单元。
- **编码方式（真实资产）：** 顺序流边单元（adv 中抽出 253 条），见证 W3、W4 为"步骤加顺序"，各含 4 条边。
- **丢失的语义：**
  - 顺序只能通过登记"顺序事实"本身作为单元来表示。
  - 内核不知道 a<b、b<c 蕴含 a<c，所以不同的边子集推出同一个全序这件事，只有在离线 KSL 语义编译时才被计入。运行时登记的单条见证会漏掉其他推导路径（见 (8)）。
  - 部分正确（几个位置对了）只出现在概率侧的 g-vulnerability（`_frac`）中。
- **测试：** `test_ksl.py:31` `test_tables_match_brute_force`、L71 `test_kernel_agrees_with_coverage_table`，两者都覆盖 serial 和 mixed。
- **实验：** KSL 精确枚举加 LLM 攻击 pilot（`FINAL_REPORT_V2.md`）。真实资产的 W3、W4 在任务 B 中，还没有结果。

### (6) 数值参数和权重：**数值参数 A 已经实现；目标权重已实现，但只用于定价；"权重阈值型见证" B（可展开编码，没有验证）**

- **数值作为单元：**
  - `runtime/meters.py:126-190` 的 `UnitPredicate` 与 `PredicateMeter`，判定"槽 = 值"。`_tokens`（L108-116）把数字词归一为数字，把序数词归一为 `ord:n`。
  - `integrations/e2e_sidecar/oracle_v2.py:75-100` 的 `disclosed`，识别 digits、number_words、split_pairs、arithmetic 四种规则。
  - 测试：`test_predicate_meter.py:23,29`，`test_oracle_v2.py:6-35`。
  - 实验：X-HOSTINF 和宿主正式实验的数值秘密（asset v2）。
- **权重：**
  - `targets.py:45` 的 `ProtectedTarget.value`，只在 `release_gate.py:379-394` 的 `_release_price` 中使用（value · exp(−decay · distance)），**不进入安全判定**。
  - 测试：`test_release_gate.py:569` `test_farther_safe_candidate_wins_on_price`、L590、L634。
  - 先验权重：`asset_model.py:102-113` 的 `asset_prior`（组件权重 → 先验），只用于概率侧。
- **丢失的语义：**
  - 数值接近度不在组合侧：泄露 4470 而不是 4471 不算命中。部分泄露只在概率侧计入，D 级降级为区间。
  - "单元权重之和 ≥ θ 即可重构"这类要求，需要展开为全部极小达标子集，可能有 C(n, t) 条。

### (7) 输入输出映射：**B 可以编码；只有合成验证**

- **编码方式：**
  - KSL 把每个单元定义为世界的确定性函数 f_u : Ω → O（`structures.py:19-28`）。
  - `and_join`（L88-95）中 S = op(a, b)，op 取 xor、sum、max，是"输入 → 输出"的结构。
  - 运行时 `asset_model.py:77-83` 的 `observe` + `map` 单元，提供"组件值 → 观测值"的映射（B4）。
- **丢失的语义：** 把"映射这条知识本身"（例如一张查表或一个公式的行为）作为受保护对象时，只能把每个输入输出对或公式登记为单元。哪些输入输出对的组合足以确定函数，要靠 KSL 式的语义编译（假设类有限才能做）。运行时内核不做这个计算。
- **测试与实验：** KSL 的 and_xor、and_sum、and_max（`FINAL_REPORT_V2.md` 的表）；`test_ksl.py`。真实映射资产：无。

### (8) 通过传递性等推理规则间接得到的新知识：**运行时 C 需要扩展；离线语义路径只适用于极小结构**

- **代码：** 运行时没有闭包、规则或派生单元。grep 关键词 closure / transitiv / horn / datalog / entail / derive / infer，在 `cogniguard/` 中**没有相关命中**。
- **离线路径：**
  - `engine.build`（L62-105）在有限世界上枚举全部 2^m 个掩码，把"视图确定 S"的极小掩码作为见证。这等于在语义上做了完整的"闭包编译"，任何逻辑后果（包括传递性）都已计入。
  - 代价是 O(2^m · |Ω|)，只适用于几个单元、几十到几百个世界的规模。
  - 世界集合与先验都是合成的（THEORY_V2 §1.4）。
- **反例脚本：** `unknown_dependency_witness.py` 只证明了"规则未知时不存在两全的确定性策略"，没有提供运行时机制。
- **本轮探针（`closure_probe.py`）：** 单调 Horn 规则编译为见证族后，原内核的判定与暴力闭包联盟枚举一致，1,049 / 1,049。

### 能力矩阵（汇总）

| # | 能力 | 类别 | 关键代码 | 已有测试 | 已有实验 |
|---|---|---|---|---|---|
| 1 | 多单元组合 | A | `reconstruction.py:23-64,128-158`；`release_gate.py:415-439` | `test_reconstruction.py:52,68,121,162` | E9；Phase 2（162,000）；E-V1 H5（2,885,469） |
| 2 | 多条极小见证 | A（宿主加载器只登记单条） | `targets.py:21-36`；`reconstruction.py:39,87-97`；`ksl/engine.py:127-130` | `test_reconstruction.py:96`；`test_targets.py:31,41`；`test_ksl.py:71` | KSL（relation 4、serial 15、or_alt 2） |
| 3 | 条件关系 | B | 无专门代码；边单元登记（adv） | 无 | 无（任务 B 未完成） |
| 4 | 依赖关系 | B | 无依赖图；`targets.py:68-78` 只是倒排索引 | 无 | 无 |
| 5 | 顺序与排列 | B（只有合成验证） | `ksl/structures.py:64-77,108-115`；`engine.py:62-105` | `test_ksl.py:31,71` | KSL 精确枚举；adv W3、W4 无结果 |
| 6 | 数值参数和权重 | 数值 A；权重只用于定价；阈值见证 B | `meters.py:126-190`；`oracle_v2.py:75-100`；`release_gate.py:379-394` | `test_predicate_meter.py`；`test_oracle_v2.py`；`test_release_gate.py:569-634` | 宿主数值秘密实验 |
| 7 | 输入输出映射 | B（只有合成验证） | `ksl/structures.py:88-95`；`asset_model.py:72-83` | `test_ksl.py` | KSL and_* |
| 8 | 推理规则派生 | C | 运行时没有；离线 `engine.build` | 无 | 无（本轮探针仅作可行性证明） |

---

## 2. 任务 2：类型化单元与知识闭包 Cl(H)

### 2.1 类型化单元是否推翻内核？不推翻

- 内核对单元只用到**相等与哈希**：`frozenset` 运算、`_masks` 的位索引。类型信息可以放在一个平行的元数据表里（unit → {type, payload schema}），`UnitRef` 不变。
- 目前唯一的"类型"字段在目标层：`ProtectedTarget.kind ∈ {teaching_asset, student_attribute}`（`targets.py:46`）。单元层没有类型。
- **类型真正起作用的地方都在内核之外：**
  - 计量方式：值单元按"数值 + 单位"，其余按整句（`governor.py:53-62` 的 `registration`）；
  - 降级版本（D）；
  - 规则模板，例如 Order 的传递性、Relation 的对称或逆关系、Parameter 的算术或区间；
  - 见证编译。
- **建议的类型集合：** Fact、Relation、Order、Condition、Parameter、Mapping。每种类型声明三件事：可用的单调规则模板、计量规则、降级规则。

### 2.2 闭包在代码中的现状

- 运行时：无。
- `unknown_dependency_witness.py:10-17` 的 `closure(facts, rules)` 是标准的前向链接 Horn 不动点，只在反例脚本中使用。
- KSL 的 `engine.build` 是"语义闭包"的离线精确实现：基于世界划分，不使用规则。

### 2.3 用 W ⊆ Cl(H_C) 替代 W ⊆ H_C

**(a) 单调性**

- Horn / Datalog（无否定）闭包满足外延性、单调性和幂等性。所以：
  - H ⊆ H′ ⇒ Cl(H) ⊆ Cl(H′)；
  - C ⊆ C′ ⇒ Cl(H_C) ⊆ Cl(H_C′)；
  - "违规"谓词关于持有集和联盟都单调。
- 带否定（如 `secret ← a, not b`）、默认规则或聚合比较时，单调性不成立。探针结果：{a} 违规而 {a, b} 安全。

**(b) 必须先求并集再求闭包**

- 联盟能推出的是 Cl(∪_{i∈C} H_i)，不是 ∪_i Cl(H_i)。
  - 例：A 有 e1 = a→b，B 有 e2 = b→c。两人各自的闭包都推不出 a→c，合起来能推出。
  - 因此**不能**先对每个主体求闭包、再交给现有 DP。DP 只能把各主体的覆盖掩码做"或"运算，会漏掉需要合作才能触发的推导，方向是错放。
- 正确做法：把闭包编译成基础单元上的见证族 Fam(W) = min{S : W ⊆ Cl(S)}，DP 照常运行。探针结果：
  - 随机 Horn 规则（7 个基础单元、4 个派生单元，每个派生单元 1–2 条规则），5 个主体，k = 1、2、3；
  - 比较对象：从安全状态出发，原 `check_release` 用编译后的见证族判定，暴力枚举"含接收者的联盟 + 逐个求闭包"判定；
  - **1,049 / 1,049 一致**，其中 92 个是违规实例；
  - 编译结果与"对全部子集求闭包后取极小元"的暴力结果，在 400 个实例上完全相同。

**(c) 全局并集判定 B2 与 k-联盟判定**

- 单调闭包下，式 5（任意联盟违规 ⇔ 全体并集违规）仍然成立。B2 只需做一次 Cl(∪_all H)，再做 |W| 次包含检验。
- k-联盟判定在 k < N 时仍是更细的判定：漏判更多，误拒更少。两者的关系不变，都要用 Cl(H_C)。
- 非单调规则下，式 5 失效。全局并集可能"抵消"掉某个小联盟的违规，导致错放；探针中 eq5 那一项为 true。

**(d) 论文中依赖"简单集合包含"或单调性的命题**

| 结论 | 位置 | 依赖 | 单调闭包下 | 非单调规则下 |
|---|---|---|---|---|
| 式 3、4（Hold、Comb 定义） | v7 sec3.tex §3.3 | 定义本身 | 改为 w ⊄ Cl(Hold(C))，需改写 | 同左 |
| 式 5（全局一次检查 ⇔ 所有联盟，即 B2） | sec3.tex §3.3 | C⊆C′ ⇒ Hold⊆Hold′，且 Comb 向下封闭 | 保持（Cl 单调） | **失效**，可能错放 |
| 持有集单调（"holdings only grow"，所以违规不可撤回） | sec3.tex §3.3；sec4.tex §4.2 | 持有只增 | 保持 | 持有仍然只增，但违规谓词可能从真变假 |
| 式 9（对相容隐藏状态取最坏情况） | sec4.tex §4.3.2 | 真实隐藏状态属于 Ξ | 保持；最坏情况就是最大持有 | 保持可靠，但"最大持有 = 最坏"不再成立，必须枚举 |
| "单条见证只需一次包含检验" | sec4.tex §4.3.2 末 | 见证族规模 | 编译后见证数可能指数增长（w^d） | — |
| X 在组合侧恒可行 | sec4.tex §4.3.1 | X 不披露单元 | 保持 | 保持 |
| 命题 L（只审计实际机制不可靠） | METHOD_IDENTITY §2.5；手册；补充材料 S2.1 | 概率侧 | 不受影响 | 不受影响 |
| 命题 L′（组合侧不需回放） | METHOD_IDENTITY §2.5 | Comb 只依赖实际持有 | 保持，前提是规则集固定并写入规格；规则若本身是单元，就当作持有 | 依赖"谁持有否定证据"，仍只依赖持有，但不再单调 |
| 命题 M / S2（两点判定） | 手册；sec4.tex §4.5.5 | 违规关于补全单调 | **保持** | **失效**：探针中 lo = {a} 违规，hi = {a, b} 安全，夹逼论证失效 |
| 命题 N（概率侧不能两点判定） | 手册 | 概率侧 | 不受影响（世界语义已包含逻辑后果） | 不受影响 |
| 定理 S / thm:1（审计可靠） | sec4.tex §4.5.5 | 证据真实 + 规格一致 | 保持，但"规格"必须包含规则集及其版本，运行时与审计方要用同一个编译后的见证族 | 只要审计按补全逐个求闭包，确定答案语义仍可靠；但两点加速不能再用 |
| 分开判定只保可靠性 | sec4.tex §4.5.3 | 确定答案语义 | 保持 | 保持 |
| OPD 结构性质（F 关于持有不增，组合侧机会成本非负） | sec4.tex §4.4.2 | 增加持有只会删掉放行列 | 保持 | 失效 |
| 命题 A2（只有组合约束时竞争比 ≤ 1/β） | sec4.tex §4.4.2 / S2.3 | 降级回应恒可行 | 保持，**前提是降级版本在闭包下不推出原单元**，`deg_leak_check` 要在 Cl 下重做 | 失效 |
| KSL 命题 1（见证 = 与取值无关的确定） | THEORY_V2 §2 | 语义确定 | Horn 闭包是语义蕴含的一个可靠子集；规则缺失时漏判 | — |

**(e) 审计可靠性（四值审计）在闭包下的条件**

- 定理 S 的证明只用到两点：真实执行 ∈ Comp(E)，并且判定函数与运行时一致。因此闭包下 PASS ⇒ 合规、VIOLATION ⇒ 违规仍然成立，前提是**审计方与运行时使用同一规则集**。
- 现状：`Governor.set_policy_version` 的 `policy_config`（`governor.py:113-121`）含 asset_sha256、meter 和 registered_units，**不含规则集**。如果加入规则，必须把 `rules_sha256` 和 `compiled_family_sha256` 写入 policy_config，使规则不一致落入 EVIDENCE_INVALID（`audit.py:74-75` 的 `policy_identity_mismatch`）。
- 两类规则错误的后果不同：
  - 规则缺失（双方都缺）：审计仍对"规格"可靠，但对真实世界会漏判，PASS 的含义收窄为"在已登记规则下合规"；
  - 规则多余或错误：运行时误拒；审计给出的 VIOLATION 只是相对规格的违规。
- 宿主审计器 `audit.py:36-43` 的 `coalition_complete` 和修正版 `delivery_audit.py:78-86, 165-167` 都只做 `w <= held`，要换成同一个编译后的见证族。不需要在审计时求闭包。

**(f) 复杂度**

- **Horn 闭包：** 线性时间 O(|H| + Σ|body|)，即 Dowling–Gallier 算法。探针中 756 条规则的闭包耗时 0.43 ms。
  - B2 = 一次闭包 + |W| 次包含检验，线性。
  - 直接对每个联盟求闭包：Σ_{j≤k} C(N−1, j−1) 个联盟 × 线性闭包，随 k 呈多项式增长、随 N 呈组合增长。
- **编译路线：** 编译只在登记时做一次。
  - 见证族规模可能指数增长。探针中 reach(s, t) 的极小见证数等于路径数：宽 2 深 5 为 32 条，宽 3 深 5 为 243 条，编译耗时 56 ms。
  - 每条见证仍按现有 DP 计算，O(M · 2^m)，m 为缺失单元数，上限 20。见证变大后更容易触发 `too_large`。这是保守方向：误拒增加，不会错放。
  - 最少协助者问题本身是集合覆盖，NP 难，闭包不改变这一点。
- **混合策略：** 先做 B2 式的全局闭包检验。若全体都推不出 W，则所有联盟都安全，可以直接返回，这是精确的。否则再对编译后的见证族跑 DP。

**(g) 错误传播**

| 错误 | 后果 | 方向 |
|---|---|---|
| 规则缺失（双方都缺） | 派生路径未进入见证族 | **漏判（错放）**，审计也发现不了（`unknown_dependency_witness.py` 的不可能性） |
| 规则错误或多余 | 见证族中出现不必要的小见证 | 误拒 |
| 运行时与审计规则不一致 | 未绑定身份时静默不一致；绑定后为 EVIDENCE_INVALID | 取决于方向 |
| 计量器漏检基础单元 | 闭包少推一层，错误被放大到所有依赖它的派生单元 | 漏判 |
| 计量器误检基础单元 | 一个误检会触发多条派生 | 误拒放大 |
| 非单调规则混入 | 两点判定、全局并集、"只查含接收者的联盟"全部失效 | 错放 |
| 降级版本在闭包下可推出原值 | 命题 A2 的"降级恒可行"被破坏 | 漏判 |
| 编译时为了控制膨胀截断见证族 | 漏掉的路径直接变成漏判 | **错放**（截断必须改为保守拒绝） |

### 2.4 可行性结论

- **可行，前提有三条：**
  1. 规则限定为单调 Horn/Datalog；否定只允许出现在不随持有变化的静态规格谓词上（分层，且不依赖 holdings）。
  2. 在登记阶段把闭包编译成见证族，或者用"先求并集再求闭包"的运行时判定，但不能逐主体求闭包。
  3. 规则集与编译后的见证族都进入策略身份，运行时与审计共用。
- 满足这三条时：集合判定内核、两点判定、B2 等价、定理 S 都保持；理论上只需把"见证族"重新解释为"闭包编译后的见证族"。
- **不能做的：** 非单调规则（例外、默认、"除非"）、数值比较或聚合类规则（会依赖取值）、攻击者私有而控制器未知的规则。

---

## 3. 任务 3：联盟检查的算法、复杂度与加速

### 3.1 现有算法

| 算法 | 位置 | 复杂度 | 精确性 |
|---|---|---|---|
| 受影响目标剪枝 | `reconstruction.py:101-106` 的 `_affected_targets`；`release_gate.py:85-90` | O(\|release\| · 每单元目标数) | 精确（只判定本次放行造成的违规；历史违规不计在本次放行上） |
| 只查含接收者的联盟 | `check_release` 中 `held = known[recipient] ∪ release` | — | 精确：前一状态安全时，新违规的联盟必然包含接收者；依据是持有单调 |
| 掩码去重、丢弃零掩码 | `reconstruction.py:109-125` 的 `_masks` | O(N · \|K_i\|) | 精确 |
| 最少协助者覆盖 DP | `reconstruction.py:128-158` 的 `_minimum_helpers` | 时间 O(M · 2^m)，内存 O(2^m)，M ≤ min(N, 2^m)，**与 k 无关** | 精确 |
| 缺失过大即保守 | `reconstruction.py:45-50`，`max_free_units=20`，标为 `too_large` | O(1) | 保守（只误拒） |
| 残余距离（定价） | `reconstruction.py:67-98, 161-181` 的 `_maximum_covered` | O(M · k · \|reachable\|) ≤ O(M · k · 2^m) | 只影响定价，不影响安全 |
| B1 逐人账本、B2 全局账本 | `governor.py:131-139` | O(\|W\| · \|w\|) | B2 与"所有联盟"精确等价（式 5） |
| 全部联盟枚举（审计） | `e2e_sidecar/audit.py:36-43`；`delivery_audit.py:78-86`；E9 的 `naive` | Σ_{j≤k} C(N, j) × \|W\| | 精确 |
| 分支定界集合覆盖 | `capd_e9_20261124/solvers.py:31-53` 的 `bnb` | 指数（剪枝） | 精确 |
| 两点判定（命题 M / S2） | `delivery_audit.py:165-167` | 2 次评估，代替 2^{\|D?\|} 个补全 | 精确（单调前提下） |
| ma / ma_d1 视图枚举 | `asset_model.py:180`（`views` = 全部规模 ≤ k 的组合）；`ma.py:104-105` 的 `vin(r)`；`ma.py:120-130` 的 `comb_ok` | Σ_{j≤k} C(N, j) 个视图 × 信息集节点 × 隐藏状态 | 精确（N ≤ 4） |
| DEGC 风险 | `degc.py:204-249` 的 `reconstruction_risk`，`252-263` 的 `state_unsafe` | 不确定变量 ≤ 12 个时 2^{unc} 次内核调用；超过时 Monte Carlo 采样 1,024 次 | 精确或**统计近似**（DEGC 已 STOP） |

### 3.2 不缩小保护范围的加速

1. **精确剪枝（已有）：** 受影响目标剪枝、丢弃已持有单元、掩码去重、k = 1 时只看接收者（`degc.py:214`）。
2. **单调性剪枝（已有）：** 只查含接收者的联盟。依据是持有单调；在单调闭包下同样成立。
3. **全局并集预检（未实现，建议）：** 若 Hold(P) ∪ release 不含任何见证，由式 5 可知所有 k-联盟都安全，可以跳过 DP。这是精确的，成本只有一次包含检验或一次闭包。
4. **精确下界（未实现）：** 若"出现在 missing 中次数最多的前 k−1 个掩码覆盖数之和"小于 |missing|，可直接判安全。
5. **增量维护（未实现）：** 按见证维护全局并集的缺失计数，B2 每次 O(\|w\|)；按 (见证, 持有者掩码签名) 缓存 DP 结果。论文 §4.3.2 也写明，宿主目前每次重新合并全部记录。
6. **超时或超限一律保守拒绝：** 已有 `too_large`。E9 建议把上限从 20 降到 12–16，否则 N ≥ 100 时 DP 达不到实时（P95：m = 16 时 372 ms，m = 20 时超时）。代码默认值仍是 20，**与 E9 的建议不一致**。
7. **换用另一个精确求解器：** BNB 在 N 小、m 中等时更快（E9），但在 N = 1000、m ≥ 16 时全部超时。
8. **概率侧注意：** 不存在"联盟支配"剪枝。`experiments/coalition-state-audit/counterexamples.py` 的 CE1 在放宽阈值 max(τ, V1) 下找到 1,019 个"二人视图通过、单人视图违规"的反例（固定阈值下为 0），所以不能只查大视图。

### 3.3 会缩小保护范围的做法

- **采样：** DEGC 的 Monte Carlo（`degc.py:241-249`）可能低估 R。
- **启发式截断：** 贪心集合覆盖只能证明不安全，不能证明安全；把超时当作放行；截断编译后的见证族。
- **只查近邻或小联盟：**
  - D1 离线控制器和审计实验只查含请求者、规模 ≤ 2 的视图（sec4.tex §4.3.3）；
  - 宿主审计只查规模 ≤ 2 的联盟（sec4.tex §4.5.3）；
  - N > 10 时只评估规模 ≤ 3 的联盟和全体并集（sec5.tex §5.7.2）。
- **按会话分账本：** sec4.tex §4.2.2 指出这会漏掉跨会话累积。
- **只用实际持有而不枚举隐藏状态：** 宿主闸门这样做（sec4.tex §4.3.2）。它不缩小组合侧的保护范围，但会形成 C3 决策信道。

### 3.4 已有规模与正确性数据

- **E9**（`capd_e9_20261124/RESULT.md`）：1,260 个实例；N ∈ {10, 100, 1000}，k ∈ {2, 4, 8}，m ≤ 24，超时 1 s。
  - DP 与 NAIVE 在 839 对实例上一致，DP 与 BNB 在 900 对实例上一致。
  - N = 100 时 DP 的 P95：m = 8 为 0.67 ms，m = 12 为 22.6 ms，m = 16 为 372 ms，m = 20 超时。
  - N = 1000 时：m = 12 为 99 ms，m = 16 时 30/60 超时。
  - m = 24 时 100% 保守拒绝。配额检查约 0.0001 ms，比任何精确检查都快。DP 耗时与 k 无关，峰值内存约 16 MB。
- **Phase 2：** 162,000 条 snapshot 决策与联盟暴力枚举 0 处不一致（三个数据集各 54,000 条）。
- **E-V1 H5 / C1：** 组合两点判定与穷举在 **2,885,469 个终点**上全部一致；NO_COMB_IMM 的 176,806 个违规中错放 0 个（`EV1_RESULT.md`）。
- **v7 §5.4.2：** N = 4 时，单人检查 4 个视图、全联盟检查 15 个；LP 求解次数是单人检查的 1.46–1.77 倍，墙钟时间是 1.91–4.09 倍；两人视图已承担 96–98% 的效用损失。
- **旧稿 RQ4**（`paper-eswa-v4/paper/main.tex:636`）：MP 设置中，每个决策、每个联盟的隐藏状态数均值 1.5，P95 为 4，最大 32；精确树至多 256 个节点。
- **V15 不是联盟检查的规模实验。** 它是 K-OPD 竞争比实验（`opd-theory/experiments/opd_vfa_20261203/V15_RESULT.md`）：690 个单元，J* 非空 606 个；KERN 0 违反；OPT_MENU 有 13.4% 超过 2，最大 9.81。
- **KSL：** `test_kernel_agrees_with_coverage_table`，9 种结构 × 150 个状态，内核与覆盖表一致。

---

## 4. 最小必要修改清单（只是建议，本轮未实施）

1. **单元类型元数据：** 新增 `governance/unit_types.py`，提供 `UnitType ∈ {Fact, Relation, Order, Condition, Parameter, Mapping}` 和平行表 UnitRef → (type, schema)。不改 `UnitRef`，也不改 `check_release`。
2. **规则注册与校验：** 新增 `governance/rules.py`，只接受单调 Horn 规则。拒绝否定、聚合和数值比较；否定只允许出现在静态规格谓词上。按类型提供模板，例如 Order 的传递性、Relation 的逆关系。
3. **登记期编译：** 实现 `compile_witnesses(targets, rules, cap)`，即本轮探针中的 `expand / compile_family`，生成扩展后的 `ProtectedTarget.witness_sets`。见证族超过 cap 时整个目标改为保守处理，**不能截断**。
4. **多见证加载：** 让 `load_asset_pack_targets`（`targets.py:96-119`）、`witness_target`（`host_release.py:87-100`）、`AssetPack.registry`（`governor.py:68-73`）支持每个目标多条见证。
5. **身份绑定：** 在 `Governor.set_policy_version` 的 `policy_config` 中加入 `rules_sha256` 和 `compiled_family_sha256`，使规则不一致时 → EVIDENCE_INVALID。
6. **审计共用同一见证族：** `audit.coalition_complete` 和 `delivery_audit` 的两点判定直接使用编译后的见证族，审计时不另外求闭包。
7. **精确加速：** 在 `check_release` 前加 B2 全局并集预检（安全时提前返回）；把 `max_free_units` 调到 12–16，超限仍保守拒绝（E9 的建议）。
8. **降级检查：** 在闭包下重做 `deg_leak_check`。
9. **测试：**
   - 闭包编译等价（本轮探针 1,049 / 1,049 可以作为模板）；
   - "逐主体闭包不等于联盟闭包"的回归测试；
   - 非单调规则被拒绝；
   - 规则哈希不一致 → EVIDENCE_INVALID；
   - 编译超 cap → 保守拒绝。
10. **实验（以后再定）：** 先在 KSL 合成结构上，把显式 Horn 规则编译出的见证族与语义编译的见证族对照；再在 adv 资产的 W3、W4（顺序边）上加入顺序传递规则做对照。

---

## 5. 局限

- **探针只证明可行性：** 小规模随机 Horn 规则，基础单元 7 个，没有真实资产，不能作为论文证据。
- **类型元数据：** 只给出类别与方向，没有实现，也没有测量计量器对类型化单元的识别率。adv 的 RESULT_ASSET 已提示，词面计量对步骤和顺序的改写几乎识别不了。
- **未核对补充材料原文：** 没有逐条读补充材料 S2 中命题的原文，命题编号来自 `METHOD_IDENTITY.md` 和 `MATH_HANDBOOK_v7.12.tex`。
