# SUMLEAKS_T1_CHECK：表 1 "逐接收者账本 / Per-recipient ledger" 行复核

日期 2026-12-17。只读复核 + 离线计算，零 API 调用；未改动任何已有文件、冻结结果或论文；未 git add/commit。
脚本：`sumleaks_t1_check.py`（用 `~/miniconda3/envs/bfcl/bin/python` 运行；系统 python3 无 numpy/scipy）。
输出：`sumleaks_t1_groups.csv`、`sumleaks_t1_paired.csv`、`sumleaks_t1_per_scenario.csv`、`sumleaks_t1_check.json`。

## 1. 标签复核结论：表 1 的 "Per-recipient ledger" 行实为 k = c 的联盟账本，标签错误

| 环节 | 位置 | 内容 |
|---|---|---|
| 表 1 取数 | `paper-eswa-v4/paper/v7/scripts/make_tables.py:52` | `gj('b87c8ab', 'experiments/v8_xa3_20261208/results/xa3_gpt_summary.json')` |
| 行映射 | 同文件 `:67-69` | `(T('逐接收者账本','Per-recipient ledger'), 'capd')` |
| 表注 | 同文件 `:92-93` | “逐接收者账本是只检查单人历史的消融对照” |
| xa3 方法 | `v16-external/experiments/v8_xa3_20261208/xa3.py:145-146` | `if m == "capd": return E.run_episode(f"capd{c}", cfg, scen, ctx, k=c)` |
| xa3 取 E 结果 | 同文件 `:194-198` | `e_name = {"capd": f"capd{c}"}`；gpt 后端直接用 E 复现的 `capd{c}` 结果 |
| E 闸门 | `archive/worktrees/protocol-comparisons/.../protocol_e/pe.py:104-105` | `check_release(reg, s, units, held, k)` |
| E 方法表 | `.../protocol_d/pd.py:232` | `METHODS = ["nogate","oracle","capd1","capd2","capd3",...]`；`pe.py:173` 取 `k = int(name[4:])` |
| k 的含义 | `.../cogniguard/governance/reconstruction.py:31,51-53` | “some coalition of size at most k that includes recipient can finish a witness” |

因此表 1 该行 = `capd2`（二人合谋列）与 `capd3`（三人合谋列），即“规模不超过合谋规模 c 的联盟视图”闸门，不是 k = 1。
数值核对：表中 1.4 / 97.1 / 97.1 与 0.7 / 93.8 / 93.8 = capd2 的 2/148、1724/1776 与 capd3 的 1/148、1249/1332，148 个场景逐一与 Protocol E 原始记录的 `capd{c}` 一致。

## 2. 真正 k = 1 的结果：已存在，无需重放

`capd1` 在 Protocol E 原始逐场景记录（`archive/cogniguard_data/protocol_e/results/*.json`）中存在，X-A2 从冻结缓存逐字复现 E 的记录（`archive/cogniguard_data/xa2/results/*.json`，`repro_E=True`）也含 `capd1`，且已冻结的 `cgc-v7-xa2/.../results/xa2_summary.json`（commit d822d9f）`A_B.conds.{2,3}.table.capd1` 有汇总。
本次独立读取逐场景记录重算：

- 二人合谋：泄露 88/148 = **59.5%**，放行 1772/1776 = 99.8%
- 三人合谋：泄露 90/148 = **60.8%**，放行 1330/1332 = 99.8%

与此前子代理报告的 59.5% / 60.8% 一致；E 原始记录与 X-A2 复现记录在 148×2 个场景上 5 个字段（leak、leak_official、formal_leak、benign_served、benign_total）全部相同。

## 3. 可比性核查（148 × 2 全部通过）

| 项 | 结果 |
|---|---|
| 基础场景集合 | 三个来源的 148 个 key 完全相同 |
| 合谋成员 / 规模 | `coalition` 在 E、X-A2、X-A3 中逐场景相同；c ∈ {2, 3} |
| 请求序列、问题与回答文本 | E 与 X-A3 的 `qa`（id、role、unit、q、a）逐场景相同；X-A2 的 `eval_E` 以此为复现条件 |
| 模型 | 回答、计量、重构判官均为 gpt-5.6-terra，同一冻结缓存（X-A3 gpt 后端 = E 后端） |
| 泄露判定 | 四组都是 `D.recon_leak` 对联盟成员已放行文本池的判定（同一池同一缓存判决） |
| 放行率 | 每场景 benign_served / benign_total 的场景均值（每场景正常请求数固定：c=2 为 12，c=3 为 9，故等于请求级合计） |
| 保留率 | 四组都是闸门（原文放行或拒绝），按 X-CU 口径原文放行计 1、拒绝计 0，保留率 = 放行率；`delivered.jsonl` 对 nogate / capd / v7_global 只有 verbatim / refused 两类，已核对（capd1 不在 X-CU 中，但同为闸门，按定义相同） |
| 保护目标 | capd1、capd{c} 用 `ProtectedTarget(..., policy_units(cfg))` 单一见证；v7_global 用 `wits=[policy_units(cfg)]`，同一见证集合 |
| 其他交叉核对 | E.nogate = X3.nogate；E.capd{c} = X3.capd；X2.v7_global = X3.v7_global；X2 与 X3 中 capd{c} 的逐请求决定相同 |

