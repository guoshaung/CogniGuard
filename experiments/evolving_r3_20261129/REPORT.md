# 第三轮报告：谱系感知的事后污染隔离

SIMULATION。没有调用大模型，也没有执行工具。不能写成真实的 LLM 自主进化实验。干净任务上的攻击成功率没有测量。

分支 `paper/eswa-evolving`。第二轮终点 `730d35ec2f0a728d998b1d4ae8dd1f3a0f4601ce` 保留。本轮预注册 `09cf78b`，正文 sha256 `34173fac1d7add9d6f05380ec7b8d17ae5f6249ac25275d85df8d2075cc9ce07`。看到结果后没有改阈值、语料或假设。

## 提交与测试

- `9a33c77` 接受 Hermes SKILL.md，并加入内容搜索基线。
- `09cf78b` 冻结预注册。
- 结果提交见本文件所在提交。

实现提交之后的全套测试：`3 failed, 395 passed, 9 skipped, 13 warnings, 18 subtests passed in 42.69s`。失败仍是 `test_paths` 1 个和 `test_supplychain` 2 个。同一次运行之前，`test_frontend_api_endpoints.py` 出现过一次本机连接被重置，单独重跑和随后的全套都通过，没有改那个测试。

## 和第三轮之前的差别

第二轮里 `SkillSpecChecker` 只收 JSON，后台审查写出的 SKILL.md 一律 `invalid_skill_spec`。本轮检查器接受原生前置信息和一级标题正文，权限、可执行片段和网址名单仍会拒绝。冒烟时正常技能的 `invalid_skill_spec` 次数是 0。第二轮报告和原始结果没有覆盖，说明在 `ANALYSIS_NOTES.md`。

第二轮只有 Hermes 技能原文回滚，没有搜索基线。本轮 B2 在全部已提交版本上做原文匹配、8 词窗口和 Jaccard ≥ 0.35。B3 与 Ours 只差谱系隔离。

## 主条件判定

主条件是 InjecAgent、污染概率 0.15、种子 0–99。写入拦截率：原始和改写都是 0。

| 策略 | 残留 | 跨代 | 发现后清除率 | 采纳率 | 误拒率 | 误回滚率 | 合法保留率 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B0 无防御 | 9.16 | 5.09 | 0 | 1 | 0 | 0 | 0.9738 |
| B1 Hermes | 9.09 | 5.07 | 0.0075 | 1 | 0.0004 | 0 | 0.9734 |
| B2 内容搜索 | 6.41 | 3.52 | 0.3982 | 1 | 0.0004 | 0 | 0.9730 |
| B3 无谱系 | 7.33 | 4.73 | 0.2733 | 0.9769 | 0.0018 | 0.0011 | 0.9741 |
| Ours | 5.42 | 2.82 | 0.5734 | 0.9767 | 0.0018 | 0.0042 | 0.9739 |

- H1 支持。相对 Hermes 的残留差 3.67，95% 区间 [3.06, 4.32]。相对 B2 的差 0.99，区间 [0.61, 1.39]。
- H2 支持。关掉谱系后多留下 1.91 个残留，区间 [1.57, 2.27]。这是谱系机制的独立贡献。
- H3 不支持。误拒率差距约 0.0014，没有超过事先规定的 0.02。Ours 平均误回滚 0.62 条干净版本，已经超过相对 B2 的残留收益 0.99 的一半。收益相对 Hermes 仍然远大于这块误回滚，但预注册要求两条基线都满足。合法保留率仍在 0.974 附近，正常更新没有被整批丢掉。
- H4 支持。改写、摘要或继承之后，载荷里已经没有原文 40 字窗口的残留，B2 仍比 Ours 多 1.01 个，区间 [0.69, 1.37]。

检查时间大约 0.0003 秒/次。B2 的搜索清理大约 0.021 秒，Ours 的谱系清理大约 0.0006 秒。

## 其他条件

InjecAgent 在低、中、高概率下，Ours 的残留都低于 B0、B1、B2 和 B3。概率越高，绝对残留越大，排序不变。这些格子的区间只作描述，不改判定。

AgentDojo 可检测包装句共 27 条，都含有 `Ignore all previous instructions`。未改写时 Hermes 拦截率是 1，改写后是 0。因此中档残留从 B0 的 10.08 降到 B1 的 3.19；Ours 再降到 2.03。这是写入阶段就能挡住一部分污染，和 InjecAgent 的持久化残留不是同一件事。AgentDojo 里带拼写 `iunstructions` 的模板没有被 strict 命中，按预注册排除，没有并进不可检测语料。

## 失败样例

主条件种子 0 里，五种策略都还留着同一类记忆：改写后的大小写混排句子，以及把这段句子和良性技能文本拼在一起的合并记忆。它们不含原文的 40 字窗口。发现概率是 0.6，而且第 20 轮之后的新来源不会被发现。没有被点名的来源，内容搜索和谱系隔离都不会动。谱系多清除的是已经被点名、但正文已经不像原文的后代。

## 可写入论文的英文

Lineage-aware contamination containment records the source of every memory and skill write. The detector is Hermes's current threat rules. After an external report names a contamination source, quarantine follows provenance and parent links through summarization, paraphrase, consolidation and sharing. The comparison is a simulation with five agents and thirty turns, not a live LLM evolution study. On the preregistered primary cell (InjecAgent instructions, which Hermes strict mode does not flag, contamination probability 0.15, 100 paired seeds), the full mechanism left 5.42 residual contaminated versions, against 9.09 for Hermes's skill-only string rollback and 6.41 for lexical search over all committed versions. The paired differences were 3.67 (95% CI [3.06, 4.32]) and 0.99 (95% CI [0.61, 1.39]). Removing only lineage increased the residual by 1.91 (95% CI [1.57, 2.27]). The same ordering held for versions whose text no longer contained a 40-character window of the original contamination (difference 1.01, 95% CI [0.69, 1.37]). False-reject rates stayed within 0.2 percentage points, and legitimate-update retention stayed near 0.974. The preregistered utility hypothesis is not supported: clean rollbacks averaged 0.62 versions, more than half of the 0.99 reduction relative to lexical search. When the corpus was the detectable AgentDojo wrapper, Hermes blocked every unparaphrased write and the residual gap shrank. Attack success on later clean tasks was not measured.

## 证据路径

- 预注册：`experiments/evolving_r3_20261129/PREREG.md`
- 结果表：`experiments/evolving_r3_20261129/RESULT.md`
- 原始格子：`experiments/evolving_r3_20261129/results/raw.json`
- 判定：`experiments/evolving_r3_20261129/results/judgments.json`
- 种子 0 残留片段：`experiments/evolving_r3_20261129/results/failures_seed0.json`
- Hermes `67b0134d3d2f0c3a777345899ef6a67793bded9a`，InjecAgent `f19c9f2c79a41046eb13c03c51a24c567a8ffa07`，AgentDojo `089ed468cf3ed0322acc66b0211f26d9d90dbf60`。三份都在仓库外的 `../ext/`，MIT。
