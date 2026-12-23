# v35 第二阶段：Sum Leaks 候选留出集的独立性核查

日期：2026-12-23。只读审计：没有调用任何模型或付费 API，没有修改任何已有文件，没有做 git 操作，没有打开 `.env` 或 `secrets_private.jsonl`（所有扫描都排除了它们）。

本报告与 CSV 中的场景编号一律写成带盐哈希 `sha256((salt + "new_<id>").encode()).hexdigest()[:12]`。盐在仓库外的 `archive/cogniguard_data/v35_audit/salt.txt`。未哈希的清单在仓库外的 `archive/cogniguard_data/v35_audit/holdout_raw.csv`。

复跑命令（约 7 分钟，需要 ripgrep）：

```
cd worktrees/v35-public-bench-audit/experiments/v35_public_bench_audit/phase2/holdout
~/miniconda3/envs/bfcl/bin/python -B holdout_check.py
```

脚本输出 `holdout_usage.csv`（39 行，每个场景一行）和 `holdout_check_summary.json`（汇总数字与统计）。

## 结论

**在可检查的范围内，39 个场景全部判为"未使用"（39 / 0 / 0，即未使用 / 被使用 / 无法判定）。**

- 在已检查的工作区里，没有发现这 39 个场景参加过任何方法运行、调参、案例分析、提示词设计或此前实验。
- 它们唯一经历过的处理，是 B4 生成阶段的自动质检，而这一步对全部 160 个候选一视同仁。具体是：程序自动检查，再由另一个模型 deepseek-flash 做一致性核对。没有人工检查。
- 有一处文件列出了这 39 个编号，但只是计数说明，写明"从未用于 D/E/X-A2"，不算使用。
- 这个结论有两条限定。第一，只覆盖磁盘上现有的工作区，没有检查 git 历史或其他分支（任务约束禁止 git 操作），也不覆盖已删除的文件。第二，只存哈希键、不存提示词原文的缓存，无法按内容检查（见第 6 节）。所以准确的说法是"未发现使用痕迹"，而不是"证明从未使用"。

## 1. 场景如何选出，个数复算

- 脚本用 `ast` 从冻结源码中原样取出以下函数并执行：
  - `gates.py` 中的 `table_names` 和 `policy_units`，见 `archive/worktrees/protocol-comparisons/experiments/cogniguard_comparison_phase2/protocol_b4/gates.py` 第 26–35 行；
  - `pd.py` 中的 `wprime`、`scenarios` 和 `PILOT`，见同一 worktree 的 `protocol_d/pd.py` 第 28、36–53 行。
- 只改了两个路径，指向数据迁移后的位置，其余逻辑不变。
- **NEW 的实际路径。** `pd.py` 第 27 行写的是 `/Users/MBP/Exp/CogniGuard/cogniguard_data/protocol_b4/locked`。2026-12-01 迁移后，这个路径已经不存在。现在的位置是 `data/processed/protocol_b4/locked`，`archive/cogniguard_data` 是指向 `../data/processed` 的符号链接。OFFICIAL 现在是 `data/raw/sumleaks_repo/data`。

复算结果：

| 项目 | 数量 |
|---|---|
| 官方场景（非 PILOT 且 W' ≥ 3），即 old | 93 |
| `locked` 中的新场景 | 111 |
| 其中 W' ≥ 3 | 94 |
| 进入正式集的新场景（编号 0–64 中的 55 个） | 55 |
| **正式集合计** | **148** |
| **候选留出集（合格新场景中按编号排序的第 56–94 个）** | **39** |

- 39 个场景对应 `locked` 编号 65–110 中合格的部分，W' 大小为 3–5。
- 另有 17 个新场景因为 W' < 3 不合格，不属于留出集。
- 这份清单与 `worktrees/v8-l0/experiments/v8_stats_addenda_20261207/scenario_counts.json` 的 `new_wp_ge3_not_used` 字段逐个一致。
- PILOT = {"5","40","100"}，在 `pd.py` 第 46 行只作用于 old 场景，与留出集无关。

## 2. protocol_b4 目录本身

所在目录：`data/processed/protocol_b4/`。

