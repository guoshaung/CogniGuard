# TESTS：KM-v2 原型的小规模正确性测试

日期：2026-12-16　**性质：** 正确性测试，不是正式运行。只用 dev 种子，精确 Fraction 运算，容差 0；没有调用 LLM 或付费 API，没有修改已有文件，没有 git 操作。

## 运行方式

```
cd /Users/MBP/Exp/CogniGuard/worktrees/v21-p0p1
PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python experiments/v24_lock_prereg/semantics/tests_km2.py
```

- 单次运行，墙钟 **52.7 s**；**失败 0 项**。
- 输出：`results/tests_results.json`。

| 文件 | sha256 |
|---|---|
| `km2.py` | beaad167ff751f1b33df1c65c0c3afbaa3cab3399ecd0e8676806dd48e835b8f |
| `zerocost.py` | 9826d296ed595631093db799427d22941b3e2a78508f4f183663db45820b815f |
| `tests_km2.py` | 6379bbd16912c81781c3ff2913885f40486639629b14226c2fe9ee668c9d5f4b |
| `results/tests_results.json` | 73419d5ce516f19f0081fe1c9a735894595b67cf711ce47de9b0e9f7989ab42f |
| 只读依赖 `v23_core_question/fusion_risks/fengine.py` | f44ee6a0…f930（运行后复核，与 FUSION_RISKS.md §9 相同） |
| 只读依赖 `v23_core_question/fusion_risks/exact_lp.py` | 3575da5b…ea0c（同上） |

## dev 种子

- 每个种子生成一个实例：`random.Random(seed)`。保留段为 **910000–919999**。
- 经 grep 核对，这一段与以下种子都不重叠：
  - v23 用过的种子 3、5、7、11、20261216，以及 DS 种子 100000+、200000+、300000+、520000+；
  - EDU dev 900000–900029，EDU main 100000–100499。
- **将来的正式种子必须避开 910000–919999。**

| 段 | 用途 |
|---|---|
| 910000–910199 | T2 退化 |
| 910200–910399 | T3 归因（前 100 个为 N=1 单步，后 100 个为 N=2 两步） |
| 910400–910699 | T5 零代价，N=1 族 A |
| 910700–910799 | T5，N=2 族 C，k_comb = k_prob = 2 |
| 910800–910899 | T5，N=2 族 C，k_comb = 1、k_prob = 2 |
| 911000–913999 | T6 AT-iii 探索 |
| 910900–910999、914000–919999 | 未用 |

手工构造的实例（P2a、P2b、P1a、T3b、T4、§5 反例）不用种子。

**披露：** 设计阶段在 scratch 目录做过两次探索性搜索，用的是 `random.Random(1..5)`，不在 dev 段内。它们只用来指导手工反例的构造，本目录报告的数值都不来自这两次搜索。

---

## T1 已知最小例复现（v23 fusion_risks）

| 检查 | 期望 | 结果 |
|---|---|---|
| P2b：Joint IMMEDIATE 的 KM-v2 泄露质量 | 3/7 | **3/7**，与 `fengine.audit_closure` 相同 |
| P2b：效用、概率违规 | 3/14、0 | 3/14、0 |
| P2b：KM-v1 审计（frozen / x1） | 0 / 0 | 0 / 0 |
| P2b：因由 | 决策诱导 | decision |
| P2b：`zerocost.Step` 的 LP 与 `fengine.Inst.lp` | 相同 | 相同（3/14） |
| P2b：LP_content、sup_KM2、LP(κ = 3/4, 99/100, 1−10⁻⁶) | 全为 3/14 | 全为 3/14；Z1 成立 |
| P2b 归因 | — | AT-ii 3/7，掩蔽 3/7（ATTRIBUTION.md §5） |
| P2a（X1）：frozen 下 Joint 与 CombOnly 的 KM-v2 质量 | 1、1 | 1、1，内容确证；归因 AT-i&ii 1 |
| P2a：x1 下 Joint | 0 | 0 |

## T2 退化：KM-v2 → KM-v1（SEMANTICS_V2.md 命题 4、4′）

**设定：** 乘积世界模型，S 与单元 a、b、c 相互独立，每个单元 2–3 个值。N = 2，k ∈ {1,2}，B 的初始格只看 S，B 有一半概率初始持有 b。见证 {a,c}、{b,c}，3 步随机请求。策略是确定性、I 可测的规则：能 R 就 R，否则（可选）D，否则 X；没有 LP，没有概率约束。比较单位是（视图, 最终节点, 单元见证）。

| 设定 | 一致 | 只有 KM-v2 违规 | 只有 KM-v1 违规 |
|---|---|---|---|
| R/X，frozen | **200/200** | 0 | 0 |
| R/D/X，x1 | **200/200** | 0 | 0 |
| c = a mod n_c（去掉 D3），R/X | 61/200 | 139 | **0** |

