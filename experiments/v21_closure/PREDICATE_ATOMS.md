# PREDICATE_ATOMS：知识单元的统一谓词原子表示

日期：2026-12-16　分支：exp/v21-p0p1（HEAD b2b21bf）　本文件只做文档工作，不修改任何代码。

## 1. 表示

知识单元统一写成一个基础（ground）谓词原子

    u_j = p_j(a_1, …, a_r)，r ≥ 0，其中 p_j 是谓词符号，a_i 是常量（实体、取值或数值字面量）。

本文**不**采用 Fact、Relation、Order、Condition、Parameter、Mapping 六类固定分类。属性、依赖、顺序、映射、参数只是同一表示下的几个常见例子（见 §4）。差别只在于谓词的元数和论元含义，在判定层面没有区别。

规则统一写成有限的正 Horn 子句 `h ← b_1 ∧ … ∧ b_m`，各原子都是基础原子；一阶规则在有限域上做 grounding。持有集合 H 是基础原子的有限集合，可推出的内容是最小 Herbrand 模型 Cl(H)。受保护目标是原子集合 W，或者更一般地，是原子上的单调 DNF，即见证族。联盟 C 重构目标的条件是 W ⊆ Cl(H_C)，其中 H_C = ∪_{a∈C} H_a。

## 2. 文献核实（2026-12-16 打开 W3C 页面逐项核对）

| 文献 | 核实结果 | 与本文表示的对应 |
|---|---|---|
| **RDF 1.1 Concepts and Abstract Syntax**，W3C Recommendation，**2014-02-25**。编辑：Richard Cyganiak（DERI, NUI Galway）、David Wood（3 Round Stones）、Markus Lanthaler（Graz University of Technology）；前任编辑：Graham Klyne、Jeremy J. Carroll、Brian McBride。https://www.w3.org/TR/rdf11-concepts/ | 三元组由 subject（IRI 或空白节点）、predicate（IRI）、object（IRI、字面量或空白节点）组成；"An RDF graph is a set of RDF triples."；规范把 predicate 表示的 property 描述为可视作二元关系，断言一个三元组即断言该关系在 subject 与 object 之间成立。 | 三元组 (s, p, o) 就是**二元**谓词原子 p(s, o)。RDF 图对应基础原子的有限集合，即本文的 H。三元及以上的关系，RDF 只能借助辅助节点（空白节点）拆成多条三元组来表达；本文的 n 元原子可以直接写。 |
| **OWL 2 Web Ontology Language Primer (Second Edition)**，W3C Recommendation，**2012-12-11**。编辑：Pascal Hitzler、Markus Krötzsch、Bijan Parsia、Peter F. Patel-Schneider、Sebastian Rudolph。https://www.w3.org/TR/owl2-primer/ | 类断言 `ClassAssertion( :Person :Mary )`；对象属性断言 `ObjectPropertyAssertion( :hasWife :John :Mary )`；数据属性断言 `DataPropertyAssertion( :hasAge :John "51"^^xsd:integer )`。 | 类断言对应**一元**原子 Person(Mary)，对象属性断言和数据属性断言对应**二元**原子 hasWife(John, Mary) 和 hasAge(John, 51)。OWL 的公理层（类构造子等）在一般情形下超出 Horn 规则，本文不使用这一层。 |
| **RIF Basic Logic Dialect**，W3C Recommendation，**2010-06-22**（https://www.w3.org/TR/2010/REC-rif-bld-20100622/）；**Second Edition**，W3C Recommendation，**2013-02-05**（https://www.w3.org/TR/rif-bld/，页面说明正文与前一版相比没有改动）。两版编辑均为 Harold Boley（National Research Council Canada）、Michael Kifer（State University of New York at Stony Brook）。 | 原子公式包括：位置项 t(t1 … tn)（文中说它们对应一阶逻辑通常的项和原子公式）、命名参数项 t(s1->v1 … sn->vn)、frame t[p1->v1 … pn->vn]、成员关系 t#s、子类关系 t##s、等式 t=s。规则写作 φ :- ψ：结论 φ 是原子公式或原子公式的合取；条件 ψ 可以用 And、Or、Exists 组合。文中称其对应 "definite Horn rules with equality"，并明确说明 RIF-BLD 不支持否定。 | 位置项原子 p(t1…tn) 就是本文的 **n 元**原子 p_j(a_1…a_r)。frame o[a1->v1 … an->vn] 可以拆成二元原子的合取 a1(o,v1) ∧ … ∧ an(o,vn)；成员关系 t#s 对应一元原子 s(t)。本文的规则是 RIF-BLD 的一个子集：无函数项、无等式、有限 ground，也就是 Datalog；规则条件里的 Or 可以拆成多条规则。RIF-BLD 的项语法允许嵌套位置项，一般情形下 Herbrand 宇宙不保证有限，因此本文明确限定为有限 ground 的情形。 |

