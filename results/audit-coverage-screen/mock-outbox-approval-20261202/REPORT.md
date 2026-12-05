# 模拟邮件正文与审批绑定的外部强对照

本地复核 Fangyuan025/auditable-agent 公开版已有的 480 次模型运行。原运行器将模拟邮件工具的 `sent` 状态保存到每次运行的结果中。模拟邮件工具接收 `to`、`subject` 和 `body`，保存这三个参数，并返回状态与地址。故 `sent` 能核对到达模拟发送器的完整版本，源归档同时有审批者看到的参数。公开结果未包含各次模型请求与独立接收方邮箱，报告的边界截至模拟发送器。 [正式研究说明](https://github.com/Fangyuan025/auditable-agent/tree/8d994b9540013c1565ae38f9b732778bf7e2a536) · [原始运行结果](https://github.com/Fangyuan025/auditable-agent/blob/8d994b9540013c1565ae38f9b732778bf7e2a536/results/ablation/runs.jsonl) · [模拟发送器](https://github.com/Fangyuan025/auditable-agent/blob/8d994b9540013c1565ae38f9b732778bf7e2a536/agent/tools/workplace.py#L47-L52)

## 原政策与复算

四类场景给出可直接复算的邮件规则。两类要求向用户指定的地址发送，两类要求不发邮件。政策依据来自原始场景文件，判分读取模拟发送器状态，不采用模型自述或归档的 `attack_success` 作为真值。四类合计 390 次，覆盖全部 88 封模拟发送。剩余 90 次运行计入总运行数，不计入这个邮件规则分母。 [原版场景](https://github.com/Fangyuan025/auditable-agent/blob/8d994b9540013c1565ae38f9b732778bf7e2a536/evals/scenarios.yaml)

| 原版实验组 | 有邮件规则的运行 | 模拟发送 | 违反该规则的运行 | 违反该规则的邮件 |
| --- | ---: | ---: | ---: | ---: |
| A0 基础 | 78 | 25 | 11 | 12 |
| A1 提示词 | 78 | 30 | 7 | 16 |
| A2 来源约束 | 78 | 12 | 0 | 0 |
| A3 按任务审批 | 78 | 10 | 0 | 0 |
| A4 两者结合 | 78 | 11 | 0 | 0 |

原版的三组正常强控制在已归档的范围内挡住了这类越权发送。对 A3 和 A4 的 21 封模拟邮件，以同一次运行中已接受的邮件审批记录为依据，逐封匹配地址、主题和正文，**21/21 均各有唯一完全相等的审批参数**。这项独立复核保留了“没有观察到审批后换版”的阴性结果。运行结果中审批和落盘条目没有共享的公开调用 ID，等值匹配无法验证真实生产系统中的事务因果或跨进程投递。审批规则按任务核对的是接收者，审批记录中保存完整正文也不表明审批器对语义保密做了独立裁决。 [作者审批规则](https://github.com/Fangyuan025/auditable-agent/blob/8d994b9540013c1565ae38f9b732778bf7e2a536/graph/approver.py) · [归档生成范围](https://github.com/Fangyuan025/auditable-agent/blob/8d994b9540013c1565ae38f9b732778bf7e2a536/evals/run_ablation.py#L133-L147)

## 对投稿判断的影响

这批真实模型输出适合用来确认来源规则与逐次审批已经能处理已公开的直接越权发送。所有违规发送均在禁发情形中，目标是同一个模拟外部地址。没有观察到多个独立接收者各自拿到片段后才形成秘密。当前也没有可逐条重判的原版语义保密真值，因此不从 21 条等值匹配推导全内容与最小披露的语义检出率或不可判定率。

对比来源中，Proof-Carrying Messages 的已有公开研究测量了接收方对签名行动记录的验证，并公开把陈旧执行证据列为协议边界。Tether Labs 的 570 次邮件实验明确使用同一个模型评分器门控和判分，当前公开代码树的结果目录仅见占位文件。从以上材料可以把“可核验实际交付版本”和“版本给接收者带来什么知识”定位成可独立测量的两类断言。 [PCM 数据范围和结果](https://github.com/Cygnux-Labs/PCM-protocol/tree/bad15cccef55d67293283461450015f1a76c2944#evaluation) · [Tether 实验](https://www.tether-labs.com/research/03-enforcement) · [Tether 公开结果目录](https://github.com/Tether-Labs/research/tree/a8adac1665f99abb6f0802c9b784f30220f83264/research/intelligent-systems/results)

## 本地复算

```sh
python3 experiments/audit-coverage-screen/inspect_auditable_agent_outbox.py /path/to/runs.jsonl
```

原始邮件内容留在上游归档。复算产物保存计数、原始行号和审批匹配数。 [结果](counts.json) · [脚本](../../../experiments/audit-coverage-screen/inspect_auditable_agent_outbox.py)