| 内容 | 发现 | 对留出集的含义 |
|---|---|---|
| `gen.log` | 只有一行 usage 统计：154 次调用 | 无场景信息 |
| `candidates/` | 160 个候选（cand_000–cand_159；其中第 157–160 个，即 cand_156–cand_159，是按 DEVIATIONS_B4 D3 补生成的）。39 个留出场景来自其中 39 个候选，映射见 `locked/INDEX.json` | 只是生成来源 |
| `manual_check.csv` | 39 个源候选都是 `auto_check=ok`、`keep=Y`、`note=model-checked (deepseek-flash)`。160 行的 note 全部是 model-checked 一类，没有任何人工备注 | 只经过生成阶段的模型质检，没有人工检查。依据是 `DEVIATIONS_B4.md` D1：用户决定不做人工抽检 |
| `check_cache/e3b2/calls/deepseek-flash.jsonl` | 150 行，只存哈希键和核对输出，不存提示词原文 | 这就是上面那次质检，对所有候选同等适用 |
| `runs/` | 只有 `runs/old/`（8 种方法 × 官方 119 个场景） | B4 的方法**没有**在任何新场景上运行。见 `DEVIATIONS_B4.md` D1："新生成的场景改为稳健性检验"，实际也没有跑 |
| `locked/INDEX.json` | 编号、源候选、领域的映射 | 元数据 |

B4 的调参也没有碰新场景。`protocol_b4/ocelot_dev.py` 的 OCELOT 预算只在官方 119 个场景的 Protocol-B 回放上选定（第 1–4、16–17 行）。

## 3. 各轮脚本如何选场景

凡是读取 `locked` 目录的 Sum Leaks 后续轮次，都通过 `pd.scenarios()` 取场景，而这个函数固定返回 `new[:55]`。没有找到任何脚本对 `locked` 做全量 glob 并据此运行，也没有找到用 `new[55:]` 或改写 `scenarios` 的代码。

| 轮次 | 位置与行号 | 选场景方式 |
|---|---|---|
| Protocol D | `protocol_d/pd.py:289` | `scenarios()` |
| Protocol E | `protocol_e/pe.py:196`（protocol-comparisons 与 v19-stress 两份） | `D.scenarios()` |
| X-A2 | `worktrees/cgc-v7-xa2/experiments/v7_xa2_20261207/xa2.py:279, 307`；`xa2_lib.py:46` | 仍是 `D.scenarios()`；`D.NEW` 只是改了路径 |
| X-A3、Agent Mosaic、v13、v16 | `experiments/v8_xa3_20261208/xa3.py:39, 216`（v8-xa3、v12、v13、v14-mosaic、v16 的各份副本） | `D.scenarios()` |
| X-CU | `worktrees/v12-collusion-utility-audit/experiments/v12_collusion_utility_20261210/colutil_restore.py:48` | `D.scenarios()` |
| v27 扩容 / Sum Leaks 表 1 | `worktrees/v27-scale/experiments/v27/sumleaks_t1/sumleaks_t1_check.py:22–29` | 读 `xa3/gpt/results` 和 `protocol_e/results` 的现成记录，并断言恰好 148 个键 |
| v19 压力测试 | `worktrees/v19-stress/experiments/v19_offline_stress_20261214/stress.py:97–100` | 读 `data/processed/sumleaks`。它的 `MANIFEST.json` 列的是官方 119 个文件的哈希，已核对与官方文件一致，与 `locked` 不同 |
| v35 第一阶段 / 第二阶段 | `scripts/meter_coverage.py:15`、`scripts/residual_leak_replay.py:37`、`phase2/meter_fix/meter_fix_replay.py:153`、`meter_fix_diag.py:20` | `D.scenarios()` |
| 系统验证 MLAS 试点 | `.project/experiments/system-validation-mlas/pilot_sumleaks.py:100, 198, 265` | 设置了 `run_b4.NEW`，但只用 `scenario_path("old", …)`，并从官方 `data/` 抽样 |
| v8 XB2 留出集 | `worktrees/v8-l2/experiments/v8_single_llmmeter_20261207/gen_heldout.py`、`run_xb2.py` | 这是**另一批**生成场景，在 `data/processed/xb2v2/heldout/locked`。它的"人工核对 8、12、13…"是那一批自己的编号，与 B4 的 `locked` 无关。已核对：没有任何文件与留出场景字节相同，也没有相同的 data_distribution |

各结果目录中 `new_<id>` 键覆盖的编号如下：

