# 算法与基线调用接口（供 v33 复用）

**版本**：`sep_baselines.VERSION = "v32-r3-sep-1"`。`sep_baselines.version_info()` 返回源码哈希，v33 在其冻结清单中记录这一哈希即可。
**位置**：分支 `exp/v32-algorithm-enhancement`，目录 `experiments/v32_algorithm_enhancement/`。
**依赖**：只读依赖 v29 冻结栈（`v29_cgc/cgc/cgc_algo.py`、`eval_v29.py`）、v27 冻结求解器（`algos_fast.py`、`exact_bland.py`）、v26 引擎与 v25 生成器。这些冻结文件都不修改。

## 1. 输入
任何由 v25 `gen.build` 构造的实例都可以直接使用，包括 v33 的 `moot_case.instance(case, decouple=..., tau=..., k=...)`。需要的字段：
- `inst.I`：世界、先验、单元取值与粗化类、请求类型、阈值 τ、联盟族 k；
- `inst.M`：KM-v2 资产取值原子 ('tgt', T, v) 与见证；
- `inst.seq`：请求序列。

## 2. 调用

```python
import sys; sys.path.insert(0, "<v32 dir>")
import sep_baselines as SB
trees, stats = SB.run_method(inst, "SEP-Select")   # 多轮执行树（精确有理数）
log, stats   = SB.per_decision(inst)               # 沿 CG-C 执行树，逐信息集的即时效用对照
bad          = SB.infoset_consistency(inst, trees) # 同一请求者信息集的决策一致性（应为 0）
```

`run_method` 的方法名：

| 名称 | 含义 | 是否做联合最终认证 |
|---|---|---|
| `B5` / `CG-C` | v29 冻结 CG-C | 是 |
| `B6` / `A1-J` | CG-C 加 A1-J 第二阶段（快速精确实现） | 是 |
| `A1-K`、`A1-P`、`A1-Jmax` | 第二阶段的单侧或最坏形式版本 | 是 |
| `CG-C-Lite` | 只删除被蕴含的 κ 行（新变体，执行树可能不同） | 是 |
| `B1-K` | 只做知识侧：KM-v2 可能性复核加资产上限（K2\|IMM，在 CG-C 上限策略下） | 只认证知识侧 |
| `B1-P` | 只做隐私侧（P\|IMM） | 只认证隐私侧 |
| `B2` | 两侧独立 LP 逐世界取最小组合，不做统一认证 | 否 |
| `SEP-Cert` | v33 登记的回退顺序：P 侧选择通过联合认证则用它，否则用 K 侧选择，否则 X | 是 |
| `SEP-Cert-U` | 同上，在通过的选择中取效用较高者 | 是 |
| `B3` | R、D、X 加最小组合 | 是 |
| `SEP-Select` | 两侧菜单的并集（R、D、X、LP_K、LP_P） | 是 |
| `B4` | SEP-Select 加最小组合 | 是 |
| `B4mix-same` | B4 加同一选项内候选的最优认证混合（理论对照） | 是 |
| `B4mix-cross` | 再加跨选项混合（更强的经验基线，超出 CG-C 的候选空间） | 是 |

另外，`GP-C` 与收紧阈值臂直接用 `cgc_algo.run(inst, policy)`。

## 3. 一致性保证（所有做联合认证的方法）
- **最终认证**：同一个 `cert_cg`，在最终执行信道上检查隐私后验 p_ok、KM-v2 重构 k2_ok 与资产上限 cap_ok；策略为 CG-C（θ = 3/4，λ = 3）。
- **其余设定相同**：效用 U_η、授权（请求单元的 R、D、X 输出）、IMMEDIATE 选择与冻结的并列顺序。新增的混合项排在 X 之后。
- **方法之间只有候选生成不同**，这一点可以从 `menus()` 的返回值中逐项看到。
- **同一请求者信息集只做一次决策**：`FA.build_rec` 按请求者信息集分组调用选择器；`infoset_consistency` 在执行树上独立复核这一点。

## 4. 前提检查
调用 `cgc_algo.equiv_preconditions(inst)`，返回 P1、P2、P3、P5。单步命题（JOINT_SYNTHESIS_THEORY §3.1 第 4 条）只在 P1、P3、P5 成立时适用。`per_decision` 中，若出现 B4mix-same > B5，而前提又都成立，就是实现错误。

## 5. 输出与指标
- 执行树：`trees[t]` 为 {(世界, 历史): 质量}，精确有理数。
- 评价：用 v29 的 `eval_v29.evaluate_v2`（安全指标）、`evaluate`（服务指标）与 `near_certainty.unit_metrics`（猜中率），与 v32 第二轮所用的完全相同。

## 6. 不在本接口范围内
宿主接入（OpenMAIC）、自然语言渲染、学生修订模型与真实交付审计，都由 v33 负责。本接口只提供有限世界上的精确控制器与基线。