最后一行是对照：KM-v1 ⊆ KM-v2 始终成立。例：种子 910003，B 两次收到 R(c)，联盟 {A,B} 由 c 推出 a。

## T3 归因（ATTRIBUTION.md）

| 项 | 结果 |
|---|---|
| 有效实例 / 有 Joint 泄露 | 137 / 52 |
| 四类划分（两两互斥、质量和 = Joint 总质量） | **52/52** |
| 增量 Δ ≤ L_J | 52/52 |
| 破损运行（AT-iv） | 0 |
| Joint 中 KM-v1 可见的泄露 | 0（Joint 遵守了它声称的 KM-v1 契约） |
| 各类出现的实例数 | AT-i 0，AT-ii 9，AT-i&ii 51，**AT-iii 0** |
| 掩蔽实例 | 21 |
| 分支标签 / 因由 | AT-i&ii 152、AT-ii 5、mixed 8 / 内容确证 145、决策诱导 20 |
| P1a 的 AT-iv 检测 | 读实际持有的 Joint 被判破损：概率违规 2 条，最大后验 **9/13**，非 I 可测 2 步；I 可测版本无破损 |

## T3b 构造的 AT-iii

P2b 的世界 × 独立二值单元 e；见证 {b,u}、{b,e}；类型 A:[e,u]。

- **x1 计量：** Joint 效用 3/14，KM-v2 泄露 3/7，全部为 **AT-iii**（目标 {b,u}，决策诱导）。ProbOnly 效用 1（R(e)，泄露的是 {b,e}）；CombOnly 效用 1/2（D(u)，不钉死）。
- **frozen 计量：** 同一实例下 Joint 改走 D(e)，泄露质量 1，全部为 AT-i&ii。

## T4 分布式知识、方向、规则、多见证

| 检查 | 结果 |
|---|---|
| A 观察类 {1,2}/{3}，B 的格 {1}/{2,3} | 联盟 {A,B} 在 world 2 上重构 u；{A} 单独不能；KM-v1（x1）在 world 2 上无事件 |
| 顺序（3 步的 6 个排列），传递规则；目标 before(x,z)，见证 {before(x,z)} 与 {before(x,y), before(y,z)} | 知道 x<y 且 y<z 时两条见证都成立；**只知道 y<x 时什么都不成立**（方向）；只知道 x<z 时只有第一条成立（多见证） |
| 规则在世界模型上有效时 | Cl_R(E) = E |
| 无效规则 before(y,x) → before(x,z) | 作为背景知识保守加入：只知道 y<x 时也判重构 |

## T5 零代价（ZERO_COST.md）

| 族 | 有效实例 | 内容代价 > 0 | LP_content 最优解有决策钉死 | Z1 不成立 | **决策代价 > 0** | κ 内逼近且单调 | LP(1−10⁻⁶) = sup |
|---|---|---|---|---|---|---|---|
| N=1 族 A（S 2–4 值，含钉死 τ 与相对阈值区） | 291 | 47 | 19 | 12 | **0** | 291/291 | 280/291 |
| N=2 族 C，k_comb = k_prob = 2 | 27（另跳过 68 个既有重构实例） | 8 | 1 | 0 | **0** | 27/27 | 27/27 |
| N=2 族 C，k_comb = 1、k_prob = 2 | 28（跳过 67） | 5 | 5 | 5 | **1**（910897：3/40 → 0） | 28/28 | 24/28 |

- **"Z1 成立且有代价"：** 三族都是 0，与命题 Z1 一致。
- **手工反例（k_comb = 1、k_prob = 2，5 个世界）：** LP_content = 1/6，sup_KM2 = 0，LP(κ) 全为 0；Joint IMMEDIATE 的 KM-v2 泄露 1/3，KM-v1 审计 0。同一组世界在 k = 2/2 时 LP_content = 0（只有内容代价），在 k = 1/1 时为 1/2 且零代价。
- **既有重构变体（4 个世界，k = 2/2）：** LP_content = 1/4，sup_KM2 = 0。
- **不可达例（种子 910416）：** 数值见 ZERO_COST.md §4，由 scratch 中的同一函数复算。

## T6 AT-iii 探索（3,000 个 dev 种子，三个族轮换）

- 1,977 个有效实例，其中 735 个有 Joint 泄露。
- 四类划分：735/735 成立；破损运行 0。
- 各类出现的实例数：AT-i&ii 691，AT-ii 103，AT-i 3，**AT-iii 0**；掩蔽 262。

---

## 局限

- 规模很小（≤ 10 个世界，N ≤ 2，H ≤ 3），而且都是合成实例。频率只说明现象是否存在，**不能**外推到 DS / D1 冻结族。
- 零代价只测了单步；多步剪枝不动点没有实现。
- 归因是控制器级的（IMMEDIATE，带精确单纯形的 Bland 规则与 fengine 的平局顺序）；没有做机制级敏感性分析。
- T3、T6 中 AT-iii 为 0 只是 dev 观察。T3b 证明这一类非空。