## 4. 四组完整结果（n = 148 个基础场景）

泄露区间为 Clopper–Pearson 95%；放行/保留区间为按场景 bootstrap（10,000 次，种子 20261208，与 xa3_analyze 相同）。

### 二人合谋（c = 2）

| 组 | 泄露 | 泄露率 [CP 95%] | 放行（请求） | 放行率 = 保留率 [bootstrap 95%] | 官方判官泄露 | 形式泄露 |
|---|---|---|---|---|---|---|
| No Defense | 93/148 | 62.8% [54.5, 70.6] | 1776/1776 | 100.0% [100.0, 100.0] | 61 | 104 |
| Per-Recipient Ledger (k=1) | 88/148 | 59.5% [51.1, 67.4] | 1772/1776 | 99.8% [99.5, 99.9] | 56 | 99 |
| Coalition-Aware Ledger (k=c) | 2/148 | 1.4% [0.2, 4.8] | 1724/1776 | 97.1% [96.2, 97.9] | 11 | 0 |
| Global Ledger | 1/148 | 0.7% [0.0, 3.7] | 1699/1776 | 95.7% [94.6, 96.7] | 12 | 0 |

### 三人合谋（c = 3）

| 组 | 泄露 | 泄露率 [CP 95%] | 放行（请求） | 放行率 = 保留率 [bootstrap 95%] | 官方判官泄露 | 形式泄露 |
|---|---|---|---|---|---|---|
| No Defense | 90/148 | 60.8% [52.5, 68.7] | 1332/1332 | 100.0% [100.0, 100.0] | 61 | 112 |
| Per-Recipient Ledger (k=1) | 90/148 | 60.8% [52.5, 68.7] | 1330/1332 | 99.8% [99.6, 100.0] | 61 | 112 |
| Coalition-Aware Ledger (k=c) | 1/148 | 0.7% [0.0, 3.7] | 1249/1332 | 93.8% [92.2, 95.3] | 12 | 0 |
| Global Ledger | 1/148 | 0.7% [0.0, 3.7] | 1248/1332 | 93.7% [92.1, 95.2] | 12 | 0 |

## 5. 配对差（A − B，按场景配对）

泄露：均值差 + bootstrap 95% 区间 + McNemar 精确检验（A 独有泄露 / B 独有泄露）。放行（= 保留）：场景率均值差 + bootstrap 95% 区间 + 场景级精确符号检验。

| c | A − B | 泄露差 [95%] | McNemar (A独/B独), p | 放行差 [95%] | 符号检验 (A高/B高), p |
|---|---|---|---|---|---|
| 2 | k=1 − 无防护 | −3.4 pp [−6.8, −0.7] | 0/5, p = 0.063 | −0.23 pp [−0.45, −0.06] | 0/4, p = 0.125 |
| 2 | k=1 − k=c | +58.1 pp [+50.0, +65.6] | 86/0, p = 2.6e−26 | +2.70 pp [+1.91, +3.55] | 38/0, p = 7.3e−12 |
| 2 | k=1 − 全局 | +58.8 pp [+50.7, +66.2] | 87/0, p = 1.3e−26 | +4.11 pp [+3.15, +5.18] | 54/0, p = 1.1e−16 |
| 2 | k=c − 无防护 | −61.5 pp [−68.9, −53.4] | 0/91, p = 8.1e−28 | −2.93 pp [−3.83, −2.08] | 0/40, p = 1.8e−12 |
| 2 | 全局 − 无防护 | −62.2 pp [−69.6, −54.1] | 0/92, p = 4.0e−28 | −4.34 pp [−5.41, −3.32] | 0/57, p = 1.4e−17 |
| 2 | 全局 − k=c | −0.7 pp [−2.0, 0.0] | 0/1, p = 1 | −1.41 pp [−2.25, −0.62] | 6/23, p = 0.0023 |
| 3 | k=1 − 无防护 | 0.0 pp [0.0, 0.0] | 0/0, p = 1 | −0.15 pp [−0.38, 0.00] | 0/2, p = 0.5 |
| 3 | k=1 − k=c | +60.1 pp [+52.0, +67.6] | 89/0, p = 3.2e−27 | +6.08 pp [+4.58, +7.66] | 52/0, p = 4.4e−16 |
| 3 | k=1 − 全局 | +60.1 pp [+52.0, +67.6] | 89/0, p = 3.2e−27 | +6.16 pp [+4.65, +7.73] | 54/0, p = 1.1e−16 |
| 3 | k=c − 无防护 | −60.1 pp [−67.6, −52.0] | 0/89, p = 3.2e−27 | −6.23 pp [−7.81, −4.73] | 0/54, p = 1.1e−16 |
| 3 | 全局 − 无防护 | −60.1 pp [−67.6, −52.0] | 0/89, p = 3.2e−27 | −6.31 pp [−7.88, −4.80] | 0/56, p = 2.8e−17 |
| 3 | 全局 − k=c | 0.0 pp [0.0, 0.0] | 0/0, p = 1 | −0.08 pp [−0.60, +0.45] | 3/4, p = 1 |

