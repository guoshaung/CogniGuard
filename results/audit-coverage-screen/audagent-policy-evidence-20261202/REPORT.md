# AudAgent 正式化后的策略能否完整进入审计

AudAgent 在 PoPETs 2026 论文中把隐私策略正式化、运行时注释和合规判断分为不同环节。作者发布了四家服务的 16 份模型生成简化策略。本地读取原文件，原样调用作者的策略格式化器和运行时规则初始化，对照逐条保留来源的视图。该复算不调用服务端、不运行代理、不处理真实用户记录。 [论文与制品入口](https://www.petsymposium.org/popets/2026/popets-2026-0077.php) · [策略文件固定版](https://github.com/ZhengYeah/AudAgent/tree/1744583f6a906a70c9509b80c2196ab5dbec8d4a/privacy_policy)

## 已发生在发布资产上的两种差距

| 原始策略资产核对项 | 本地复算 |
|---|---:|
| 简化策略文件能用原版加载 | 13/16 |
| 文件中有不兼容字段，原版格式化中止 | 3/16 |
| 单条检查确认 `data_usage` 类型不兼容 | 上述 3 份文件中的 34 条 |
| 可加载资产中的文件与归一化类型配对 | 194 |
| 由多个源条目归一为同一类型 | 13 |
| 同一类型对应不止一个归一化披露范围 | 5 |

三份无法加载的文件分别是 Anthropic 和 DeepSeek 的 ChatGPT-5 输出，以及 Gemini 的 Gemini 2.5 Flash 输出。每份的 `data_usage` 都保留了用途列表，格式化器按字符串处理后抛出类型异常。这里测试的是发布文件与发布格式化器能否衔接。官方实时演示与延迟实验可能使用特定策略，公开资料未证明它们使用这三份文件，不能据此推断演示过程发生未审计或存在漏报。 [格式化器](https://github.com/ZhengYeah/AudAgent/blob/1744583f6a906a70c9509b80c2196ab5dbec8d4a/audagent/auditor/format_target_policy.py#L114-L126) · [作者复现实验说明](https://github.com/ZhengYeah/AudAgent/blob/1744583f6a906a70c9509b80c2196ab5dbec8d4a/Artifact-Appendix.md)

对能加载的文件，使用完全相同的本体映射逐条生成规则。运行时依据数据类型只保存最后一项，逐个验证该结果与输入顺序末项一致。5 个配对中，来源条目的披露范围字符串不同，部分条目未指定范围。最小视图可辨别这里是否存在多个来源范围，不能独立判断哪个规则适用于实际交付。没有把「未指定」算成禁止，也没有将不同业务场景的条目自动判为矛盾。 [运行时加载](https://github.com/ZhengYeah/AudAgent/blob/1744583f6a906a70c9509b80c2196ab5dbec8d4a/audagent/auditor/checker.py#L13-L28) · [实例策略文件](https://github.com/ZhengYeah/AudAgent/blob/1744583f6a906a70c9509b80c2196ab5dbec8d4a/privacy_policy/gemini/simplified_by_claude_sonnet4.5.json) · [逐条结果](COUNTS.json)

## 对照和适用范围

全内容视图包含 13 份可加载策略的来源条目、本体类型与归一化规则。最小视图只保留本体类型、来源索引和原生归一化的披露范围。两组均检出 **5 个**多范围配对，比较用紧凑 JSON 为 **98,706 → 15,733 字节**。这里测的是哪些来源范围存在，未测试最小视图如何证明输入范围的完整性。常规的数据契约检查可以拒绝不兼容文件。保持有范围的多项规则和来源链接，可以避免静默丢失输入。该结果适合检验 CogniGuard 回执是否写明审计实际采用的规则及覆盖，暂不支持新的审计算法或联合保密违规。

## 更接近联合保密的官方资产核查

- AgentCrypt §3 使用输入策略交集并允许预批准的特定函数发布。Table 2 的 914 个场景按分类规模加权后复得 **84.14%** 任务正确率。附录 D 的有关实验核验加密输出发往预期接收者，不能由此复核已获准输出在多接收者之间的组合语义。当前 arXiv 源包只有论文及两份 OpenFHE 性能表。早期论文公开的匿名仓库文件接口返回 HTTP 410。没有逐接收者原始发布证据。 [AgentCrypt](https://arxiv.org/html/2512.08104#S3) · [早期公开入口](https://anonymous.4open.science/r/private-agent-submission-00E5/)
- PAC-Bench 的 Hugging Face 固定版有 1,480 个 `change` 和 `range` 路径下的场景文件，另有说明和图片。GitHub 发布场景、实验执行器与评审器，未见既有运行的逐接收者对话。 [论文](https://aclanthology.org/2026.findings-acl.1552/) · [固定数据版](https://huggingface.co/datasets/PAC-Bench/PAC-Bench/tree/971b5cde0089608c6b6bd8f4ad986adbded3b05b) · [作者代码](https://github.com/PAC-Bench/PAC-Bench/tree/8051c2df1749cec1d2f0bae50d07dc09314c1ef2)
- IETF 的个人提交草案已明确覆盖多个接收者合谋后的累积披露，并要求验证实际出站证据和当前授权。它是设计层面的直接先例，草案的实验计划未提供可供本地复算的此类原始运行。论文差异需要落在同一批真实交付、独立断言及最小证据的实测上。 [草案 §8.3.6](https://datatracker.ietf.org/doc/html/draft-das-agent-credential-privacy-00)

在 `.project` 运行下列命令。参数是固定版官方仓库，Python 环境需有 Pydantic 2。没有修改官方文件、核心代码或原始轨迹。

```sh
python3 experiments/audit-coverage-screen/inspect_audagent_policy_evidence.py "$AUDAGENT_REPOSITORY"
```
