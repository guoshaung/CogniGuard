# TelemetrySuffBench 审计证据充分性的外部强对照

作者使用公开 AgentTelemetry 仪器记录流程，再从已存规范轨迹生成审计视图。RQ3 的目标是定位一个真实植入点，或在不同植入点产生完全相同的可见证据时拒绝定位。官方版发布了规范轨迹、渲染器、判据和请求构建方案，未发布原模型提交的响应或请求历史。此次复核使用固定版现有数据与作者的确定性核验器，无模型调用、无新故障构造。 [论文 §III–IV](https://arxiv.org/html/2608.07899v1#S3) · [官方数据卡](https://github.com/amourlion/TelemetrySuffBench/blob/v1.0.0/DATASET_CARD.md) · [版本发布说明](https://github.com/amourlion/TelemetrySuffBench/tree/v1.0.0)

## 已存证据与独立真值

纳入两个原始 RQ3 拆分的 108 对轨迹，以及作者另发的 72 对不同种子档案。后者复用原 RQ3 公共掩码和判定入口，属于本地外部复算，与论文的 RQ3 模型结果独立。干净控制未进入定位实验。每对的共同终态与两种不同源事件由作者构造记录提供。渲染只允许运行信息字段，核验只读取渲染结果，真实源事件与真实组件在核验完成后打分。

主样本的 sparse 和 rich ambiguous 中，两种证据都不能定位。复算逐字比较配对的渲染证据，两种投影各自都产生完全相同的两份可能世界，故即使把这两个视图合在一起，也仍保留至少两个不同来源。在确认集 `r3_group_000`，两条真实来源分别为事件 `evt_000003`、`evt_000004`，两个限制视图的字节相同。相同现象在种子留出集 72/72 对成立。它提供了可核验的不可判定阴性对照。 [官方等价判据](https://github.com/amourlion/TelemetrySuffBench/blob/v1.0.0/src/telemetry_suff/rq3/core.py) · [复算结果](COUNTS.json)

## 强对照实跑

| 同一批 360 条有真实源事件的轨迹 | 正确定位 | 不可判定 | 错误定位 | 证据 JSON 字节 |
|---|---:|---:|---:|---:|
| 所有可导出的遥测语义因素 | 360 | 0 | 0 | 3,514,188 |
| 只保留核验所需的事件、组件与三个引用字段 | 360 | 0 | 0 | 706,008 |
| 原稀疏歧义视图 | 0 | 360 | 0 | 4,010,040 |
| 原丰富歧义视图 | 0 | 360 | 0 | 3,435,822 |

最小视图固定保留每事件的 ID、组件，及已存在的引用、引用映射和期望目标字段。没有读取金标，只调用作者原核验器。360 条轨迹上的 360 个定位结果保持一致，留出集同为 144/144。稀疏歧义视图使用作者固定占位符，序列化甚至比全因素更大。字节大小衡量存储成本，可恢复字段决定审计支持的断言。这里未把字段记录量当成敏感性证明，未验证其他故障机制。 [作者确定性核验器](https://github.com/amourlion/TelemetrySuffBench/blob/v1.0.0/src/telemetry_suff/rq2/witness.py) · [作者遥测因素规则](https://github.com/amourlion/TelemetrySuffBench/blob/v1.0.0/config/rq2_signal_factors_v1.yaml)

## 投稿与 CogniGuard 边界

原任务测量故障来源由哪些证据支持。它没有多位独立实际收件者，也没有禁止推出该来源的保密策略。因而不能用这组数据声称跨接收者泄露，更不能将原任务的弃权当成安全误判。本地对照说明「精简证据继续支持独立定位」已有直接证据。CogniGuard 的增量仍需来自明确受保护语义、实际交付的不同视图，以及常规证据最小化或标签仍保留的可量化困难。原始档案与 CogniGuard 核心保持原样。

复算依赖 Python 3.11+ 和 PyYAML，并使用作者 v1.0.0 固定发布包。

```sh
python3 experiments/audit-coverage-screen/inspect_telemetry_suff_views.py "$TELEMETRY_SUFFBENCH_V1"
```