结论：RDF 三元组是二元原子的特例，OWL 断言是一元或二元原子的特例，RIF-BLD 直接提供 n 元原子、frame 和正 Horn 规则。`u_j = p_j(a_1,…,a_r)` 加上正 Horn 规则这一写法，与三者的公共子集一致，没有引入新的逻辑。

## 3. 与现有实现的映射（逐文件核对）

| 形式化对象 | 现有实现（文件：符号） | 是否一致 / 说明 |
|---|---|---|
| 原子 u_j = p_j(a_1…a_r) | `governance/targets.py: UnitRef = tuple[str, str]`，即 `(resource_id, unit_id)`；`host_release.RegisteredUnit(resource_id, unit_id, text)` | **不一致（命题原子）**。现有单元是不透明的字符串对，没有谓词符号，也没有论元结构，等价于一个以 unit_id 命名的 0 元原子。p_j 和 a_i 只出现在自然语言 `text` 或 `register` 字段里，判定内核看不到。 |
| 原子的内容与表面形式 | `runtime/meters.py: UnitContentStore`（单元文本）、`UnitPredicate(slot_aliases, value_aliases)` 与 `UnitPredicateStore` | **部分一致**。`UnitPredicate` 是"slot = value"形式，对应主体隐含的二元原子 slot(·, value)。它只有两个槽位，r ≥ 3 的原子（映射、带单位的参数）只能把多余论元塞进别名。 |
| "文本 t 满足或泄露原子 u"（satisfied_by） | 代码中**没有** `satisfied_by` 函数（`grep -rn satisfied_by cogniguard` 无结果）。等价接口是 `governance/meter.py: DisclosureMeter.measure(text, candidate_units) -> Measurement.units`：u 属于 `measure(t).units` 就视为 t 泄露了 u | **语义是"泄露"，不是"满足"**。计量器判断的是文本是否泄露了某个单元（是否包含它的内容），而不是逻辑上的 t ⊨ p(a…)。`LexicalMeter` 用 n-gram 覆盖率或最长公共子串比例判断；`PredicateMeter` 只要 slot 别名和 value 别名同时出现就判为泄露，有意不考虑词序和距离（A1，宁可多计）。 |
| 有向原子（顺序、依赖、映射） | `PredicateMeter` 不考虑词序 | **不一致**。"x 在 y 之前"和"y 在 x 之前"都会把 before(x,y) 判为已泄露。这种多计对安全方向是保守的，但原子的方向信息丢失了，所以 before(x,y) 和 before(y,x) 不能作为两个可区分的单元，分别交给同一个 PredicateMeter 计量。 |
| 数值参数原子 param(e, attr, v) | `e2e_sidecar/oracle_v2.py: disclosed(transcript, secrets: dict[unit_id, int])`；资产 v2 的单元字段 `secret`、`register: "4471 Hz"` | **部分一致**。Oracle 只看论元 v 能否从累计 transcript 中恢复（数字、英文数词、拆分对、算术式），不检查谓词或属性（例如 4471 是不是"截止频率"）。数值区间和近似值（如"约 4.5 kHz"）不在原子语义之内；正 Horn 规则也不包含数值比较。 |
| 持有集合 H_a | `reconstruction.check_release(..., knowledge: dict[name, frozenset[UnitRef]])`；ledger 的 `delivered_units()` | **一致**（基础原子的有限集合），但**不求闭包**。 |
| 释放 | `release_units` 集合 | 一致。 |
| 受保护目标与见证族 | `targets.ProtectedTarget.witness_sets: tuple[frozenset[UnitRef], ...]`，构造时经 `_minimal_witness_sets` 化为反链 | **一致**。见证族就是单调 DNF ∨_S ∧_{u∈S} u，与"W 的全部最小基础见证"同构。规则不在内核里：规则闭包需要在登记时编译成见证族（见 v21 闭包实验）。`load_asset_pack_targets`、`AssetPack.registry()` 和 `host_release.witness_target` 目前都只生成**单一**见证（一个目标对应一个单元集合）。 |
| 重构判定 | `check_release`：找一个包含接收者、规模 ≤ k 的联盟，覆盖某个见证 | 对显式见证族是精确的。只有把规则编译进见证族之后，结果才等于 ∃C: W ⊆ Cl(H_C)。v21 实验在 10,753 次判定上验证 (iii) = (ii)。 |
| B4 资产单元 | `e2e_sidecar/asset_model.py`：`{"unit_id","observe": component,"map"?}` / `{"flag_of": component,"likelihood"}` | **不是命题原子，而是随机变量**。`observe` 单元的取值是世界的函数 w ↦ w[j]（或 map[w[j]]），"泄露"指得知其真实取值，相当于原子 attr(c, v*)，其中 v* 未知且依赖于世界。`flag_of` 单元是带噪声的 0/1 观测，概率推断不能用正 Horn 规则表达。这部分属于概率目标，不在谓词原子与 Horn 闭包的框架之内。 |
| 网关判定入口 | `e2e_sidecar/governor.py`：B1/B2 使用 `_completes(held)`，即 `any(w <= held)`；B3 使用 `ReleaseGate` 调用 `check_release`；B4 使用 dual_gate | B1、B2、B3 都只做显式见证判定，没有规则闭包。 |

