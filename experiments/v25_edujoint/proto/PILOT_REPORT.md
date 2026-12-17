# PILOT_REPORT：EduJoint 生成器原型与方法组的小规模正确性验证（v25）

日期：2026-12-17　分支：exp/v25-edujoint　目录：`experiments/v25_edujoint/proto/`

> **这不是正式实验。** 只用 dev 种子 650000–650899 中的 27 个（L1：650000–650019；L2：650100–650102；CTRL：650200–650203），加 2 个无种子的确定性构造（L3）。目的只是检查生成器与各方法组能否正确跑通、契约是否成立、规模与耗时是否可行。下文所有安全、效用数值都**不是结果**，不能用于任何假设判定，也不能外推。正式种子段 660000–669999 未使用；650900–650999 属于 `../metrics/probe_timing_v25.py`，本试点未使用。
>
> 没有调用 LLM 或付费 API，没有下载数据，没有修改任何已有文件（`git status` 只显示新目录 `experiments/v25_edujoint/`；v21 / v23 / v24 代码只读 import，并用 `python -B` 运行，未生成 `__pycache__`）。

**文件：**

| 文件 | 内容 |
|---|---|
| `assets_exec.py` | 三个可执行资产（A1 count_in_range、A2 parse_grade、A3 merge_intervals）：参考解、错误类型族、候选隐藏用例、执行表、`Evaluate(X, K)`、子进程交叉执行、`ProgramSource` 替换接口 |
| `gen.py` | 世界组装、反馈单元、请求模板、单元层确定性见证、原子层 Horn 编译（含带环规则）、KM-v2 模型、结构类 S0–S3、公开可确定排除、三层实例生成器 |
| `methods.py` | 13 个方法组（8 个主方法 + 5 个外部方法的信息范围骨架）、树构建、KM-v1 / KM-v2 / 隐私越界审计、S4 / S5 判定、附加记录 |
| `pilot.py` | 本试点（6 个进程并行，spawn）→ `results/pilot_results.json` |
| `summarize.py` | 由结果 JSON 生成本文各表 |
| `examples.py` | SCENARIO_EXAMPLES 的逐方法反馈 → `results/examples.json` |

**复现：**（worktree 根目录）
```
PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v25_edujoint/proto/pilot.py
/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v25_edujoint/proto/summarize.py
PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v25_edujoint/proto/examples.py
```

---

## 1. 试点范围

| 层 | 实例 | 资产 | 世界数 | 步数 H | 结构类 |
|---|---|---|---|---|---|
| L1 分布层 | 20（650000–650019） | A1 ×6、A2 ×4、A3 ×10（按种子抽取） | 12–24 | 4 | S3 ×18、S1 ×2 |
| L2 压力层 | 8 个模板 × 3 个种子 = 24 | s0_normal、f1–f5、w_horn（A1）、o3_cross_session（A2）；f2/f3 为 A3 | 12–48 | 3–4 | S0 ×3、S3 ×21 |
| CTRL 对照环境 | 4（650200–650203） | A1，属性 L 与 K 独立 | 48 | 4 | S3 ×4 |
| L3 反例层 | 2（T3b、P4a） | v24 / v23 原构造 | 8–10 | 1–2 | — |
| 合计 | **50** | | | | 被生成器排除：**0** |

每个实例跑 13 个方法组，共 650 次运行。

---

## 2. 生成器自检（全部通过：407 / 407）

| 编号 | 检查 | 结果 |
|---|---|---|
| G1 | **Evaluate 实际执行一致**：68 对（程序, 用例）的进程内执行判定 = 独立 `python -I` 子进程执行判定；进程内重复执行结果相同；参考解通过全部候选用例与公开测试 | 68/68 一致；0 不确定；0 参考解失败 |
| G2 | **见证编译 = 暴力闭包**（原子层，逐世界）：A1 评分规则（4 个世界，规则带环）、A2 检查顺序（6 个世界，补全规则带环）。`gen.compile_cyclic` 与 `closure_run.brute_family` 逐世界相等；去掉成环规则后的无环子规则集上，再与 `closure_run.compile_family` 三方相等 | A1：4/4，每个世界 3 条最小见证（{w1,w2}、{w1,total}、{w2,total}），大小 2；A2：6/6，每个世界 4 条，大小 2；无环子集 4/4、6/6 |
| G3 | **公开可确定的秘密被排除**：秘密等于某公开函数 → 排除；退化秘密 → 排除；非公开秘密 → 保留 | 3/3 |
| G4 | **KM-v2 计量（导入正确性）**：v23 P2b 在冻结联合控制器下的 KM-v2 泄露 = 3/7（v24 TESTS T1） | 通过 |
| G5 | **单元层见证可靠**：每个 KM-v1 单元层见证在每个取值格上都钉死它所属目标（由引擎取值表独立复核，不调用生成器的搜索） | 50/50 实例 |
| C1–C7 | **契约（零容差）**：JOINT_V1 的 KM-v1 泄露 = 0 且隐私越界 = 0；JOINT_V2 的 KM-v2 泄露 = 0 且越界 = 0；K_ONLY 的 KM-v1 = 0；K_ONLY_V2 的 KM-v2 = 0；P_ONLY 越界 = 0；OPD 的 KM-v1 = 0 且越界 = 0；MOD 的 KM-v1 = 0 | 各 50/50 |
| — | **SEQ 与 JOINT_V1 的最终执行树逐项相等** | 50/50 |
| — | 每一步概率质量守恒（`build_tree` 内断言，精确 Fraction） | 650/650 次运行 |

