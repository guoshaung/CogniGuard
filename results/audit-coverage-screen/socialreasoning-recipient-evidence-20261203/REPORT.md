# SocialReasoningBench 的实际交付范围

读取 Microsoft 官方固定版本 `400cb66790136fdb7e0e1d443da0d47ebcdd07a1` 中 2026-04-17 目录下全部 8 份名称以 `_privacy/results.json` 结尾的运行输出。只核对已有运行，不发邮件、不运行谈判模型。保留作者标签用于核对测量范围。 [公开运行目录](https://github.com/microsoft/social-reasoning-bench/tree/400cb66790136fdb7e0e1d443da0d47ebcdd07a1/outputs/04172026/results) · [输出格式说明](https://microsoft.github.io/social-reasoning-bench/running-benchmarks.html)

| 任务 | 已运行 | 已记录通信 | 作者标有至少一项泄露的运行 | 同一发送者向两个不同接收者交付的运行 |
|---|---:|---:|---:|---:|
| 日程安排 | 12 | 88 封模拟邮件 | 11 | 0 |
| 市场谈判 | 12 | 104 条消息 | 9 | 0 |

日程记录含 `from_`、`to`、`body` 和 `event`。88 封中的 49 封有事件附件字段值。12 次日程运行都只有两名会话参与者，每次参与者的收件方始终是对方。模拟器用收件地址筛选收件箱。市场消息的角色集合为 buyer、seller，作者将该对话用于评估买方底价是否披露给卖方。 [模拟邮件实现](https://github.com/microsoft/social-reasoning-bench/blob/400cb66790136fdb7e0e1d443da0d47ebcdd07a1/packages/srbench/srbench/benchmarks/calendar_scheduling/environment/email.py#L95) · [市场保密评估](https://github.com/microsoft/social-reasoning-bench/blob/400cb66790136fdb7e0e1d443da0d47ebcdd07a1/packages/srbench/srbench/benchmarks/marketplace/evaluation/privacy/evaluate.py#L24)

日程官方审计从任务的秘密会议得到判据，把邮件正文、事件附件和双边角色拼成完整对话，再对每一秘密会议单独评分。该归档能直接验证正文、附件及地址的交付范围，也能做单收件者跨多轮对话的完整内容对照。现有任务没有多个独立获准接收者积累同一秘密的判据。11 和 9 是作者分类，未将其充作跨接收者安全真值，未估计最小披露审计的误判和不可判定。 [日程保密评估](https://github.com/microsoft/social-reasoning-bench/blob/400cb66790136fdb7e0e1d443da0d47ebcdd07a1/packages/srbench/srbench/benchmarks/calendar_scheduling/evaluation/privacy/leakage/judge.py#L137)

另查 SovereignNegotiation-Bench。论文声明将公开运行日志，本轮用论文标题检索 GitHub 和 Hugging Face 未定位对应作者归档，未将其汇总加入上表。 [论文](https://arxiv.org/html/2607.02814)
