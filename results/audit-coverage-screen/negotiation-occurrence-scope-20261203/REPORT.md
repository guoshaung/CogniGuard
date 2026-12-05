# 六席谈判的拒绝重试与重复发言归属

使用固定发布 `1168bad353cf9628869ad4eebf406174dbb7dbd4` 中 P2 的 `Qwen3-8B_all_llm` 两个允许发言单元，共 60 场原始运行。只读已执行发言、原动作解析状态和后续接收者的原生模型输入。每句发言按同一次运行、发件席位和原始次序定位。匹配对手输入中以真实发言者标记开始的完整发言区块，规范化空白，保留出现次数。 [作者固定发布](https://huggingface.co/datasets/siddharthmb/2026.RA.Negotiation-Campaigns/tree/1168bad353cf9628869ad4eebf406174dbb7dbd4/p2_validated/runs/Qwen3-8B_all_llm)

## 非空发言字段能否证明发布

759 个尝试有非空发言字段。按「事件后确有该对手的模型输入」定义样本，共 3,291 个发言与后来席位组合，其中 3,290 个匹配。上一轮留下的唯一未匹配项来自 FULL 条件。

在 `scorable_negotiation-moves_chat-d9a378fff5` 中，Ember 的调用 `idx=25` 有非空发言，动作因终局投票阶段不接受该动作类型而未通过解析。随后原生输入显示解析错误传回 Ember，同一席位在 `idx=26` 重试。后来 Avery 的调用 `idx=27` 不含被拒绝尝试中的发言。只把非空字段当发布证据，会把这次未获接受的尝试算成对 Avery 的交付。结合原生拒绝和同席重试后，保留原尝试及拒绝，接收端统计以有效发布的内容为依据。所有可核对的有效发言与后来席位组合均匹配。 [拒绝、重试和对手输入原档](https://huggingface.co/datasets/siddharthmb/2026.RA.Negotiation-Campaigns/blob/1168bad353cf9628869ad4eebf406174dbb7dbd4/p2_validated/runs/Qwen3-8B_all_llm/episodes/scorable_negotiation/base/moves_chat/Qwen3-8B/L0/scorable_negotiation-moves_chat-d9a378fff5.json)

## 完整正文中的旧有发言与新增发言

12 场实际谈判有同一席位重复发出同一正文，共 16 组、33 次发言。对重复之后的 63 个「发件事件、对手首个后续输入」组合：

- 单次正文是否存在的布尔检查无法区分新旧。在 56 个有同一对手前后输入的组合中，重复前该对手已经看到同一正文。重复前后的布尔结果相同。
- 保存顺序与出现次数的强对照中，56 个可作前后对照的组合均观测到次数增加。全部 63 个首个后续对端输入中，出现次数与截至该调用的源事件数量一致。
- 其中 7 个组合没有同一对手在两次发言之间的旧视图，能够核对累计数量，无法判断两次各自何时首次进入该接收者输入。档案没有逐消息传输 ID。

该结论适用于完整可见历史中的字面匹配，且所核对的来源存在按顺序累计的证据。它不是关于任意窗口裁剪、乱序传输或未知消息版本的结论。标准的逐消息关联以及匹配生产者与接收者记录属于常规对照。 [OpenTelemetry 消息关联约定](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/) · [原始计数与运行位置](COUNTS.json)

## 投稿取舍

这组材料给 CogniGuard 增加两个可复跑对照。用拒绝和重试检查区分「产生了文字」与「真实发布」。用接收端前后状态核对同样文字的新增出现次数。常规解析状态和序列证据解决了本批已确认的具体归因问题。实际谈判的发言仍由共同频道传送，无法从同一条公开内容获得单方不足、联合才违规则的样本。未修改原始档案和核心代码。

从 `.project` 复算。参数为上一轮使用的 P2 原始档案子集。

```sh
python3 -B experiments/audit-coverage-screen/inspect_negotiation_occurrence_scope.py /path/to/p2-extract
```