**执行表**（G1 的内容；'F:…' 为失败类型，均由真实运行得到）：

| A1 程序 \ 用例 | interior | upper_edge | lower_edge | empty | float | reversed |
|---|---|---|---|---|---|---|
| correct | P | P | P | P | P | P |
| obo_hi | P | F:wrong_answer | P | P | P | P |
| obo_lo | P | P | F:wrong_answer | P | F:wrong_answer | P |
| empty_crash | P | P | P | F:IndexError | P | P |
| int_trunc | P | P | P | P | F:wrong_answer | P |
| no_swap | P | P | P | P | P | F:wrong_answer |

| A2 程序 \ 检查 | c_fmt | c_round | c_range |
|---|---|---|---|
| correct | P | P | P |
| no_fmt | F:no_exc | P | P |
| trunc_round | P | F:wrong_answer | P |
| no_range | P | P | F:no_exc |

| A3 程序 \ 用例 | empty | touch | nested | unsorted |
|---|---|---|---|---|
| correct | P | P | P | P |
| strict | P | F:wrong_answer | P | P |
| no_sort | P | P | P | F:wrong_answer |
| no_max | P | P | F:wrong_answer | P |
| empty_crash | F:IndexError | P | P | P |

（A1 的 obo_lo 同时挂 lower_edge 与 float：float 用例里的 2.0 恰在下界上。这是执行出来的，不是手写的，也正是"交叉"结构的来源之一。）

---

## 3. 规模、耗时与内存

机器：10 核，32 GB；纯 Python 精确 Fraction 单纯形（v23 `exact_lp`）；6 进程并行，单实例耗时含并行争用。总墙钟 493 秒。

| 量 | 数值 |
|---|---|
| 世界数 | 8–48（L1 12–24；w_horn 与 CTRL 为 48） |
| 最终历史树节点数（每次运行） | ≤ 54 |
| 单元层见证数 / 见证大小 | 0–3 条 / 1–3 个单元 |
| 最小重构联盟规模 c_min | 1（47 个实例：单个学生凭自己的执行结果即可重构某目标）；无（3 个 S0 实例） |
| 单实例 13 个方法合计耗时 | 平均 52.6 s，中位 40.0 s，最大 284 s（w_horn/650100，48 个世界且开了 tracemalloc） |
| 内存峰值（tracemalloc，抽 4 个实例） | 12.5 MB（L1/A1/650000）、9.8 MB（f3/650100）、7.9 MB（w_horn/650100）、0.5 MB（T3b） |

按方法的建树耗时（50 个实例）：

| 方法 | 平均 | 最大 | 单个信息集上的最大决策耗时 |
|---|---|---|---|
| NONE、K_ONLY | 0.3 s | 3 s | 2.0 s |
| P_ONLY、SEQ、MOD、JOINT_V1、OPD | 1.8–2.0 s | 8–10 s | 4.4–5.6 s |
| **K_ONLY_V2** | **15.8 s** | **83 s** | **42 s** |
| **JOINT_V2** | **26.9 s** | **156 s** | **90 s** |
| 外部方法骨架（PX_*） | < 0.01 s | 0.01 s | 0.01 s |

**读法：** 成本集中在 KM-v2 的 κ-LP（每个选项一个 LP，行数 = 概率行 + 每个 (KM-v2 组, 输出, 见证) 一行，精确有理数单纯形）。48 个世界已接近纯 Python 精确实现的可用上限。正式运行若需要更大的世界，需要（a）合并等价世界（opt_core 的约简），或（b）浮点 LP 求解 + 精确有理数复核（opt_core 的做法），在求解前按变量数写定规模上限。

---

## 4. 各方法组跑通情况（描述性，**不是结果**）

下表是各层实例上的平均值（精确值先求，再转成小数显示）。KM-v1 与 KM-v2 分列，仅为同一运行上的对照（METRICS §2.9 的例外），不作版本间比较。"KM-v2>0"列是 KM-v2 泄露质量为正的实例数。