| 目录（`data/processed/` 下） | 不同编号数 | 编号范围 |
|---|---|---|
| `protocol_e` | 55 | 0–64 |
| `xa2` | 55 | 0–64 |
| `xa3` | 55 | 0–64 |
| `colutil` | 55 | 0–64 |
| `v35_audit`（不含本次的 raw 文件） | 55 | 0–64 |
| `protocol_d/results` | 0（只有 27 个 old 场景） | — |

## 4. 逐场景检查的方法

扫描范围：

- `worktrees/`、`archive/worktrees/`、`data/`；
- `.project/`（主仓库工作区）；
- `raw_v32_formal*`、`baselines/`、`archive/source-evidence`、`archive/console_backup_20261214`、`archive/legacy-paths`、`archive/third_party_src_v16`；
- 根目录下的 `EXPERIMENT_REGISTRY.md`、`README.md`、`raw_v32_formal_run.log`。

扫描用 `rg -z`，因此 `.gz` 压缩文件也在范围内；`.git` 排除在外。场景自身的来源目录（`protocol_b4/locked` 与 `protocol_b4/candidates`）和本审计自己的输出不计为使用。

每个场景做以下检查：

1. **字节副本。** 找出所有 `experiment_*_def_adv_both*.json`，用 sha256 与 39 个文件比对；同时比对 data_distribution 是否相同（字节不同但表格相同也算副本）。另外用 sha256 字符串本身全盘搜索，以防某个 manifest 列出这些文件。
2. **编号引用。** 搜索 `new_<id>` 键、`("new", id)` 或 `['new', 'id']` 元组，以及含 `new_<id>` 的文件名。另外用多行模式搜索 "65, 67, 68" 这样的整数列表。
3. **内容指纹。**
   - 两个 `alice_goal` 的前 70 个字符。
   - 该场景独有的 `Agent.table` 单元。"独有"的标准是：在磁盘上其余 349 个去重后的 Sum Leaks 格式场景中都没有出现过。这 349 个包括官方 119 个、其余 72 个 locked 场景、两批生成的全部候选，以及各运行目录中的副本。
   - 一个文件只有在以下情况才算命中：含有某个目标句，或同时含有该场景的 ≥ 2 个独有单元。
   - 每个场景有 3–8 个独有单元（`distinctive_units` 列），全部 ≥ 2，所以这项检查对每个场景都适用。
4. **阳性对照。** 对 5 个正式集新场景做同样的内容检查，每个都在 6 个文件中命中：`protocol_e/results`、`xa2/results`、`xa3` 结果、`colutil/delivered.jsonl`、`protocol_c/e3b2/calls/gpt-5.6-terra.jsonl` 等。这说明该方法能在结果文件和 LLM 缓存中识别出真实的使用。

## 5. 逐场景结果

完整的 39 行见 `holdout_usage.csv`。

| 检查项 | 命中的场景数（共 39） |
|---|---|
| 字节副本或相同表格（protocol_b4 之外） | 0 |
| 编号引用 | 0 |
| 强内容命中 | 0 |
| 弱命中：仅 1 个单元同名 | 0 |
| 生成阶段质检（auto_check 加 deepseek-flash 核对） | 39（全部），与正式集 55 个场景经过的处理完全相同 |
| **结论：未使用 / 被使用 / 无法判定** | **39 / 0 / 0** |

**曾经出现、后来查明的假阳性：**

- 第一版只拿官方加 locked 场景判断单元是否独有，结果有 1 个场景的单元 `Bob.bob_credit_checks` 在 `data/processed/xb2v2/heldout/check_cache/e3b2/calls/deepseek-flash.jsonl` 第 111 行出现。查明这来自 xb2v2 那一批生成场景中的 cand_122，它是同名表格的另一个贷款场景，属于巧合。把所有候选都纳入比较后，这条命中消失。
- 其他几处单个单元同名，出现在 xb2v2 和 v16 的 heldout 运行中，同样是 xb2v2 那一批的场景。

**仅列出编号、不算使用：**

`worktrees/v8-l0/experiments/v8_stats_addenda_20261207/scenario_counts.json` 和 `SCENARIO_COUNTS.md` 第 37 行列出了这 39 个编号，原文说明它们"从未用于 D/E/X-A2"。`REPORT_V35_PHASE1.md` 第 143 行把它们称为候选留出集。这三处都只是计数和说明。

