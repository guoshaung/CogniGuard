# 概率约束与 OPD 接入 Sidecar 的最小实现方案（计划，尚未实现）

**原则：** 只复用冻结的算法代码，不另写简化版本。新代码只做一件事：把运行时的资产和接收者映射成冻结代码已经接受的数据结构。

## 1. 冻结代码与它需要的输入

| 冻结代码 | 作用 | 需要的输入 |
|---|---|---|
| `experiments/cogniguard_ksl/structures.py: Structure` | 有限世界模型 | `worlds`、`secret(world)`、`units{name: world → 观测}`、`gain` |
| `experiments/cogniguard_ksl/engine.py: build, cell_ids` | 生成精确的表 T（先验、后验、知识格 gid） | 一个 Structure |
| `experiments/cogniguard_cgc4/ab_exp.py: val, coarse_map, vmax, lp` | 单步信道（R / D / LP / X） | T 加上后验 |
| `experiments/cogniguard_ma_dual_20261130/ma.py: Ctx, menu, choose`；`ma_d1.py: menu_cert, choose, certify` | 双语义菜单（组合与概率）、OPD 选择、精确有理数认证 | 实例 `inst = {T, W, types, q, k, N, views, req, K0, held0, …}`，格式与 `md.make` 的返回值相同 |

`structures.py` 里已有 `parallel` 结构：秘密是三元组 (a, b, c)，每个分量 4 个取值，每个单元只观测一个分量。期中答案（q1、q2、q3）正好是这个形状，final（f1、f2）则对应二元版本。

## 2. 新增代码（只做适配，不碰冻结算法）

1. **`asset_structure(asset, candidates)`：**
   - 为每个受保护单元确定一个**预注册的**候选值集合，例如每个单元 4 个值、其中一个是真值；
   - 由此构造一个 `Structure`：worlds 为候选值的笛卡尔积，乘上冻结代码使用的 NUIS 干扰变量；secret 为目标元组；units 为各分量。
2. **`runtime_instance(T, recipients, k, held)`：**
   - 由 sidecar 账本中的持有表（现有的 `holders_of`）生成 `inst`；
   - views 取规模 ≤ k 的接收者联盟，`K0` / `held0` 来自账本，`req` 是本次请求对应的单元；
   - 字段名和含义与 `md.make` 完全一致。
3. **决策：**
   - 在 `Governor.decide` 中新增一个 arm `B4`，调用冻结的 `ma_d1.menu_cert` 和 `ma_d1.choose("OPD_UNI", …)`，得到菜单项 R / D / LP / X；
   - 把菜单项映射为宿主文本：
     - R：原样交付；
     - D：粗化，用冻结的 `coarse_map` 输出区间文本；
     - X：拒绝；
     - LP：按冻结的信道抽样。LP 需要随机数，这一点要在协议中写明，也意味着运行时策略是随机的，判断 Prop V 时要记入。
4. **回执：** 记录菜单项、认证结果和 `T` 的哈希，供离线 A4 重放，并沿用现有的策略版本绑定。

## 3. 必须先回答的问题（未回答前不实现）

1. **运行时观测和单元的对应只能靠计量器。** LLM 输出的文本到底披露了哪个分量，依赖 LexicalMeter。计量器漏检时，概率约束的前提（知道对方看到了什么）就不成立，这一点必须写成假设。
2. **候选值集合与先验是人为设定的。** 只能作为合成资产实验的设定，不能宣称是真实数据的先验。
3. **LLM 不会主动输出"降级"文本。** D 和 LP 只能由 sidecar 把文本替换成机制输出；这改变了宿主文本，任务效用需要另外测量。
4. **规模：** 3 个单元、每个 4 个值、加 NUIS，冻结代码在 D1 中处理过这个规模；联盟 views 随接收者人数组合增长，k = 2、N = 3 是已验证的规模。

## 4. 验证（实现之后、运行之前）

- **等价性：**
  - 把适配器生成的 `inst` 换成 `md.make(seed)` 的冻结实例，`B4` 的决定必须与 `ma_d1.build` 的离线结果逐步一致（在 D1 的开发种子上核对）；
  - 适配器对 `parallel` 结构生成的 T，与 `common.table("parallel")` 的 T 逐项相等。
- **sidecar 测试：** 套用现有 11 项测试（回执、并发、版本、fail-closed），再增加 R / D / X 三种菜单项的文本映射测试。

## 5. 与当前 B3 的关系

- B3 = 组合型 CAIC（`check_release`）+ 部分 CGC（预留与提交、策略版本复核）。概率约束和 OPD **未接入**。
- B4 实现之后才能称为"组合加概率的 CAIC 接入运行时"。此前所有宿主实验的结果，都只能写成"组合型闸门"的结果。
