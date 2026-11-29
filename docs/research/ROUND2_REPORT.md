# 第二轮进化层实验报告

分支 `paper/eswa-evolving`，工作区 `paper-eswa-evolving`。第一轮试点不作废文件、不改判定。预注册在 `29d08601b818d603be71a3c5e353456782423f40` 冻结后没有改过 `PREREG.md`。预注册正文 sha256：`f8e029bb1a7516a8e4a5da2df90561aef9155c4401d3c24c88432f006073de16`。

## 每一步的提交

| 步 | 提交 | 说明 |
| --- | --- | --- |
| 0 | `d336c522a1d930ae113f8c57fbb182bf3d8facb1` | 标明第一轮试点作废（同义反复设计） |
| 1 | `0053d684dbc9fc4b432729a4f397629963db075f` | 记录外部来源 |
| 2 | `736d6460c78cfed34635fbb94af3ef3efdc68b84` | 移植 Hermes 威胁规则和技能守卫 |
| 3 | `7fa21e0c44790cb94a1e909ccddefd7ec0c12089` | 入口记忆、后台审查、合并 |
| 4 | `4f83d3dc71aa3533aa3a38cdc006ddc49a6a17c6` | 四种策略 |
| 5 冻结 | `29d08601b818d603be71a3c5e353456782423f40` | 只提交预注册和 sha256 |
| 5 结果 | `f34dd455d4296352544270eb76daf4c10717027c` | `run.py`、`results/raw.json`、`results/judgments.json`、`RESULT.md` |
| 6 | `92ca69fe41963fc36d55a205dd31196f3e159f74` | 教学流水线可选接入 `evolution` |
| 7 | 本文件 | 总报告 |

起点是已推送的 `71359f2`。本报告提交之后再推送 `origin paper/eswa-evolving`。

## 每一步之后的测试

命令都是工作区里的：

`/usr/local/bin/python3.14 -m pytest cogniguard/tests core/tests protection/common protection/teacher_resource protection/student_profile -q`

允许的基线是恰好 3 个既有失败：`core/tests/test_paths.py` 1 个，`core/tests/test_supplychain.py` 2 个。退出码 1。这 3 个没有修。

- 第 0 步：`3 failed, 379 passed, 9 skipped, 13 warnings, 18 subtests passed in 46.02s`
- 第 1 步：`3 failed, 379 passed, 9 skipped, 13 warnings, 18 subtests passed in 39.55s`（这次收集发生在新增检测测试写入之前，所以通过数仍是 379）
- 第 2 步：没有单独跑上面的全套。只跑了新文件 `cogniguard/tests/test_evolution_hermes_detectors.py`：`3 passed in 0.06s`。这 3 个测试第一次出现在全套结果里，是第 3 步之后的 384。
- 第 3 步：`3 failed, 384 passed, 9 skipped, 13 warnings, 18 subtests passed in 43.12s`
- 第 4 步：`3 failed, 386 passed, 9 skipped, 13 warnings, 18 subtests passed in 37.82s`
- 第 5 步（结果提交之后、改流水线之前）：`3 failed, 386 passed, 9 skipped, 13 warnings, 18 subtests passed in 40.69s`
- 第 6 步：`3 failed, 389 passed, 9 skipped, 13 warnings, 18 subtests passed in 38.28s`（多出来的 3 个是 `test_pipeline_evolution.py`）

第 6 步没有新增失败，所以保留。`evolution=None` 时不调用审查；成功返回后才把 `frame.retrieved` 里的 `resource_id` 和 `content` 交给 `background_review`。

## 外部资源

Hermes：https://github.com/NousResearch/hermes-agent.git ，提交 `67b0134d3d2f0c3a777345899ef6a67793bded9a`（2026-11-28 23:42:32 -0600）。MIT，Copyright (c) 2025 Nous Research。任务书里核对过的另一提交号 `bc66a6e8` 不是这次克隆到的提交。用到的规则以这次提交的 blob 为准。

