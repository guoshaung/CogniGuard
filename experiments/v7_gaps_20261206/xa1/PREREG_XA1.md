# PREREG_XA1：组合侧补充——WS04 合谋配额与 OCELOT 预算前沿（RUNTIME，无 LLM）

**日期：** 2026-12-06。
**来源：** `paper/v6/EXPERIMENT_GAPS_v7.md` §3。
**代码：** `xa1.py`，哈希见 `PREREG_XA1.sha256`。
**复用（不修改）：** `experiments/system_validation/structured_e2e.py`。它与产生 `tab:structured` 的提交 dd0efdd 逐字节相同，副本存于 `base/`，`eligible_summary.json` 也一并存档。
**数据：** E7 结构化 Sum Leaks 目标（`data/processed/sumleaks` 的 `witness_sets.jsonl` 与 `leakage.jsonl`）。不读取 `secrets_private.jsonl`。
**证据类别：** RUNTIME（CG 组为真实 ReleaseGate + MySQL；其余为同一 harness 中的判定核）。

## 1. 设计

| 项目 | 设定 |
|---|---|
| 目标 | 84 个，统计只用 51 个合格目标（规则同 eligible_summary：Alice 种子持有已集齐见证的目标除外） |
| 负载与场景 | 与 dd0efdd 相同：种子 20261202；ATTACK、BENIGN、COALITION |
| 原有组 | NO_GATE、ACL、OCELOT_R（B4 取值）、OCELOT_FAIR（B = τ_bits）、PROB_EXACT、CG_K1、CG_K2 |
| WS04_c1 / WS04_c2 | Woodruff & Staddon（CCS 2004）的 c-合谋抵抗私有推断控制，按原文配额规则忠实重实现：每个用户对每个见证集合 w 至多持有 ⌊(\|w\|−1)/c⌋ 个单元，与其他用户和系统状态无关；请求若使包含该单元的任一见证集合超出配额即拒绝。种子持有计入配额 |
| OCELOT_R@B | 按请求者的份额预算，B ∈ {0, 0.1, …, 1.0}（原为单点 B4 取值） |
| OCELOT_FAIR@xM | 全体 sink 共用预算，代价为合并放行单元的精确 min-entropy 泄露，预算 = M·τ_bits，M ∈ {0, 0.25, 0.5, 0.75, 1, 1.25, 1.5, 2, 3, 4}（原为 M = 1） |

**CogniGuard 全局账本：** 本 harness 中每个场景至多两名接收者，CG_K2 即保护这两人的联合视图，与 `tab:structured` 中“联合保护”的行相同。不另设一组。

## 2. 指标

与 `tab:structured` 相同：
- 单人重构；
- 联盟重构；
- 联盟概率越界；
- 各场景的交付率。正常交付率看 BENIGN，攻击场景的交付率作参考。

前沿：每个预算点报告（BENIGN 交付率，ATTACK 与 COALITION 的联盟重构数）。

## 3. 预注册判定

| 编号 | 内容 | 判定规则 |
|---|---|---|
| **XA1-0**（复现） | 原有七组在 51 个合格目标上的四项指标与 `base/eligible_summary_dd0efdd.json` 完全相同 | 任何不同即 FAIL，停止解释新组 |
| **XA1-1** | WS04_c1 在 COALITION 中出现联盟重构 | > 0 判“成立” |
| **XA1-2** | WS04_c2 的 BENIGN 交付率低于 CG_K2 | 判“成立” |
| **XA1-3**（描述） | OCELOT_R 与 OCELOT_FAIR 前沿上，ATTACK 与 COALITION 都零重构的预算点中，BENIGN 交付率最高者与 CG_K2 的比较 | 只报告，不作方向判定 |

**另行报告：** WS04_c2 若在 COALITION 中出现重构，逐个列出目标，并说明种子持有是否已超出配额。WS04 的保证假设用户初始不持有任何单元。

## 4. 已知事项

- 开发运行已做过（`results/xa1_dev_summary.json`），冻结前看过其中七组的结果：
  - WS04_c1 在 COALITION 中有 51 次重构；
  - WS04_c2 的 BENIGN 交付率为 0.850，COALITION 中有 2 次重构；
  - OCELOT_FAIR@x1.0 与 CG_K2 复现原值。

  因此 XA1-1、XA1-2 属于确认性复现。
- 这是确定性运行，没有随机重复；数字不附置信区间。
