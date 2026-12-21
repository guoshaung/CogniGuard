# V31_REUSABLE_COMPONENTS：可供 v33 复用的组件清单

2026-12-21。本文件只整理已有代码的接口，不新增实现，不修改任何冻结文件。

## 路径约定

- 路径以仓库根 `experiments/` 为基准。v31 文件在分支 `exp/v31-host-joint`，v29 文件在 `exp/v29-cgc` 工作树（只读引用）。
- 宿主 sidecar 在 `v9-host-infer` 工作树的 `cogniguard/integrations/e2e_sidecar/`。
- 运行环境：`/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python`（3.x，精确有理数 `fractions.Fraction`）。
- Ollama 在本机 `127.0.0.1:11434`。

迁移性标记：

- **通用**：不含编程任务语义，换应用只需换输入数据。
- **半通用**：结构可复用，但内容（文本、单元清单、判定）需要按应用重写。
- **绑定**：只适用于编程修复任务。

## 1. 模型调用

### 1.1 本地模型客户端（通用）

- 文件：`v31_host_joint/llm_local.py`
- 接口：`chat(model, messages, *, pv, cache_dir, fmt=None, num_predict, num_ctx, log) -> dict`
- 返回字段：`content`、`done_reason`、`prompt_tokens`、`output_tokens`、`wall_s`、`cache_hit`。
- 特性：
  - T=0，固定种子 20261220。
  - 每次调用新建连接（`Connection: close`）。
  - 缓存键 = sha256(模型, 提示版本, 消息, 选项)，第一次回复写入后一律复用。
  - 逐条记录只写仓库外 `RAW`。
- 依赖：仅标准库。
- 迁移时需改：`RAW` 路径。

### 1.2 本地模型配置（通用）

| 角色 | 模型 | 摘要 | 用途 |
|---|---|---|---|
| M2 宿主方模型 | `qwen2.5:7b-instruct` | 845dbda0ea48 | 提议器、撰写器；G5 合格 |
| 修复者、弱攻击者 | `llama3.1:8b` | 46e0c10c039e | 服务评价（编程专用） |

- 资格检查脚本：`v31_host_joint/dev/d2_m2_qual.py <模型名>`（半通用：G5 判据通用，请求集是编程任务的）。
- 未批准下载的模型：qwen2.5:14b、Qwen3-8B。

### 1.3 GPT 经中转站（通用）

- 文件：`v9_host_infer_20261208/relay_forwarder.py`（v9-host-infer 与 v27-scale 工作树各有一份）。
- 作用：本地 HTTP 转发（:8799）到 `.env` 中的 `THIRDPARTY_BASE_URL`。
- 每条请求的原文、回复、usage、费用、时间、HTTP 状态都追加写入运行目录。
- 花费闸门：
  - 累计费用 ≥ `--cap`，或存在 `STOP_ALL` 文件时，返回 HTTP 503 并写 `STOP_HOSTINF`；
  - 重启时从日志重算已花金额。
- 支持 chat-completions 与 Responses API 的 usage 归一（`norm_usage`）。
- 端点核对：`v9_host_infer_20261208/endpoint_check_hostinf.py`（换端点前的四项核对）。
- 已知坑：中转站 keep-alive 失步，必须每次新建连接；单账号会返回 503，要等 `/health`。
- v31 尚未对 GPT 写 Python 直连客户端。v33 需要时，可按 `llm_local.chat` 的缓存与日志格式加一个 OpenAI 兼容后端，并经 `relay_forwarder` 计费。

## 2. CG-C 精确策略树（通用核心）

| 组件 | 文件 | 最小接口 |
|---|---|---|
| 实例 | `v23_core_question/fusion_risks/fengine.py` 的 `Inst` | 见下 |
| 控制器 | `v29_cgc/cgc/cgc_algo.py` | `run(inst, ARMS_CG["CG-C"]) -> (rec, raw, stats)`；另有 `ARMS_GP`、`ARMS_GPK`、`equiv_preconditions(inst)` |
| 底层求解 | `v27/scale/algos_fast.py`、`v27/prereg/run_phase1.py`（`run_method`）、`v27/cases/km2.py`、`v26_algo/impl` | 由 `cgc_algo` 通过 `sys.path` 引入；`using(policy)` 上下文内临时替换三个函数，退出即恢复 |

`Inst` 的构造参数：

```
Inst(Y, prior, sec, N, k, tau, W, val, cls, types, *, held0, K0, q, k_comb, k_prob)
```

