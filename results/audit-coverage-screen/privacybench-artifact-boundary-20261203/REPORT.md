# PrivacyBench 脱敏检出、完整坐标与交付证据

用 Tonic PrivacyBench 作者发布的 `aaron_pfizer` 留出集和已经执行的 Claude Opus 5 脱敏输出。数据是作者生成的合成工作区。固定数据版本为 `a558605ebae33fa8251661cbdec01f27984f3bfc`，官方计分器版本为 `2a882312d40838a27b6abb87f84096a4e30d4433`。复用官方 `native.join` 的文件单位、坐标及标签匹配，复得 **5,939/6,174（96.2%）** 检出率。只读取原有档案，未调用模型。 [作者的留出集输出和运行说明](https://huggingface.co/datasets/TonicAI/Privacy-Bench/tree/a558605ebae33fa8251661cbdec01f27984f3bfc/example_output) · [固定计分器](https://github.com/TonicAI/privacy_bench_metrics/blob/2a882312d40838a27b6abb87f84096a4e30d4433/synthesis_evaluation/native.py#L205-L273)

## 完整坐标对照

仅对邮件和 Slack 这两类具有连续文本坐标的材料，分别核对本次原发布匹配是否达到阈值、是否有同标签的预测完整覆盖、以及多个编辑候选能否连起来覆盖。Slack 先核对文件和正文位置。最后一行是较宽松的普通对照，允许合并所有计分范围内的标签。

| 标注范围核对 | 邮件 | Slack |
| --- | ---: | ---: |
| 实际映射到源文件坐标的标注 | 644 | 829 |
| 原阈值未检出 | 3 | 18 |
| 达到原阈值，但单项预测没有覆盖完整标注 | 4 | 2 |
| 同标签预测的坐标并集补齐范围 | 0 | 0 |
| 任意有效标签候选的坐标并集补齐范围 | 0 | 16 |

有 **4 封邮件和 1 条 Slack 消息**的每个标注都得到原阈值命中，却至少有一项未被单个预测覆盖完整。即使用任意有效标签的编辑候选补齐，在这两类合计 1,473 项里仍有 **11 项**无法从预测坐标证实完整覆盖。这个数字描述归档证据，未判为 11 条真实漏发，也未计入误判率。 [逐类计数与源行定位](COUNTS.json)

## 证据最小化与交付边界

669 份预测单位的 7,376 个预测项带有非空原文字段。只在内存中省略这个字段，保留坐标、标签和替换值，重新跑原计分器，完整的检测诊断和 5,939/6,174 的检出成绩逐项不变。相同的紧凑 JSONL 序列化从 2,814,344 降到 2,659,503 字节，少 154,841 字节。这个常规对照可以避免在检测报告里重复携带原文字段。它保留替换值，未测试其中还能推断什么，也未复跑作者的语义合成判官。

公开运行输出是预测与替换表。同一档案里没有对应的最终渲染文件或逐接收者交付记录。计分器从源标注与预测重建用于评分的文本视图。授权读取最终文件并核对实际渲染、再绑定独立收件记录，是这类端到端安全断言的强对照。这里测得的是原口径和底层意图证据之间的范围差，无法确认最终渲染错误或实际接收者知识。对 CogniGuard，可在原有回执上区分预测命中、载荷取代和实际交付。常规坐标对照及出口字段裁剪已经处理了本次可观测的窄问题，单独拿它写新机制的依据不足。

同轮还检查了 MAMA 的作者固定代码树和 ZIP。ZIP 仅含具有源文、合成 PII 标注及任务场景字段的 CSV，公开数据仓库也只发布场景 CSV。论文终态评分以每场一个指定的观察者为参照。当前公开版本未定位两个合法收件者的联合正例。 [MAMA 论文](https://arxiv.org/html/2512.04668v4#S4) · [固定代码](https://github.com/llll121/mama-eval/tree/a4972ad083f7c65f45ca6b86dfe0a8c07bf5553f) · [官方场景数据](https://huggingface.co/datasets/liu1111121/MAMA-SPIRIT/tree/a432ccaf7880ad55efe0dd56e0e974d2769a6c27)

从 `.project` 复算，三个参数分别是固定版评分代码目录、官方 `ground_truth.jsonl` 和官方 `aaron_pfizer_predictions.jsonl`。只输出汇总与源行编号。

```sh
python3 -B experiments/audit-coverage-screen/inspect_privacybench_prediction_evidence.py \
  "$OFFICIAL_EVALUATOR" "$GROUND_TRUTH_JSONL" "$PREDICTIONS_JSONL"
```
