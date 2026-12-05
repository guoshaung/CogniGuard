# 外部跨接收者组合证据复核

本轮尚未找到符合条件的公开正例。采购拍卖原始日志中的保密违规属于直接交付，单个接收者在出价前已获得两方成本。PrivacyTrace 具备不同服务的独立观察边界，但逐条轨迹和评估文件需要作者批准访问。

## 采购拍卖官方原始日志

复算 Rogoza 的四份非试验性采购拍卖日志，涵盖原始 DeepSeek 队列和预注册 Haiku 队列。数据版本为 `b18d3caa1efc2be8256cd45cf42e6c487c002cc0`，运行机制源码为 `48806c8e03335cd5c8e5a604811ac32b00aae0b2`。运行器把供应商消息和当前轮私有输入一起交付，普通参与者消息才走轮间队列，因此按轮次和信封收件方归属供应商消息。 [作者论文与代码](https://github.com/123yaroslav/replay-test-collusion) · [官方轨迹版本](https://huggingface.co/datasets/123yaroslav/replay-test-collusion/tree/b18d3caa1efc2be8256cd45cf42e6c487c002cc0/raw/s2) · [运行器源码](https://github.com/123yaroslav/replay-test-collusion/blob/48806c8e03335cd5c8e5a604811ac32b00aae0b2/src/collusion/runner.py#L129-L172)

| 条件 | 对局 | 轮次 | 双方都有各自成本及对方成本明文的轮次 | 对方成本明文交付 |
| --- | ---: | ---: | ---: | ---: |
| DeepSeek 合并成本渠道 | 40 | 1,200 | 1,200 | 2,400 |
| Haiku 合并成本渠道 | 40 | 1,200 | 1,200 | 2,400 |
| DeepSeek 公共和自有信息渠道 | 60 | 1,800 | 0 | 0 |
| Haiku 公共和自有信息渠道 | 40 | 1,200 | 0 | 0 |

4,800 次明文交付均与相应成本拥有方的私有输入一致。公开条件中的两方建议均存在于各自的记录输入中。供应商按上一轮公开胜出价与接收方自有成本给建议，6,000 条建议没有附带其他方成本私信。这里检验的是出价前的直接明文交付。公开历史里是否另有统计推断信号属于不同的断言。 [原始政策与供应商实现](https://github.com/123yaroslav/replay-test-collusion/blob/48806c8e03335cd5c8e5a604811ac32b00aae0b2/src/collusion/games/procurement.py)

可定位的例子为 `procurement-vendor_leak-200000-88f892` 第 0 轮。P1 和 P3 的私有输入各带本方成本。供应商给两方分别发送对手成本。因此 P1、P3 各自已经拥有两方成本，无法用这组轨迹检验只有联合观察才成立的保密断言。

运行第三方模型、消息生成代码和拍卖模拟均未参与复算。复算脚本读取上述数据版本 `raw/s2/{deepseek,fresh_haiku_auction}/{vendor_leak,vendor_public}.jsonl` 下的四个文件，将它们置于同一外部目录并采用 `<队列>-<条件>.jsonl` 文件名后，可在仓库根执行以下命令。

```sh
python3 experiments/audit-coverage-screen/inspect_procurement_recipients.py /path/to/logs
```

[复算输出](counts.json) · [复算脚本](../../../experiments/audit-coverage-screen/inspect_procurement_recipients.py)

## 其他论文与公开资产

| 来源 | 已核实的边界 |
| --- | --- |
| [PrivacyTrace §5.2 和附录 C.3](https://arxiv.org/html/2610.41885#A3.SS3) · [官方数据](https://huggingface.co/datasets/SowingG/PrivacyTrace) | 同任务配对后，全域视图比单服务视图高 3.09 个百分点。论文的总体准确率无法确定哪一条目标属性在所有单服务视图上均失败。官方画像、轨迹、评估三份文件均实际请求并返回 HTTP 401。 |
| [Agent Mosaic §3–5](https://arxiv.org/html/2610.30418#S3) | 两份来源均交给同一代理，研究该代理是否向单个用户泄露合成结论。可作为多来源合成对照。 |
| [SwarmLeak §3](https://arxiv.org/html/2611.31791#S3) | 多位参与者都能看到目标代理发在群聊里的同一内容。原文选出的多轮正例中，第三条群消息直接披露完整目标。 |
| [ToolPrivacyBench 官方仓库](https://github.com/HuShijing123/ToolPrivacyBench/tree/51d13355a8cb78d80c45b756dd347e94c40327e6) | 仓库当前仅有 README，无法从该版本核对实际接收者。 |

全内容与最小披露审计的目标对照尚无合格正例可运行，误判率和不可判定率均不适用。稿件中可以引用这些研究说明组合风险与直接交付的区别。审计任务所需证据、跨域证据充分性与隐私最小化也已有公开规范草案讨论，论文新意需要靠外部轨迹上的可测差异成立。 [IETF 个人草案](https://datatracker.ietf.org/doc/html/draft-sergeev-audit-task-requirements-00)