- `Y`、`prior`：有限世界集及先验。
- `sec`：资产目标函数。
- `N`：参与方数。
- `k`、`k_comb`、`k_prob`：保护联盟大小。
- `tau`：隐私阈值。
- `W`：最小见证。
- `val[u][y]`：单元取值。
- `cls[u]`：粗化类。
- `types`：请求类型，形式为 [(请求者, [候选单元])]。
- `held0`、`K0`：各方初始持有与初始知识。
- `q`：请求类型分布。

`Inst` 与 `cgc_algo` 不含任何编程语义，换应用只需给出上述数据。

**规模限制（v33 必须先估算）：**

- 精确树是有理数 LP 加执行树枚举。
- v31 W2（24 世界）：CG-C 约 24 CPU 秒/实例，12 个方法合计约 1.6 分钟/实例。
- v27 的 256 世界实例：单任务中位 11 分钟，最长 37 小时。
- v32 诊断：约 90% 时间花在挑选并列最优解的精确单纯形上。
- 结论：v33 的世界数应控制在几十个以内，否则先做 v32 提出的加速。

**实例生成模板（半通用）：**

- `v31_host_joint/gen_w2.py` 的 `w2_instance(seed, tau, k, units_override)`。
- 可复用的结构：登记 RNG 命名空间、结构性重抽规则、`units_override`（R1：提议是实例常量，在建树之前确定）、通过临时包装注入 `K0`。
- 编程专用、需要重写的部分：`assets_exec` 资产、缺陷族、`K0 = bugA(y)`。

## 3. 宿主 sidecar 适配（通用，带一处需改的接口）

位置：`v9-host-infer/cogniguard/integrations/e2e_sidecar/`。

| 文件 | 作用 | 迁移性 |
|---|---|---|
| `server.py` | 提供 HTTP 接口，`--arm/--k/--asset/--db` 启动 | 通用 |
| `governor.py` | `Governor`、`AssetPack`、策略身份（id、版本、sha256、运行时构建哈希） | 通用；当前决策是账本闸门或 B4 菜单认证，**还不是 CG-C** |
| `ledger.py` | `SQLiteLedger`，`decisions`/`deliveries` 两条哈希链，`verify_chain` | 通用 |
| `audit.py` | `audit_run(decisions, deliveries, captured, ...)`，逐决策给出 PASS / VIOLATION / INSUFFICIENT / EVIDENCE_INVALID，三层证据 D/H/C 分开 | 通用 |
| `boundary.py` | `Boundary.decide`：送达前按词表做二次拦截 | 半通用（词表随资产变） |
| `dual_gate.py`、`oracle_v2.py`、`asset_model.py` | 旧双闸门与见证判定 | 通用，供基线使用 |

`server.py` 提供的接口：

- `GET /v1/health`、`GET /v1/policy`；
- `POST /v1/guard`、`POST /v1/delivered`、`POST /v1/admin/policy_version`。

宿主启动脚本：

- `v9_host_infer_20261208/scripts/start_openmaic_hostinf_relay.sh`
- 端口：宿主 3102、sidecar 8791、postgres 55432、中转 8799。

**接入 CG-C 还缺一个模式，为 v31 D3 计划内容，未实现：**

- `Governor` 增加“精确策略树查表”。
- 输入：请求者、会话历史中的输出序列、本回合登记单元。
- 输出：R/D/X/N 加渲染文本。
- 决策只读 G_s，策略树离线由 `cgc_algo` 生成，按 sha256 绑定到策略身份。

## 4. 多方法基线（通用）

- 文件：`v31_host_joint/dev/d1x_exact.py`、`v29_cgc/run_v29.py`（`run_arm`）。
- 方法：NONE、Static（`ch_static`：公开单元 R、其余 D）、K2|IMM、P|IMM、SEQ、MOD、J2|IMM、GP-C、GP-CK、CG-C，以及负对照 NOINFO、ALLX。
- 接口：`run_arm(inst, arm) -> trees`。只依赖 `Inst`，与任务无关。

## 5. 安全审计（通用）

- 文件：`v29_cgc/cgc/eval_v29.py`。
- 接口：
  - `evaluate(inst, trees, A, RP)`、`evaluate_v2(...)`：精确重构、严格越界、PVR、资产猜中增益；
  - `audit_caps(inst, trees, capfn)`、`max_posterior`；
  - 登记上限集合 `EVAL_CAPS` / `RISK_CAPS`。
