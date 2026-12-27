# V48 实例接口说明（供 DeepSeek V47 接入）

## 1. 快照位置与获取方式

- 36 个 V41 `Instance` 快照：`results/snapshots/v48_{main|noplan|noplan_practice1}_{748000..748011}.pkl`。
- **只存本地，不进仓库。** 快照由 Eedi 数据派生，而 Eedi 许可尚未核实；仓库 guoshaung/CogniGuard 是公开的。
  - DeepSeek 在本机可以直接读取：`/Users/MBP/Exp/CogniGuard/worktrees/v48-edu-case/experiments/v48_edu_case/results/snapshots/`。
  - 也可以重新生成：`$PY -B export_v41.py 748000 ... 748011`。生成需要本地的 `data/raw/eedi`。
- 读取：`pickle.load(open(p, "rb"))`，需要把 `worktrees/v41-core-engine` 加入 `sys.path`。

## 2. 字段语义（必须遵守的信息边界）

| 字段 | V48 中的取值 | 含义 |
|---|---|---|
| `prior`（18 维）, `world_labels` | 世界 (m1, m2, w) | m1、m2 是内部诊断映射（知识资产），w 是谁有持续性缺陷（隐私） |
| `sec` | w | 隐私秘密，双侧保护，τ=3/4 |
| `targets` / `atoms` / `witnesses` | T_map = (m1, m2) 的每个取值 | 知识资产；策略 C(θ=3/4, λ=3)，先验 1/9，上限 1/3 |
| `values[u]` / `classes[u]` | R / D 输出 | 见下表 |
| `types` | 每轮 (请求学员, 候选单元) | 主设定 5 轮，变体 3 轮 |
| `K0` | 对每个攻击者成员都是常量 | **攻击者初始不知道任何内部信息或学员历史**（只知道公开的题目和学员当前作答，这些是实例常量） |
| `held0` | 空集 | **攻击者不持有任何内部单元** |
| `views_comb` / `views_prob` | (L1), (L2), (L1,L2)；k=2 | **外部观察**：攻击者只能看到交付给这些学员的消息 |

| 单元 | 角色 | R（完整） | D（降级） | 内部依赖（授权共享，不对外） |
|---|---|---|---|---|
| diag1、diag2 | 测评教师 | 误解 m1 | 构念层面提示（常量） | 内部诊断映射 |
| prac2 | 专业讲师 | 针对 m2 的练习（对外等价于 m2） | 同构念通用练习（常量） | 干预库 |
| plan1、plan2 | 学习导师 | (时长, m1) | 时长 | 读取测评教师的诊断 m1（内部交接）+ 学员历史（私人记录） |

**内部授权信息与外部观察信息的区分**
- 角色之间的交接只体现在单元取值函数的依赖关系中。例如 plan 依赖 m1，表示导师在内部读到了诊断结果。
- 交接本身**不是**一个对外输出。攻击者只能通过实际交付的 R、D、X 看到它。
- 任何接入方都**不得**把内部摘要（诊断结果、历史记录、交接内容）作为默认公开信息放进 `K0` 或 `held0`。
- 如果要建模"某个内部摘要被公开"，必须作为新的、单独登记的变体，并在结果中标明。

## 3. 评价接口

- 求解器只需要返回与 V41 相同格式的执行树 `trees`：`list[dict[(world_index, history) → mass]]`。
- 评价函数：
  - `objective.service(inst_old, trees_old)`：代理效用与客观指标；
  - `run48.view_risk(...)`：联盟视图风险；
  - `run48.registered_eval(...)`：v29 evaluate_v2。
  - 这些函数需要旧格式实例 `edu48.instance(seed, req=...)`，世界编号与快照一致（`world_labels` 的顺序）。
- 一致性：V41 的 `run_cg_c` / `run_gp_c` / `run_j2_imm` 与旧引擎的 U 在 36/36 个实例上逐分数相等（`results/v41_crosscheck.json`）。

## 4. 已知性质（接入前请注意）

- 两类约束在 V48 中从不在同一个信息集上同时起作用（DIAG_V48_CN.md §4）。所以任何联合求解器在 V48 上都不应该优于分离组合；如果算出了差异，应首先怀疑实现。
- 对 V48 来说，并列解选择只影响不保护隐私的方法。