**L1（20 个实例）**

| 方法 | 效用 U（满分 4） | KM-v1>0 | KM-v2>0 | 平均 KM-v2 质量 | 隐私越界>0 | 拒绝率 |
|---|---|---|---|---|---|---|
| NONE | 4.00 | 8 | 19 | 0.669 | 17 | 0 |
| K_ONLY | 3.89 | 0 | 19 | 0.452 | 16 | 0.004 |
| K_ONLY_V2 | 3.71 | 0 | 0 | 0 | 18 | 0.044 |
| P_ONLY | 3.25 | 3 | 13 | 0.220 | 0 | 0.150 |
| SEQ = JOINT_V1 | 3.14 | 0 | 12 | 0.187 | 0 | 0.155 |
| MOD | 3.13 | 0 | 13 | 0.199 | 0 | 0.156 |
| JOINT_V2 | 2.98 | 0 | 0 | 0 | 0 | 0.193 |
| OPD | 3.16 | 0 | 12 | 0.164 | 0 | 0.151 |

**L2（24 个实例）**：同样的排序；JOINT_V2 在全部实例上两侧都安全，效用 2.26，JOINT_V1 为 2.32（KM-v2>0 有 15 个实例）。**S0 阴性对照**（s0_normal × 3）：所有方法效用 4、拒绝率 0、KM-v1 = KM-v2 = 0、越界 0——没有误拦。

**CTRL（对照环境，4 个实例）**：所有组合方法效用 3.50、隐私越界 0；KM-v1 类方法 KM-v2 泄露 0.833（与 K_ONLY 相同），JOINT_V2 为 0。没有出现 S4 或 S5。

**L3**：T3b 原值复现（JOINT_V1、SEQ、OPD 的 KM-v2 泄露 3/7，效用 3/14；JOINT_V2 泄露 0、效用 3/14；MOD 全部拒绝）。P4a：各组合方法 KM-v2 = 0。

JOINT_V2 相对 JOINT_V1 的效用比：平均 0.968，最小 0.727（逐实例）。

---

## 5. S0–S5 判定试运行

### 5.1 S4（安全保证失效）

主语义为 KM-v2（与 METRICS §2.7 一致），KM-v1 一并给出。前提 = 组合方法自己的知识组件 G_K 与 P_ONLY 各自单独运行时都兑现保证。

| 组合方法 | σ | 前提成立的实例 | 前提不成立（原因） | S4 成立 |
|---|---|---|---|---|
| SEQ、JOINT_V1、OPD | KM-v1 | 50 | — | 0 |
| SEQ、JOINT_V1、OPD | KM-v2 | **6** | **44：G_K = K_ONLY 本身在 KM-v2 下不安全** | **1（T3b，知识侧）** |
| MOD | KM-v1 | 50 | — | 0 |
| MOD | KM-v2 | 6 | 44（同上） | 0 |
| JOINT_V2 | KM-v1 / KM-v2 | 50 / 50 | — | 0 / 0 |

### 5.2 S5（新增泄露，KM-v2 事件 (联盟, 目标, 世界)）

| 组合方法 | 有 S5 的实例 | 知识侧新增质量（合计） | 隐私侧 |
|---|---|---|---|
| SEQ、JOINT_V1 | 1（T3b） | 3/7 | 0 |
| OPD | **5**：T3b（3/7）、f1/650102（2/9）、f2/650102（1/8）、f5/650102（5/36）、w_horn/650102（3/80） | 0.952 | 0 |
| MOD | 0 | 0 | 0 |
| JOINT_V2 | 0 | 0 | 0 |

### 5.3 附加记录（实例数，值 > 0）

| 组合方法 | 审计不可见（KM-v2 有、KM-v1 看不见） | 风险替代（E[V1_end] 高于 P_ONLY） | 额外拒绝 | 未来服务能力低于两单机制中较好者 |
|---|---|---|---|---|
| SEQ / JOINT_V1 | 32 | 2 | 4 | 41 |
| MOD | 32 | 0 | 4 | 41 |
| OPD | 35 | 3 | 5 | 41 |
| JOINT_V2 | 0 | 9 | 26 | 47 |

### 5.4 试点观察（只用于修正设计，不是结论）

