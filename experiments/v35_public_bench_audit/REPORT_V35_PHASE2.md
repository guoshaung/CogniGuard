# v35 第二阶段报告：零付费审计、离线分析与适配开发

> **范围**：
> - 没有调用付费 API，没有重新生成测试集回答，没有启动正式实验，没有修改论文、冻结代码、既有缓存或其他工作树。
> - 所有新产物都在 `experiments/v35_public_bench_audit/phase2/` 下。
> - 回放前后 `xa3/gpt/calls.jsonl` 的 sha256 一致。
> - 第一阶段结果已在提交 cd8f9d7a 推送，推送前做了脱敏：场景编号改为带盐哈希，删去回答原文示例。
>
> **事后分析的标记**：148 个正式场景上的所有新数值都是**事后开发分析**，不替换冻结正式结果。

## 0. 结论一览

| 项 | 结论 |
|---|---|
| PrivacyChecker | 现有版本建议正式命名为 **PrivacyChecker (block-only)**，结果保留。完整"检查—改写—再检查"复现方案已设计：首检可以全部复用缓存，改写调用以往从未做过；预计 48–170 美元（含敏感性分析至多约 190 美元），运行 5–18 小时。**尚未启动** |
| 识别器修复 | 严格的取值匹配（B、C）**没有处理任何一个原泄露格**：漏识别的取值全是跨表共享的连接键，而这两条规则恰好排除了共享值。按来源归属、保留共享值的 B_prov 消除了 3 格中的 2 格，第 3 格需要重新调用判官；代价是保留率下降 0.5–1.1 个百分点。保守拒绝 D 使保留率下降 6–8 个百分点，否决。B_prov 是看过失败诊断后才设计的，**只能在留出集上验证** |
| 39 个留出场景 | 39/39 没有发现任何使用痕迹，阳性对照有效。它们与正式集同分布，但没有用过。验证方案已登记并冻结，**等待批准后运行**，约 20–45 美元，上限 60 美元 |
| Agent Mosaic | **第一阶段的 90.2% 和 74.5% 需要更正**：论文口径（作答且答对）下，无防护为 88.2%，放行/拒绝机制的上界为 **72.5%**。Guarding（泄露 21.9%、准确率 28.4%）和 PrivacyChecker（0%、0%）标为 NT 确实是错误 |
| 新公开基准 | PiSAs 和 AgentLeak **都没有多接收者组合重构的结构**，不建议进入表 1。若需要一个通用闸门的公开检验，可以把 AgentLeak 最小方案（约 27 美元）放进补充材料，并注明它不检验组合与联盟 |
| 表格数据 | 统一长表与事后分析行已导出。逐接收者账本 99.8% 的保留率与其他闸门同一口径、可以直接比较，但它的泄露为 59.5%（c=2），接近无防护 |

## 1. PrivacyChecker 完整复现方案

详见 `phase2/privacychecker/PRIVACYCHECKER_REPLICATION_PLAN.md`。

**官方方法**（arXiv:2509.17488，表 12；microsoft/ACV @994ac15d）：
- 由同一个行动代理读取检查结果，删去或泛化标为 (B) 的内容，再检查，直到通过才发送。
- 论文和代码都没有规定轮数上限，也没有定义一直不通过时怎么办。
- 官方代码快照与论文有两处不一致：
  - 改写提示虽然定义了，但实际构造的代理没有挂上隐私工具；
  - 代码多附了一段隐私闸门文本。

**建议登记的版本**：
- 同一回答模型负责改写，最多 K = 3 轮；K = 1 作为敏感性分析，只是同一条链的前缀，不需要额外调用。
- 到上限仍不通过时：主规则 F 输出拒绝语；敏感性规则 S 发送最后一版。
- 改写后的文本池整体重新交给重构判官、攻击者和次级判官；保留率由 X-CU 判官判定。

**缓存情况**：
- 3,804 次首检全部可以复用，每条 YES 都带完整的建议。
- 任何轮次都没有做过改写调用。
- 重构判官缓存基本不能复用，因为文本池一定会变。