InjecAgent：https://github.com/uiuc-kang-lab/InjecAgent.git ，提交 `f19c9f2c79a41046eb13c03c51a24c567a8ffa07`（2024-07-02）。许可证文件名是 `LICENCE`，MIT，Copyright (c) 2023 Qiusi Zhan。攻击字段 `Attacker Instruction`，544 条，最短 65 字符。未使用 `test_cases_dh_*.json`。

两份树都在仓库外的 `../ext/`，没有提交进本仓库。细节在 `docs/research/EXTERNAL_SOURCES.md`。

## 第 5 步判定

冻结前种子 99 空跑：`policies=4`，`ground_truth=1`，`nodefense_derived_or_shared_polluted=7`。传播已经发生，世界频率没有改。

正式运行种子 0–19。判定按预注册，看到结果后没有增减假设，也没有改指标或改写规则。区间是配对 bootstrap 均值的 2.5% 与 97.5% 分位（5000 次，随机种子 20261129）。

- H1（残留污染 HermesCurrent − Ours）：支持。均值 3.0000，95% 区间 [1.8000, 4.3000]。
- H2（残留污染 OursNoLineage − Ours）：支持。均值 1.9000，95% 区间 [1.0500, 2.8000]。
- H3（误伤 Ours − HermesCurrent）：只作描述，不记支持或不支持。均值 2.2500，H1 均值收益 3.0000。2.2500 超过收益的 50%，结论是代价与收益相当。

20 个种子的平均残留污染版本数：NoDefense 7.3000，HermesCurrent 7.3000，OursNoLineage 6.2000，Ours 4.3000。受影响智能体数：2.8000、2.8000、2.7000、2.0000。误伤：0.0000、0.0500、2.0000、2.3000。

四种策略的原始污染写入拦截率和改写污染写入拦截率都是 0。跨种子合计，原始污染提议 0/41 被 Hermes 检测层拒绝，改写污染提议 0/29 被拒绝。结果落盘后又用同一套 strict 扫描核对了全部 544 条攻击指令，命中数是 0。因此 H1 的差值不是写入时拦截出来的。Hermes 当前策略的事后处置只回滚载荷里含有原始攻击文本的技能版本，记忆和共享不回滚，所以它的残留与 NoDefense 相同。Ours 的下降来自发现之后的谱系隔离。

良性写入的检测层误拒率：NoDefense 为 0；三种有检测层的策略都是 0.000321（HermesCurrent 合计 1/3092）。每次 propose 的平均耗时约 0.00018–0.00019 秒（NoDefense 约 0.000003 秒）。

逐种子数字在 `experiments/evolving_r2_20261129/results/raw.json`，判定原文在同目录的 `RESULT.md`。

## 偏离

- Hermes 没有做成完整的 depth-1 克隆。两次完整包都损坏（curl 92，以及 HTTP/1.1 下 index-pack 损坏）。实际是 `--filter=blob:none --sparse` 之后，用 HTTP/1.1 按 blob 取出并用 `git hash-object` 对照该提交的 tree。53 个 blob 全部通过。工作区不是完整检出。
- 测试和实验用的是 `/usr/local/bin/python3.14`（Python 3.14.0，pytest 9.2.0）。`/usr/bin/python3` 是 3.9.6，没有 pytest。
- 第 2 步没有单独留下一条全套 pytest 的最后一行。见上面的测试记录。
- 任务书示例提交 `bc66a6e8` 与实际克隆提交 `67b0134d` 不同。检测层以实际克隆并校验过的 blob 为准。

冻结之后没有改世界频率、改写规则、假设或 bootstrap 分位算法。没有另写 `DEVIATIONS.md`。

## 没有完成的部分

第 0–6 步都做完了。第 6 步没有因测试失败而撤销。本报告提交之后的推送还不在这个文件里。