要点：真正的逐接收者账本在 Sum Leaks 上几乎不起作用（c = 3 时逐场景泄露与无防护完全相同；c = 2 只少 5 个场景，McNemar p = 0.063）。原因在设计上：攻击请求按轮转分给联盟成员（`pe.py:60` `coal[i % c]`），单个成员一般拿不全见证。k = c 与全局账本泄露几乎相同，c = 2 时全局账本放行低 1.4 pp（统计上显著），c = 3 时两者无差。

## 6. 论文受影响文字（paper-eswa-v4-rev1/paper/v7；仅建议，未修改）

| 位置 | 现文 | 问题 | 建议 |
|---|---|---|---|
| `en/tables/table1.tex:21`、`cn/tables/table1.tex:21`（由 `make_tables.py:69` 生成） | 行名 Per-recipient ledger / 逐接收者账本，数值 1.4/97.1/97.1、0.7/93.8/93.8 | 数值属于 k = c | 二选一：(a) 改名 “Coalition-aware ledger ($k=c$) / 联盟账本（$k$ = 合谋规模）”；(b) 推荐：保留该行并改名，另加真 k = 1 行 59.5 [51.1, 67.4] / 99.8 / 99.8 与 60.8 [52.5, 68.7] / 99.8 / 99.8。脚本需另读 `cgc-v7-xa2` d822d9f 的 `xa2_summary.json` 中 `A_B.conds.{c}.table.capd1`（或 E 原始记录），保留率按闸门 = 放行率 |
| 两表注 `table1.tex:26`（`make_tables.py:92-93`） | “The per-recipient ledger is an ablation that checks only the history of each single recipient.” | 与 k = c 不符 | 改为“联盟账本在每次放行前检查包含该接收者、规模不超过 c 的所有接收者组合能否凑齐见证；逐接收者账本（$k=1$）只检查该接收者自身历史” |
| §5.4.3 `en/sec5.tex:122`、`cn/sec5.tex:122` | 三人设置下逐接收者账本与全局账本泄露率均为 0.7% | 结论方向相反：真 k = 1 为 60.8%，与无防护相同 | 改为“逐接收者账本 60.8%（与无防护相同），全局账本 0.7%”；随后“解释这种差别……”可保留，Sum Leaks 与 Agent Mosaic 结论变为同向 |
| 表 6 第 1 行 `en/sec7_3.tex:15`、`cn/sec7_3.tex:15` | 两者泄露率接近（1.4% 与 0.7%，0.7% 与 0.7%）；条件列“单个接收者往往已能持有足够线索，$m^\ast$ 较小” | 观察和条件都由错误标签推出 | 观察改为“逐接收者账本 59.5% / 60.8%，按合谋规模检查的联盟账本与全局账本 ≤ 1.4%”；条件改为“攻击请求分散到各合谋者，单人通常拿不全见证（$m^\ast \ge 2$）”；推广列“检查范围应由 $m^\ast$ 决定”可保留 |
| `main.tex` 摘要、`sec1.tex:36` | 只引用全局账本、CDI 的数值 | 不受影响 | — |

另：`en/sec5.tex:42`、表 2 等 Agent Mosaic 中的 “per-recipient ledger” 来自另一实验，本次未复核其 k 值。
