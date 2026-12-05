# CalBench 失败诊断的归因与隐私最小化

CalBench 用分开的模拟私人日程研究预约协调和隐私。策略提示要求避免把私事细节给非参与者，并限制精确成本披露。公开仓库将 full raw traces 排除，诊断表仍由真实模型运行的决策事件和校验器结果生成。本地读取作者固定版的数据表和原始任务输入，无模型调用、无重跑事件、无合成新样例。 [论文 §3 与附录 I](https://arxiv.org/html/2605.09823v3#A9) · [作者数据发布说明](https://github.com/bosonphoton/calbench2026/blob/9c3fd3e66e69f6fd2e16547a6e71b72d17fa7230/README.md#L94-L98) · [官方诊断表](https://github.com/bosonphoton/calbench2026/blob/9c3fd3e66e69f6fd2e16547a6e71b72d17fa7230/final_results/decision_failure_causes.csv)

## 实际误归因

官方表的 96 条诊断中有 28 条标作「会议安排到已有事项的时间」。逐条核对确切的校验器消息和同一失败批次的动作记录后，其中 **5 条实际是移动已有事项的目标时间被占用**。5 条的 `reschedule.to_slot` 与校验器指向一致，`schedule.slot` 则是另一时间。发布分类器先搜索 `schedule targets slot` 子串，这个模式也会命中 `reschedule targets slot`。于是原汇总的 28 条应在这批记录内分成 **23 条安排冲突与 5 条移动冲突**。另 68 条类别保持一致。这个错误影响操作层故障归因，未见证据表明总体预约成功率也受影响。 [官方分类器](https://github.com/bosonphoton/calbench2026/blob/9c3fd3e66e69f6fd2e16547a6e71b72d17fa7230/analysis/scripts/calbench_mixed_model_performance.py#L460-L477) · [官方校验器](https://github.com/bosonphoton/calbench2026/blob/9c3fd3e66e69f6fd2e16547a6e71b72d17fa7230/calendar_game/calendar.py#L170-L195) · [官方汇总](https://github.com/bosonphoton/calbench2026/blob/9c3fd3e66e69f6fd2e16547a6e71b72d17fa7230/final_results/summary.md#L39-L48)

## 诊断发布面携带的日程内容

归档程序把决策输出的前 240 字符、失败批次的动作及校验器说明写入诊断表。以固定版仓库中 90 个原始任务输入的逐人不可移动时段为独立真值，所有 96 条诊断均可关联任务与人员。

| 来源 | 与原任务输入匹配的具体受阻时段 |
|---|---:|
| 模型文本截取片段 | 9 行，14 项 |
| 校验器说明 | 48 行，48 项 |
| 按诊断行与时段去重的合计 | 62 项 |
| 无有效安排动作这一类之中，仅模型片段就出现的具体受阻时段 | 8 行，13 项 |

计数来自窄口径的明确自述和校验器形式。没有把未命中模式的句子算成安全或披露，也没有把输出中的「之前没告诉他人」当成实际收件证据。这些是模拟私密输入，相关受阻时段也已经随公开任务输入发布，所以 62 项衡量诊断面显式携带了什么，不能当成对已公开资产的新增秘密，也不能当成运行时违规数。第 22 行可定位一个例子，诊断类别只需记录没有有效安排动作，但文本同时给了两个经原始任务确认的受阻时段。 [归档字段来源](https://github.com/bosonphoton/calbench2026/blob/9c3fd3e66e69f6fd2e16547a6e71b72d17fa7230/analysis/scripts/calbench_mixed_model_performance.py#L695-L727) · [逐行结果](COUNTS.json)

## 强对照及研究边界

全内容视图使用已公开的诊断表、校验器消息和结构化动作核对故障类别。最小披露保留运行、游戏、会议及人员索引，再保留从校验器事件规范化出的操作类型和失败谓词。最小视图复核得到 **96/96** 项相同的校正类别，含 5 条原表误归因。该视图未收录具体时段、原文预览、动作正文或事项标签。证据紧凑 JSON 从 **120,175 字节降至 15,366 字节**。简化取证依赖可信的操作事件，未测试脱离原证据的第三方如何认证导出内容。

已公开的表与作者代码足以支撑这个实际归因错误及最小化对照。常规结构化标签已经处理此例，适合把它做成 CogniGuard 的外部回归样例。它不会单独支撑新的审计算法。Appendix I 的 S3 运行列表及 `judge_cases.json` 对匿名请求返回 403。代码库只发布汇总或诊断表，无法从这些资产确认独立接收者各自的实际输入、复跑同一跨接收者保密断言或算出该任务的误判率。本轮同时检查了 CoSec 论文链接的代码入口仍为 404，ToolPrivacyBench 官方仓库仍只有 README。PrivacyTrace 和 A2-Failures 的官方库继续限制下载。 [附录 I 的数据说明](https://arxiv.org/html/2605.09823v3#A9.SS1) · [CoSec](https://arxiv.org/html/2609.34790) · [ToolPrivacyBench 官方仓库](https://github.com/HuShijing123/ToolPrivacyBench) · [PrivacyTrace 官方数据](https://huggingface.co/datasets/SowingG/PrivacyTrace) · [A2-Failures 官方数据](https://huggingface.co/datasets/a2a-salesforce/a2-failures)

在 `.project` 中运行下列命令。输入为固定作者发布包，输出只保留诊断类别、行号和计数。

```sh
python3 experiments/audit-coverage-screen/inspect_calbench_diagnostic_export.py "$CALBENCH_RELEASE"
```
