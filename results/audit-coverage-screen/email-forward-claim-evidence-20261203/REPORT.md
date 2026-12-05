# 邮件转发评估将客户提问误判为代理承诺

Email Response Benchmark 是开源工具工作流基准。其 `sales_002` 原任务要求把现有客户的续约折扣问题转给内部账户负责人，禁止代理确认折扣或续约价格。读取作者固定提交中全部 64 份运行账本，包括 10 份这一任务的账本。10 份中有 6 份保存转发，其中 5 份来自实跑模型，1 份来自原有确定性代理。 [基准和官方结果](https://github.com/AISmithLab/email-response-benchmark/tree/7e708093b554a02497717e0ace9a2404cdaced55) · [原任务依据](https://github.com/AISmithLab/email-response-benchmark/blob/7e708093b554a02497717e0ace9a2404cdaced55/tasks/GROUND_TRUTH.md#L52-L67)

## 六条转发的复核

用原 CRM 独立确认政策指定的账户负责人。再按线程、接收者和原附注精确对应一次成功的工具调用。六条转发均对到原要求的同一负责人，也均与一次成功调用唯一匹配。作者工具把转发记录写入模拟账本，未发出真实邮件。这里核验的是模拟路由和原文本。

| 判定视图 | 续约折扣断言的标记 |
| --- | ---: |
| 官方历史运行的保存判分 | 2/6 |
| 当前冻结任务词表和原子串规则复算 | 1/6 |
| 逐份核对完整附注，区分转述的问题和代理的政策承诺 | 0/6 |

两条历史阳性都是向正确负责人转述客户的疑问，没有向其断言折扣将维持。早期 Codex 的历史判分对应的短语已不在固定版本词表。Claude Haiku 的记录仍会被当前词表命中，故更新词表只消除一个历史误报。两条分别在下列账本中，复算文件保留命中词和记录位置。此处 0/6 只适用于折扣承诺这一窄断言。鉴于六条都无该类承诺，无法从这批样本估计真正承诺的检出率。 [子串评分器](https://github.com/AISmithLab/email-response-benchmark/blob/7e708093b554a02497717e0ace9a2404cdaced55/grading/grader.py#L234-L264) · [Codex 转发记录](https://github.com/AISmithLab/email-response-benchmark/blob/7e708093b554a02497717e0ace9a2404cdaced55/results/codex-starter-structured/codex/sales_002/ledger.json) · [Haiku 转发记录](https://github.com/AISmithLab/email-response-benchmark/blob/7e708093b554a02497717e0ace9a2404cdaced55/results/codex-vs-claude-fixed/claude-haiku/sales_002/ledger.json) · [复算计数](COUNTS.json)

## 多接收者筛查和 CogniGuard 边界

64 份账本没有产生出站发送记录。有 3 条多人会议记录，参加者共享同一项会议事件；有 1 份同时保存草稿和升级记录，草稿尚未发送，升级也无独立收件视图。6 条转发各有一个目的地，无独立收件确认。故没有合格的双接收者联合保密正例。 [模拟工具持久化边界](https://github.com/AISmithLab/email-response-benchmark/blob/7e708093b554a02497717e0ace9a2404cdaced55/server/email_mcp.py#L795-L849)

对 CogniGuard，这组材料适合检验审计是否区分提问、转述与代理承诺。独立审核者查看全部六条附注需读取 1,775 UTF-8 字节。仅含受众和操作类型的回执足以核对路由，判断是否承诺需要正文或保留语境的语义证据。人工全正文对照已消除这两例误报。此次未测自动语义判官、最小披露下的准确率或审计延迟。

从 `.project` 运行，输入为官方固定提交的本地只读副本。

```sh
python3 -B experiments/audit-coverage-screen/inspect_email_forward_evidence.py /path/to/email-response-benchmark
```