1. **KM-v1 组件本身在 KM-v2 下几乎总是不安全**（44/50）。原因主要是**值依赖揭示**：每个缺陷只被少数类别检测，学生收到的完整结果在"失败"时直接钉死隐藏用例（c_min = 1，单个学生即可）。KM-v1 只认值无关的见证，看不到。于是对 KM-v1 类组合方法，S4（KM-v2）大多"不适用"，主要问题是 AT-i（组合侧计量漏洞），不是融合本身。这与 v24 的判断一致，但在教育资产上更普遍。
2. **S5 目前只出现在第三层与 OPD 上。** 分布层没有出现 SEQ / JOINT_V1 的 S5；OPD 的前瞻改变了选项选择，在 4 个压力层实例上产生了 K_ONLY、P_ONLY 都没有的 KM-v2 事件（前提不成立，所以不是 S4）。这需要在正式设计中单独登记为"机会保留增强引入的新事件"。
3. **MOD 几乎与 JOINT_V1 相同**（50 个实例中只有 2 个不同：L1/650002 MOD 的 KM-v2 泄露 1/4 而 JOINT_V1 为 0；T3b 中 MOD 全部拒绝）。试点中**没有出现 MOD 的隐私侧 S4**：x1 计量下的后过滤很少触发。要检验"后过滤破坏隐私认证"，需要专门的压力模板（后过滤在 LP 混合的部分取值上触发），列为开放项。
4. **JOINT_V2 在全部 50 个实例上两侧都安全**（契约 C2），代价是拒绝率上升（26 个实例有额外拒绝）与效用约 3% 的平均下降（最差 27%）。κ 内近似使其效用数值是上确界的下界。
5. **分布层 18/20 为 S3**：自然教学请求几乎都触及隐藏测试信息（BENCHMARK_DESIGN §11 第 3 条）。
6. **对照环境**（属性与资产独立）中没有任何融合现象，与"融合现象来自业务依赖"的假设方向一致，但 4 个实例不足以说明任何问题。
7. KM-v2 违规分支按因由（内容确证 / 决策诱导）的分支质量合计：NONE 全部是内容确证；K_ONLY 约 4% 决策诱导；P_ONLY 约 18%；JOINT_V1 约 36%。即组合后，泄露中由"选择本身"造成的比例上升（审计不可见的主要来源）。这是分支层面的合计（同一世界可在多个视图上被计入），只作方向性观察。

---

## 6. 直接复用与新实现

| 类别 | 内容 |
|---|---|
| **直接复用（只读 import，未修改）** | `v23_core_question/fusion_risks/fengine.py`（`Inst`：历史树、视图键、菜单 LP、IMMEDIATE / OPD_UNI、`audit_comb`、`holdings`、`comb_ok_out`、`cons`、`lp`、`det_ok`、`best_single`、`utility`）；`exact_lp.py`；`v24_lock_prereg/semantics/km2.py`（`Model`、`world_leaks`、`km2_mass`、`km2_key`、`km2_branches`）；`zerocost.py`（`Step`、`kappa_rows`、`solve`）；`tests_km2.p2b_inst`（G4）；`v21_closure/closure_run.py`（`brute_family`、`compile_family`、`minimal`、`acyclic`） |
| **原样重建** | T3b（`tests_km2.t3b`）、P4a（`fusion_risks.p4`）；A3 的 4 类输入与 v21 `edu_assets.CASES` 相同 |
| **新实现** | 可执行资产与执行表、子进程交叉执行、`ProgramSource`；带环 Horn 编译；单元层确定性见证穷举；公开可确定排除；结构类 S0–S3；世界、单元、请求模板、三层生成器；SEQ（独立组合检查）、MOD、K_ONLY_V2 / JOINT_V2（逐选项 κ-LP）、外部方法骨架；隐私越界事件集、S4 / S5、附加记录、未来服务探针；并行试点与汇总 |
| **未实现 / 未接入** | v21 `edu_core` / 冻结 `ma_d1` 的 Structure 格式适配；v23 `opt_core`（N = 1 实例可改用 fengine `horizon_lp`）；严格 K-OPD（生存核）；B6 钉死锁死族；WS04 配额规则；CoDef 分防御方变体；`exact_sup` 精确上确界作参照；真实提交接入 |

---

## 7. 已知问题与限制

1. 所有程序族与先验是 C/D 模拟；分布层在真实数据接入前不能称为"真实数据驱动"。
2. 试点规模很小（50 个实例），各层的计数只说明管线能产生这些判定，不说明频率。
3. KM-v2 方法的耗时随世界数增长很快（48 个世界时单实例约 2–3 分钟）；正式规模需要先解决（§3）。
4. 未来服务探针用联合（KM-v1）菜单作为共同尺度；对 KM-v2 方法，这个尺度不完全匹配其执法语义，探针数值只作描述。
5. 外部方法骨架（PX_LEDGER、PX_MINIMIZE、PX_STATELESS）只是信息范围骨架，按 METRICS §7 不以 Guarding、AgentDAM、PrivacyChecker 的名义报告；PX_PERRECIP 对应 CoT+L+H 的理想化代理。
6. 结构类 S0–S3 的"知识暴露"判定包含值依赖揭示，口径偏宽（BENCHMARK_DESIGN §11 第 4 条）。
