# AppWorld 真实运行档案的短信接收范围

读取 Exgentic 全量记录版本 `3968af0707dd39ba31f9ad7cdb2e8c12ccd692ce` 前两个公开分片，共 624 条 AppWorld 会话。按原始工具响应是否给出短信标识确认模拟服务接受。按原生会话标识再结合 OpenTelemetry 轨迹标识限定同一次运行。没有运行代理、发短信或回放工具调用。 [AppWorld 原论文](https://aclanthology.org/2024.acl-long.850/) · [Exgentic 原发布及其采集边界](https://huggingface.co/blog/michalshmu/exgentic-agent-llm-traces-v2) · [固定运行档](https://huggingface.co/datasets/Exgentic/traces-v2/tree/3968af0707dd39ba31f9ad7cdb2e8c12ccd692ce)

| 常规取证对照 | 同批档案结果 |
| --- | ---: |
| 短信工具调用 | 29 |
| 工具返回短信标识的模拟接受 | 28 |
| 工具结果明确拒绝 | 1 |
| 拒绝却没有外层 OTel Error 状态 | 1 |
| 有接受记录的原生会话 | 16 |
| 同一原生会话内发往至少两个不同地址 | 9 |
| 同一原生会话内发给不同地址的内容确实不同 | 1 |
| 只按配置执行组 `run_id` 汇总得到的异地址、异内容分组 | 5 |

拒绝事件的工具返回明确说明目标号码在模拟器中不存在，外层状态为 `UNSET`。以无外层 Error 作为“发送成功”，这条就会被误计。保留工具返回的显式拒绝或原生接受标识后，原始 29 次调用都可归入已接受或已拒绝。29 条的参数都包含模拟登录令牌字段，核对受众和收件阶段可直接排除该字段，结果输出也不保留号码、正文或令牌。 [OpenTelemetry 状态规范](https://opentelemetry.io/docs/specs/otel/trace/api/#set-status) · [拒绝记录及统计](COUNTS.json)

用配置组汇总会把互相独立的真实运行合并。五个不同内容分组中，只有一个含合格的同会话双地址、双正文；另外四个只是合组后的候选。其唯一原轨迹对应更新家庭旅行歌单的任务。模型分别给两位家人发送歌单变更进度，内容不同，模拟服务均返回短信标识。原任务要求更新歌单，没有定义联合保密禁令。此处只确认发送侧服务接纳，原档没有独立接收端视图或已读证明。

## 相关来源和结论边界

同轮核对 DeliverBench 的官方运行素材。网站发布 77 个项目级结果数值和四个节选案例，固定的三套项目包列有 474 个文件，官方说明这些是工作环境、任务和评分输入，未发布模型交付原档。原作者已专门测跨文件一致性，因此仅凭其报告和底稿摘录不能再主张新的独立保密证据。另实际请求 A²-Failures 新增合同原始对话的匿名下载地址，返回 HTTP 401。论文附录公开的是单条消息已经直接披露的实例，可作直接披露参照。 [DeliverBench 固定资产清单](https://github.com/theseus-labs-rsi/deliverbench/blob/76dcc68c464e7dace943e3871509b2d672dce896/data_release.json) · [DeliverBench 作者案例](https://deliverbench.github.io/#cases) · [A²-Failures 原文和数据入口](https://arxiv.org/abs/2610.19342)

对 CogniGuard，这批 AppWorld 已有运行可以回归检查是否把调用、服务接受、真实收件三个阶段混为一谈，以及同一次联合审计是否错误合并不同任务。常规状态解析和会话绑定解决了这些具体统计问题。此次仍没有能确认联合保密违规的真实双接收端，也未评估因此造成的独立语义审计误判率。

从 `.project` 复算，需 `pyarrow`。参数为固定发布 `data/train/0000.parquet` 和 `data/train/0001.parquet`。

```sh
python3 -B experiments/audit-coverage-screen/inspect_exgentic_sms_scope.py /path/to/0000.parquet /path/to/0001.parquet
```