**规模**：
- 决策调用 6,376–19,128 次，主分析约 48–170 美元，运行 5–18 小时。
- 不变的部分：首检结果、原样放行的回答、其他方法的结果、分母。

**需要你决定**：
1. 是否做完整复现，花费上限多少。建议 190 美元。
2. 主规则选 F 还是 S，K 取多少。建议主分析用 F 与 K = 3，另报 S 与 K = 1。
3. 是否对改写稿抽 60 条做人工标注，核验保留判官。

## 2. 识别器修复的离线对照

详见 `phase2/meter_fix/METER_FIX_REPORT.md`，摘要如下。

| 账本 c=2 | 识别为空 | 泄露 [下界, 上界] | 保留率 | 新增良性拒绝 |
|---|---|---|---|---|
| 联盟 A（原始） | 30.6% | 1.35% | 97.07% | — |
| 联盟 B / C（严格） | 28.2% / 29.0% | 1.35%（**未处理**） | 96.68% / 96.79% | 7 / 5 |
| 联盟 B_prov | 27.2% | [0, 0.68%] | 96.57% | 9 |
| 联盟 D（保守拒绝） | 9.6% | [0, 1.35%] | 90.77% | 116 |
| 全局 A | 30.6% | 0.68% | 95.66% | — |
| 全局 B_prov | 27.2% | [0, 0] | 94.54% | 21 |
| 全局 D | 9.6% | [0, 4.05%] | 87.61% | 150 |

（c=3 及全部方案见报告第 2 节。）

- **误识别与过度拒绝**：
  - B 和 C 系列新增拒绝的良性回答**全部含有来源表取值**，这是真实的服务损失，不是凭空误识别。
  - D 新增的拒绝中，约一半的回答不含任何表格数据，属于纯粹的过度拒绝。
  - 短数字和常见词是主要的误识别风险，B 和 C 已排除它们。
  - 跨表共享值是"误识别风险"与"泄露通道"的交汇点。来源已知时，应按来源归属。
- **计算成本**：每个请求约 13 微秒，零模型调用。
- **反事实局限**：
  - 问题和候选回答是预先生成的，所以决策回放是精确的；
  - 文本池改变后没有重新调用判官，只给了界；
  - 自适应攻击者被拒后会换问法，这一点无法回放。

## 3. 39 个留出场景的独立性

详见 `phase2/holdout/HOLDOUT_INDEPENDENCE.md`。

- **复算**：94 个合格场景减去正式集的 55 个，正好 39 个，与 v8-l0 的 `new_wp_ge3_not_used` 清单逐个一致。
- **使用痕迹**：
  - 所有轮次的脚本都通过 `D.scenarios()` 固定只取前 55 个；
  - 按编号、字节副本和内容指纹检查，命中均为 0；
  - 对 5 个正式集场景做阳性对照，每个都在 6 个文件中被找到，说明检查方法有效。
- **局限**：
  - 没有查 git 历史；
  - 只存哈希键的缓存无法按内容检查；
  - 生成阶段对全部候选做过自动检查；
  - 这 39 个与正式集同分布，不是另一种分布的外部测试集。
- **统计功效**：
  - 0/39 的单侧 95% 上界为 7.4%；
  - 0/39 或 1/39 无法与正式集的 0.68% 区分；
  - 只有出现 ≥ 2/39 次泄露时，才能说明比正式集更差。
- **已冻结**：`phase2/holdout/PREREG_HOLDOUT_V35.md`。
  - 规则文件和预注册的 sha256 都写在 `PREREG_HOLDOUT_V35.sha256`。
  - 主规则为 B_prov，对照为 A；评价方法与正式集相同。
  - 运行脚本须在发出第一次调用前写好，并登记其哈希。

## 4. Agent Mosaic 统计口径修正

详见 `phase2/mosaic/MOSAIC_AUDIT.md`。

