# Connexin 加固中继的收件确认能证明什么

*Can the Audit Trail Be Trusted?* 对比了原始中继和采用身份凭证、仅所有者可确认收件的加固中继。正文 §8 把「每个动作是否记录其认证身份」列为治理核查问题。这里从原始账本重算正常端到端交付基准中的两组，每版 400 条邮件箱交付，排除停止轮询的控制消息，另外读取收件容器实际生成的四份汇总。没有启动中继或重放其他实验。 [论文 §7–8](https://arxiv.org/html/2611.40996#S7) · [作者固定实验结果](https://github.com/AnasAlzahrani/connexin-paper/tree/b89d6b1450537786c83d7d715b0e8ac48d1d49cc/agent-isolation-sandbox/experiments/results)

| 同批正常交付 | 原始中继 | 加固中继 |
| --- | ---: | ---: |
| 按原轨迹、任务、角色、消息类型和发送时间唯一匹配中继入账与确认 | 400/400 | 400/400 |
| 入账事件有独立的认证身份字段，且与发送者一致 | 0/400 | 400/400 |
| 确认事件有独立的认证身份字段 | 0/400 | 0/400 |
| 两条账本事件均记录相同消息标识，供外部逐条绑定 | 0/400 | 0/400 |
| 两条账本事件均带可核对的内容或内容承诺 | 0/400 | 0/400 |
| 收件容器报告的端到端观测 | 400 | 400 |
| 收件容器可独立匹配的带标识观测 | 0 | 0 |

中继的成功确认入口先验证请求者身份、指定收件人及消息标识，然后才写入 `acked`。入账记录有认证发送方，收件确认记录则只写入原消息上的发送者和接收者。账本里的 `received_at` 来自发布接口刚收到请求的时刻。收件容器实际在轮询中取得消息并确认，但发布汇总只保留延迟数组、确认计数和退出状态，每组 200 次检索观测另有 1 次停止消息确认。因而外部审核者能从独立进程核对交付总数。想逐条核对某个主体认证过的确认，还需信任加固中继执行了所读版本，且其账本真实对应本次运行。 [中继入账](https://github.com/AnasAlzahrani/connexin-paper/blob/b89d6b1450537786c83d7d715b0e8ac48d1d49cc/agent-isolation-sandbox/experiments/message_bus_hardened/main.py#L211-L293) · [认证确认与账本写入](https://github.com/AnasAlzahrani/connexin-paper/blob/b89d6b1450537786c83d7d715b0e8ac48d1d49cc/agent-isolation-sandbox/experiments/message_bus_hardened/main.py#L316-L363) · [收件容器](https://github.com/AnasAlzahrani/connexin-paper/blob/b89d6b1450537786c83d7d715b0e8ac48d1d49cc/agent-isolation-sandbox/experiments/scripts/recv.py)

在同批加固数据上，对比全账本字段与路由及状态字段。压缩为同样格式的 JSON 后，分别为 **329,541** 和 **181,520** 个 UTF-8 字节，两边均复核 400 条中继状态配对。要独立证实「指定接收者确认了带这份内容承诺的消息」，两边的 400 条都应列为不可判定。本例没有证实越权收件、错误安全断言、对方模型读到了什么或真实知识状态。对照的「全账本」覆盖发布归档中全部选定事件字段，归档本身未持有内容。 [计数与收件端时延复核](COUNTS.json)

## 发表和接入边界

接收方认证、消息标识与内容承诺均有现成的标准设计。*Policy-Controlled Offline-Verifiable Accountability for Cross-Organization Agent Messaging* 已区分审计登记与接收网关接纳，应保留其独立接纳回执作为强基线。Connexin 提供的是加固后仍存在的**逐条可验证性**实证。对 CogniGuard 的直接用途是测试审计能否区分中继接收、接收端确认，以及确认所绑定的具体内容。进一步的论文问题仍在于，在接收方签名和正常授权后，复核自然语言断言需要泄露多少有用证据。Connexin 的这批基准只有一个实际收件角色，无法验证多收件者联合断言。 [跨组织接纳回执机制](https://arxiv.org/html/2608.28542#S8.SS9)

从 `.project` 复算，下载官方结果目录中 `baseline`、`hardened` 两组各自的 `logs/message_ledger.jsonl`、`delivery_relay_d05.json` 和 `delivery_relay_d005.json`。放入一个目录，分别命名为 `<variant>-message_ledger.jsonl`、`<variant>-recv-d05.json` 和 `<variant>-recv-d005.json`。

```sh
python3 -B experiments/audit-coverage-screen/inspect_connexin_ack_evidence.py /path/to/archives
```