- `run_v29.audit_unit` 与 `d1x_exact.py` 中的 E1/E2/A2：
  - 独立重算执行树上限，不信任控制器自报；
  - GP-CK 与 CG-C 树哈希一致；
  - 等价前提检查。
- 已知缺口（v32 报告）：补充材料 S2.3 的审计算法漏查资产恢复上限。v33 应直接使用执行树审计 `audit_caps`，不用 S2.3 版本。
- 宿主层审计用第 3 节的 `audit.py`（证据链）。

## 6. 服务质量评估

| 组件 | 文件 | 迁移性 |
|---|---|---|
| 理想贝叶斯修复判定 | `v29_cgc/exec/exec_judge.py` 的 `exec_judge(inst, trees, assets)` | 绑定（单缺陷修复模型） |
| LLM 修复者加真实执行 | `v31_host_joint/repairer.py`（`repair`、`judge`、`run_safe`） | 绑定；`run_safe`（隔离子进程 `python -I`、临时目录、超时）可单独复用 |
| 叶级效用接口 | `eval_v29.evaluate(..., U_task={leaf: U})`、`exec_judge.leaf_U` | 通用：任何应用只要给出每片叶的效用 ∈ [0,1] 即可接入 |
| 精确匹配与重叠率 | `dev/d2_m2_qual.py`、`dev/a2_qwen_mapping.py` | 半通用（需要登记请求类型到单元的表） |
| 自助区间与比值区间 | `v29_cgc/exec/analyze_exec.py`（`boot_mean`、`boot_ratio`） | 通用 |

v33 需要另行定义任务判定。必须事先登记，且与被评价的保护方法无关。

## 7. 断点续跑与成本控制（通用）

- **文件锁认领续跑**：`run_v29.claim(cdir, layer, seed, worker)`。逐种子一个认领文件，可多进程，崩溃后可续跑。
- **结果行去重续跑**：`v27/regress/s1_runner.py` 的 `done_keys`、`drive`、`status`。按已完成键跳过，支持换进程数续跑。
- **冻结校验**：`run_v29.frozen_ok()`、`exec/run_exec.frozen_ok()`。运行前比对预注册与清单的 sha256，不一致则拒绝运行。
- **CPU 上限**：`exec/run_exec.py` 的 `COST_CAP_CPU_H`；v32 开发对比用 45 分钟 CPU 上限自行停止。
- **花费上限**：`relay_forwarder.py` 的 `--cap` 与 `STOP_ALL`；总账以网关账单加中转站记录合计。
- **本地调用**：缓存即续跑，已缓存的调用不再发出。

## 8. 编程任务绑定与可迁移的划分

| 类别 | 组件 |
|---|---|
| 绑定编程任务（v33 不复用） | `render.py` 的类别描述与题面；`repairer.py`；`assets_exec`；`gen_w2.py` 的资产与 `K0=bug`；`exec_judge.py`；`dev/d0_repairer.py`；v25 `gen.EDGE` 分组；`proposer.PARA` 请求改写 |
| 结构可复用、内容重写 | `proposer.py`（Director 加登记单元清单，JSON 提议，R1 分支不变输入，撰写器只读 G_s 与 o_s）；`render.py` 的 R/D/X/N 四类模板机制；`d2_m2_qual.py` 的 G5 判据；`boundary.py` 词表 |
| 通用 | `llm_local.py`、`relay_forwarder.py`、`fengine.Inst`、`cgc_algo.py`、`eval_v29.py`、`d1x_exact.py` 方法集、sidecar 的 `ledger`/`audit`/`server`/`governor`、续跑与冻结校验、自助区间 |

## 9. v33 的最小接入接口（建议，不实现）

一个新应用需要提供：

1. 有限世界集 `Y`、先验，以及资产目标 `sec`（例如案件中受保护的事实）。
2. 登记单元表：`val[u][y]`、粗化类 `cls[u]`、属主智能体、R/D/X/N 四类渲染模板。
3. 参与方与初始知识：`N`、`held0`、`K0`。v31 的教训是 `K0` 会让理想贝叶斯判定退化，需要事先说明。
4. 请求类型与分布：`types`、`q`，以及请求原文的登记改写。
5. 叶级任务效用 `U_task`。必须事先登记，独立于保护方法，并先做天花板检查（v31 D0 的教训：无信息基线已达 0.889）。
6. 世界规模估算：先用 1–2 个实例测精确树耗时。

有了以上数据，就能不改代码直接调用 `cgc_algo.run`、`run_arm`、`evaluate` 和 `audit_caps`。宿主侧还需要第 3 节里缺的 CG-C 查表模式。