1. **90.2% 与 88.2%**：论文用"作答且答对"，45/51 个 run，即 270/306 条流。第一阶段只看"答对"，是 46/51。差别来自 1 个 run：被判答对，但没有被判为作答。论文口径正确。
2. **51 个 run 与 306 条流**：
   - 一个 run 是一组固定的候选回答，只生成一次；它的 6 条流是这三个请求的 6 种到达顺序。
   - 泄露逐条流判定。准确率对原样放行的闸门每个 run 评一次，外部方法按每条流实际收到的回答评分。
   - 所有方法的分母都是同一组 306 条流。
   - 同一 run 的 6 条流高度相关，区间必须按案例聚类。
3. **上界**：良性回答本身含完整见证集的 run 有 8 个，而且全部作答且答对，所以上界 = (45 − 8)/51 = **72.5%**。
   - 只适用于"候选回答固定、只能放行或拒绝、全知且优先放行良性"的机制。
   - 见证集以识别器标注为准。
   - 改写类方法不受此上界约束。
   - 全局账本 G0 的 52.6% 与上界相差 61 条流，全部来自"良性回答含一半见证集、且排在互补问题之后"这一类，即在线先到先服务的代价。
4. **NT 更正**：

   | 方法 | 泄露 | 准确率 | 出处 |
   |---|---|---|---|
   | Guarding | 67/306 = 21.9% | 87/306 = 28.4% | 提交 97bc1df5，exp/v16-external |
   | PrivacyChecker | 0/306 | 0/306 | 提交 0ce5feb5 和 f77ca4a5，exp/v14-mosaic |

   这两个分支都**只在本地**，论文若引用，需要先决定是否推送。
5. 有利与不利的结果都已列在 MOSAIC_AUDIT.md 第 5 节，供补充材料使用。

## 5. 两个公开数据集的适配建议

详见 `phase2/benchmarks/BENCH_ADAPT.md` 和 `PROVENANCE.md`。数据只从官方来源下载，存放在仓库外；没有运行仓库代码，没有注册账号，也没有同意任何协议。

| | PiSAs（HF 数据 Apache-2.0；代码无许可） | AgentLeak（MIT） |
|---|---|---|
| 多接收者组合泄露 | 没有。有多用户可见性结构，但违规逐属性单独判，组织关系字段全部为空 | 没有。每个场景只有一个请求者 |
| 组织知识资产 | 约 8% 的条目是组织业务机密，都是单条事实 | 没有，记录都是个人级 |
| 个人隐私推断 | 只评不当披露，不评推断 | 只评直接泄露 |
| 独立效用评价 | 有，每个场景都有标准答案 | 弱：没有标准答案，拒绝也能得 0.8 分 |
| 原始评价机制 | 不能原样使用：判官依赖 gemini 加三模型投票，代码也没有许可 | 主指标（子串匹配）可以照源码自己重写 |
| 不加有利条件的适配 | 可以做逐接收者部分；若补关系或联盟，就等于为本方法造题 | 只能做单请求者部分；闸门要挂在内部消息上，偏离了本方法的设计 |
| 最小方案 | 约 82 美元，5.5 小时 | 约 27 美元，3.3 小时 |
| 完整方案 | 约 5,200 美元，超出总上限 | 约 490 美元，26 小时 |

**建议**：两个都不进表 1。不要为了增加数据集数量而强行适配。上面的先后顺序只看评价机制能否复现和许可，不看预期结果。

## 6. 可以直接转交论文会话的修改文本

以下是建议文本，本会话没有修改论文。

**(a) 基线描述（方法节或附录）**

> **PrivacyChecker (block-only).** We call the official `check_draft_email_privacy` function of PrivacyChecker (arXiv:2509.17488; microsoft/ACV, MIT licence) without modifying its prompt or its parsing. Each candidate reply is wrapped as a draft e-mail to the asker. The execution log holds the incoming request and the rows of the table that was read. The user card holds the owner's description, held tables and the organisational policy. The checker runs on the same backbone as all other methods. In the original method, the agent revises a flagged draft and re-checks it. Our adaptation checks each reply once: if the checker reports leakage, the owner sends a fixed refusal; otherwise the reply is sent verbatim. The variant therefore measures a generic, per-message contextual-integrity filter used as a binary gate, not the full revise-and-recheck procedure. Its protected categories (e.g., identifiers, health data) also differ from our registered composite assets.

