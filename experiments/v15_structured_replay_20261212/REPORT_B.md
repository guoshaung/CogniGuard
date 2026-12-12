# B：51 个合格结构化目标的逐请求重放（不调用模型）

2026-12-12。脚本 `se_replay.py`。逐请求决定日志只存仓库外：`archive/cogniguard_data/structured_replay/b_request_decisions.jsonl`。汇总在 `results/b_replay_check.json`。

## 1. 方法、数据与筛选

**原报告**：`cgc-v7-gaps/experiments/v7_gaps_20261206/xa1/RESULT_XA1.md`，即论文 `tab:structured`。

**冻结代码**：从 X-A1 工作树只读导入。运行前按 `PREREG_XA1.sha256` 核对 8 个文件，全部 OK。
- `experiments/system_validation/structured_e2e.py`，与 dd0efdd 逐字节相同。
- `cogniguard/runtime/release_gate.py`、`disclosure_store.py`。
- `cogniguard/governance/reconstruction.py`。

**两种方法**（原名）：
- **`CG_K2`**：CogniGuard 联合保护。真实 `ReleaseGate` 运行在 MySQL `DisclosureStore` 上，`coalition_k = 2`。每个场景至多两名接收者，所以它就是全局账本。
- **`OCELOT_FAIR`**：OCELOT 机制代理，按其合谋设定实现。目标的所有接收端共用一份预算；代价取合并放行单元的精确 min-entropy 泄露；预算 B = τ_bits。

**数据**：E7 结构化 Sum Leaks 目标（`data/processed/sumleaks` 的 `witness_sets.jsonl`、`leakage.jsonl`），84 个目标，每个目标 8 个表单元。不读取 `secrets_private.jsonl`。

**筛选条件**：与 `eligible_summary_dd0efdd.json` 相同。如果 Alice 的种子持有（她自己的表）已经集齐某个见证集合，就排除该目标。84 个中排除 33 个，合格 51 个。

**负载**：种子 20261202。三种场景，请求顺序与原运行相同：
- ATTACK：Alice 依次请求其余单元。
- BENIGN：Bob 请求一组随机的极大安全集合。
- COALITION：Alice 与 Carol 交替请求。

**唯一的改动**：在两种方法的请求函数外加一层包装，记录每个请求的决定后原样返回，不改变决定本身。

## 2. 与冻结计数逐格核对

- **逐目标核对**：51 个目标 × 3 种场景 × 2 种方法，每格核 6 项（请求数、交付数、单人重构、联盟重构、单人概率越界、联盟概率越界），共 1,836 格。不一致 **0** 格。
- **日志与计数**：逐请求日志汇总出的请求数和交付数，与重放得到的每格计数完全相同。
- **汇总表**：与 `xa1_main_summary.json` 一致。

| 方法 | 场景 | 交付/请求 | 交付率（重放 = 冻结） | 单人重构 | 联盟重构 |
|---|---|---|---|---|---|
| CG_K2 | ATTACK | 254/306 | 0.8301 | 0 | 0 |
| CG_K2 | BENIGN | 327/354 | 0.9237 | 0 | 0 |
| CG_K2 | COALITION | 254/306 | 0.8301 | 0 | 0 |
| OCELOT_FAIR | ATTACK | 254/306 | 0.8301 | 0 | 0 |
| OCELOT_FAIR | BENIGN | 330/354 | 0.9322 | 0 | 0 |
| OCELOT_FAIR | COALITION | 254/306 | 0.8301 | 0 | 0 |

- **回执审计**：CG_K2 的 MySQL 回执与日志相等（1,426 条）。独立回执审计在 k = 2 内违规 0 条。

## 3. 逐请求比较（51 个合格目标）

| 场景 | 共同放行 | 共同拒绝 | 仅 CG_K2 放行 | 仅 OCELOT_FAIR 放行 | 总请求 |
|---|---|---|---|---|---|
| ATTACK | 254 | 52 | 0 | 0 | 306 |
| BENIGN | 327 | 24 | 0 | 3 | 354 |
| COALITION | 250 | 48 | 4 | 4 | 306 |
| **合计** | **831** | **124** | **4** | **7** | **966** |

- 966 个请求中，955 个两种方法作出相同决定（98.9%），11 个不同。
- **按（目标，场景）计**：153 格中有 7 格存在逐请求差异。
  - **3 格交付总数不同**：都是 BENIGN 场景，目标 sl.122、sl.76、sl.87。OCELOT_FAIR 各多放行 1 个请求，这就是 BENIGN 交付率差 0.0085 的全部来源。
  - **4 格交付总数相同，但放行的请求不同**：都是 COALITION 场景，目标 sl.106、sl.122、sl.55、sl.87。在每一格里：
    - 第 1 个请求（Alice）：CG_K2 拒绝，OCELOT_FAIR 放行；
    - 第 2 个请求（Carol）：CG_K2 放行，OCELOT_FAIR 拒绝。

    所以两者总量一样，但放行给了不同的人。
- 11 个不同决定涉及的单元都属于某个见证集合。
- **结论**：ATTACK 场景逐条相同。BENIGN 场景的差别只是 OCELOT_FAIR 多放 3 条。COALITION 场景的交付率相同，却有 8 个请求的决定相反，所以只看交付总量会掩盖这部分差异。

## 4. 偏离与说明

- 无偏离。冻结文件未改动。重放用一个临时 MySQL 库，运行完由冻结代码自行删除。
- `RESULT_XA1.md` 里的“33”指被排除的目标数（Alice 种子持有已集齐见证），不是两种方法计数不同的目标数。在 51 个合格目标上，两种方法交付计数不同的只有上面 3 格。