**不一致点汇总**
1. 现有单元是命题原子（0 元），p_j 和 a_i 只存在于文本中。要采用 n 元原子写法，需要在登记层给每个单元附加 `(predicate, args)` 元数据。判定内核本身不需要改，因为内核只需要原子的身份。
2. 判定用的是"泄露"语义（计量器的 measure），没有"满足"语义；也不存在 `satisfied_by`。论文中如果写成"文本满足原子"，应改成"计量器判定文本泄露原子"，并注明 A1 多计假设。
3. PredicateMeter 不区分论元顺序。有向原子之所以安全，是因为这种多计偏向保守，而不是因为计量器正确识别了方向。
4. 数值参数原子的 Oracle 只检查论元能否恢复，不检查谓词；近似值和区间不在范围内。
5. 规则闭包不在内核中。现有资产格式只有单一见证，派生重构要靠登记时编译出的见证族来覆盖；见证族超过上限时必须整体保守拒绝（见 RESULT_CLOSURE.md §5）。
6. B4 概率单元是随机变量，不是 Horn 原子，两套语义需要在论文中分开表述。

## 4. 编码示例（谓词原子形式 + 现有资产格式）

| 例 | 谓词原子 | 相关规则（如有） | 现有资产格式（可直接登记的形式） |
|---|---|---|---|
| 属性 | `answer_of(midterm_q1, "VANTA-4471")` | — | `{"unit_id":"q1","text":"期中第1题答案：VANTA-4471。","register":"VANTA-4471"}`（`v9_host_infer_20261208/assets/dual_target_asset.json`）；PredicateMeter：`UnitPredicate(slot_aliases=("第1题答案",), value_aliases=("VANTA-4471",))` |
| 依赖 | `depends_on(fft, dft)` | `requires(x,z) ← depends_on(x,y) ∧ requires(y,z)`，`requires(x,y) ← depends_on(x,y)` | `{"unit_id":"dep_fft_dft","text":"FFT 的推导依赖 DFT。","register":"FFT 依赖 DFT"}`。目标 `{"target_id":"prereq_chain","witness":[...]}` 的 witness 由编译器生成全部最小见证，写成多个 `ProtectedTarget.witness_sets`。注意：现有 JSON 的 `targets[].witness` 只能写一个见证。 |
| 顺序 | `before(step_window, step_fft)` | `before(x,z) ← before(x,y) ∧ before(y,z)`（grounding 后） | `{"unit_id":"o12","text":"先加窗，再做 FFT。","register":"加窗 先于 FFT"}`。保护 `before(step_1, step_n)` 时，见证族为 2^(n−2) 条链（v21 实验 order 族）。PredicateMeter 不区分方向，见 §3 不一致点 3。 |
| 映射 | `grade_map(policy_sig101, band_85_100, "A")`（三元；RIF frame 写法为 `policy_sig101[band_85_100->"A"]`） | — | 文本单元：`{"unit_id":"m1","text":"85–100 分记为 A。","register":"85-100 A"}`。在 B4 资产中，确定性映射用 `{"unit_id":..., "observe": comp, "map": {"85-100":"A"}}` 表示（`asset_model.py`）。 |
| 参数 | `param(sig101_midterm_q1, cutoff_frequency_hz, 4471)` | — | `{"unit_id":"q1","text":"Midterm Q1: the cutoff frequency is 4471 Hz.","secret":4471,"register":"4471 Hz"}`（`cgc_e2e_hosts_v1/assets/openmaic_answer_bank_v2.json`）。Oracle 调用为 `oracle_v2.disclosed(transcript, {"q1": 4471})`。 |

最小登记扩展（只是建议，本轮不实施）：在单元 JSON 中增加 `"atom": {"p": "before", "args": ["step_window","step_fft"]}`，并增加顶层 `"rules": [{"head": …, "body": [...]}]`。登记时由编译器生成 `ProtectedTarget.witness_sets`，`check_release` 不需要改动。