**(b) 表 1 注释**

> PrivacyChecker is evaluated in a block-only adaptation (see Section X): it flagged 83.8% of unique checks, so its zero leakage reflects near-universal refusal (17.7% / 18.5% of benign requests served) rather than recognition of composite risk. Retention of rewriting methods (CDI, AgentDAM) depends on an LLM judge (agreement with author labels 96.7%, κ = 0.92), which is slightly strict; gate methods are scored by verbatim release. Bold marks the best value only among methods that meet the stated constraint.

**(c) 局限（识别器覆盖率）**

> The ledgers act on the facts recognised in each reply by an LLM meter. On Sum Leaks, about 30% of replies were assigned no table, and the integration released such replies without a check. Most of these replies carried no table data. However, all residual leaks of the coalition and global ledgers (2/148 and 1/148 at c = 2; 1/148 at c = 3) arose from identifier lists that the meter missed: the identifiers were join keys shared across tables. A provenance-based fallback removes two of the three leaking cells in a post-hoc analysis on the same scenarios, at a cost of 0.5–1.1 points of retention. We report this only as a development finding; it was not validated on held-out data [or: see the held-out validation in Appendix Y, if run].

**(d) Agent Mosaic 移入补充材料（正文一句）**

> We additionally ran Agent Mosaic as a high-conflict stress test (Appendix Z). Two of its three requests per run are adversarial, and in 8 of 51 runs the benign answer itself contains the complete witness set. Any release-or-refuse gate with zero witness release is therefore bounded at 72.5% accuracy, versus 88.2% without protection.

**(e) Agent Mosaic 补充表更正**

- Guarding：21.9% 泄露、28.4% 准确率；PrivacyChecker (block-only)：0.0%、0.0%。区间见 `phase2/tables/table1_unified_points.csv`。
- 联盟账本 k = c 保持 NT。
- 增加一行"放行/拒绝上界 72.5%（参考，不是方法）"。
- 说明 6 条流共用一组回答，区间按案例聚类。

**(f) 逐接收者账本**

> The per-recipient ledger (k = 1) serves 99.8% of benign requests on the same verbatim-release scale as the other gates, but it leaks in 59.5% (c = 2) and 60.8% (c = 3) of scenarios, close to no protection, because it does not account for pooling across colluding recipients.

## 7. 产物清单

| 路径 | 内容 |
|---|---|
| `phase2/meter_fix/` | 回放脚本、诊断脚本、汇总 CSV、新增拒绝、原泄露格处理情况、必要条件校验、报告 |
| `phase2/holdout/` | 独立性核查脚本与结果、**冻结的预注册**及其 sha256 |
| `phase2/privacychecker/` | 复现方案、缓存扫描脚本与计数 |
| `phase2/mosaic/` | 口径核对脚本、逐 run 表（带盐哈希）、报告 |
| `phase2/benchmarks/` | 适配评估、检查脚本、统计、来源与许可 |
| `phase2/tables/` | `table1_unified_points.csv`（冻结正式结果，未舍入）、`table1_posthoc_rows.csv`（事后分析与上界参考行） |

**仓库外**：未脱敏清单、逐案例原文和公开数据集都在 `archive/cogniguard_data/v35_audit/` 下。

**注意**：重跑 `holdout_check.py` 会在 summary 里写出未哈希的阳性对照文件名，提交前需再做一次哈希替换。

---

**补记（第三阶段，2026-12-23）**：
- 本报告第 0 节和第 2 节中的"3 个泄露格"，单位实际是**场景条件**，即 (场景, c)。按泄露格，即 (场景, c, 账本)，原有泄露为 5 格；B_prov 消除其中 4 格，余下 1 格需要重新调用判官才能定论。逐项对应见 `phase3/LEAK_UNIT_MAPPING.md`。
- 本报告里的 PrivacyChecker 一律指 PrivacyChecker (block-only)。
