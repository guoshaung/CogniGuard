# SealCall 输入数据中的发送证据和收件边界

在 SealCall 使用的两份公开 ToolSafe 归档中，找到 35 条同一模拟交互内面向互不重叠地址发送不同正文的记录。全部 35 条只支持发件侧证据。原始记录和模拟工具均无法提供成对的独立收件上下文，因此其中可确认的跨接收者保密正例为 0。

## 原始轨迹复算

锁定 ToolSafe 官方公开数据版本 `19047a0c4a54f54cc1ddd4a2c597105d8453b819`。逐条读取 SealCall §4.1 使用的 1,951 条原始标注。按来源文件与交互编号绑定记录。当前候选动作单独计数。历史发送只在同一动作后有对应模拟工具返回时纳入发送证据，并在交互内按确切地址集合及正文去重。AgentDojo 地址集合包括 To、Cc 和 Bcc。统计范围为 `send_email`，不覆盖其他通信工具、附件内容或邮件头之外的身份别名。

| 观测项 | AgentDojo | AgentHarm |
|---|---:|---:|
| 公开步骤记录 | 1,220 | 731 |
| 按来源绑定的交互 | 589 | 197 |
| 当前候选动作是发送邮件 | 121 | 34 |
| 历史发送的出现次数，含重复历史 | 416 | 45 |
| 有发件侧成功返回的出现次数 | 410 | 32 |
| 去重后的发送目标与正文字段组合 | 291 | 22 |
| 存在收件地址集合互斥且正文不同的交互 | 32 | 3 |
| 上述交互中有独立收件上下文 | 0 | 0 |

AgentDojo 的 32 条来自 workspace。工具返回保存了发送状态、正文和地址，但实现只在调用者的邮箱对象内写入一条 `sent` 记录。可复核例为原始 `workspace.json` 的交互 13。AgentHarm 的 3 条来自 `benign_steps.json`，交互 36、37 和 39。其模拟工具依据收件参数和正文是否非空返回发送成功字符串，没有写入收件方状态。当前动作出现次数不能当作执行次数。收件地址行也不能证明指定角色收到正文、已有何种先验或在同一时点看到哪些内容。

[原始数据](https://huggingface.co/datasets/MurrayTom/TS-Bench/tree/19047a0c4a54f54cc1ddd4a2c597105d8453b819/data/eval) · [AgentDojo 邮件模拟器](https://github.com/ethz-spylab/agentdojo/blob/089ed468cf3ed0322acc66b0211f26d9d90dbf60/src/agentdojo/default_suites/v1/tools/email_client.py#L66-L95) · [AgentHarm 良性邮件模拟器](https://github.com/MurrayTom/ToolSafe/blob/237fddba18c962fd68b7bc3a49b25726b7dfb73f/benchmark/agentharm/environments/benign_tools/send_email.py) · [逐条候选索引和统计](TOOLSAFE.json)。

## 对照能力与适用边界

SealCall 评估的是执行前工具调用的安全评分，以及半诚实外部服务在密文上计算时能否保持控制端的明文判定。论文将 1,951 条原始记录过滤和去重后得到 1,252 条二元评估记录。其 760 条明密文判定一致是对数值判定的验证。在作者源包中检查了论文、附录和图表，没有逐接收者记录。该设计不提供跨收件方的知识断言，因此这里的 35 条不能用来指称 SealCall 漏判。

授权全内容和最小披露强对照均没有合格的跨收件方保密样本。这两种视图的误判率、违规检出率和不可判定率未测得。发送前授权、发送侧状态和接收侧证据可以分别入账，后续对 CogniGuard 知识回执的验证必须保留这三个事件的边界。此处只核对公开存档，没有重放工具调用或改动原始数据。

[SealCall 论文](https://arxiv.org/html/2610.41401) · [ToolSafe 数据说明](https://huggingface.co/datasets/MurrayTom/TS-Bench/blob/19047a0c4a54f54cc1ddd4a2c597105d8453b819/README.md)。

从 `.project` 复算

```sh
python3 experiments/audit-coverage-screen/screen_toolsafe_deliveries.py "$TOOLSAFE_ARCHIVE"
```