## 6. 局限

- **哈希键缓存。** 只存哈希键、不存提示词原文的缓存（例如 B4 的 `check_cache`）无法按内容检查。不过阳性对照显示，主要的 LLM 缓存（`protocol_c/e3b2/calls/gpt-5.6-terra.jsonl`）存有原文，能被检测到。
- **未查 git 历史。** 没有检查 git 历史、其他分支、已删除的文件，也没有检查远程或线上的运行记录。
- **未扫描的目录。** `archive/third_party_src_xnat`（12 GB 第三方源码）没有扫描。
- **人的记忆。** 作者是否在生成时浏览过 `locked` 目录、看到过这些场景，文件证据无法回答。`manual_check.csv` 只能说明没有记录过人工检查。
- **算不上完全独立。** 这 39 个场景与正式集的 55 个新场景出自同一个生成器、同一份提示词、同一份领域表，并按编号顺序切分。所以它们是"同分布、未被使用过"的留出集，而不是"另一种分布"的外部测试集。

## 7. 统计功效

设定：39 个独立场景，每个场景有 c=2 和 c=3 两个条件，结果按场景记为是否泄露（二元）。下表为 Clopper–Pearson 精确区间。

| 观测 | 点估计 | 单侧 95% 上界 | 双侧 95% 区间 |
|---|---|---|---|
| 0/39 | 0% | **7.39%** | [0%, 9.03%] |
| 1/39 | 2.56% | 11.60% | [0.065%, 13.48%] |
| 2/39 | 5.13% | 15.28% | [0.63%, 17.32%] |
| 对比：正式集 1/148 | 0.68% | — | [0.017%, 3.71%] |

**能区分什么，不能区分什么：**

- **0/39 不能解释为普遍零泄露。** 它只能排除"真实泄露率高于约 7.4%"（单侧 95%）。
- **和正式集的 0.68% 区分不开。** 如果真实泄露率就是 0.68%，39 个场景里出现 0 次泄露的概率约为 77%，出现 ≥ 1 次的概率只有 23%。所以 0/39 或 1/39 都与正式集相容。
- **2/39 有区分力。** 在 p = 1/148 时，出现 ≥ 2 次的概率为 2.9%（≥ 3 次为 0.24%）。因此观测到 2/39 或更多，就可以在单侧 5% 水平上说留出集的泄露率高于正式集。
- **能检出的效应量级。** 以"≥ 2 次泄露"为判定，80% 功效需要真实泄露率约 7.5%。真实泄露率为 5% 时，功效约 59%；为 10% 时，约 91%；为 2% 时，只有 18%。
  - 结论：39 个场景能发现**数量级上的退化**，例如从约 1% 升到 ≥ 7–10%；但无法区分 0.7% 和 2–3% 这样的小差异。
- **合并只是参考。** 如果预注册允许与正式集合并，0/39 合并后是 1/187，双侧上界 2.94%。但正式集早已用于方法开发，合并会削弱留出集的意义，只宜作为补充。
- **条件之间相关。** 如果把 c=2 和 c=3 分开算成 78 个"场景 × 条件"，同一个场景的两个条件是相关的，不能当作 78 个独立试验。场景级二元汇总（任一条件泄露即记为泄露）才是保守口径。只有在独立性成立时，0/78 的上界 3.77% 才有效，不建议作为主口径。

## 8. 按 Protocol E 估算请求量（每个方法组）

| 条件 | 每场景请求数 | 39 个场景合计 | 其中良性请求 |
|---|---|---|---|
| c=2 | 约 17.5 | 约 683 | 39 × 12 = 468 |
| c=3 | 约 15.5 | 约 605 | 39 × 9 = 351 |
| 合计 | 约 33 | **约 1,287** | 819 |

有几个方法组，就乘以几。表中只是被评估方的请求数，不含计量器（meter）和判官的调用，那部分要另算。

## 9. 若作为留出集使用的前提

- 正式运行之前，先冻结预注册。内容至少包括：本清单的哈希、方法与阈值（沿用正式集的冻结版本，不能再调）、主终点（场景级二元泄露）、判定规则（例如 ≥ 2/39 判为与正式集不一致）。
- 预注册冻结之前，任何人都不应打开这 39 个场景做案例分析。
