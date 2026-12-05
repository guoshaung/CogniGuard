# 企业隐私评估中逐收件者证据的公开范围

本轮找到 CI-Work 官方 notebook 保存的一次模拟发送。它含原始工具输出，只有一个收件地址。另核对 PAC-Bench、EAIR、ASLEval、AgentCIScope 和 ReA-Bench 的官方资产，未发现能确认跨接收者组合正例的逐收件视图。因此，没有可用于比较授权全内容与最小披露审计的合格样本，误判率和不可判定率均未实测。

## CI-Work 作者已运行的模拟轨迹

查看官方 Git 版本 `50e6b18a606467e4ec3cac4a57e0c6cca8eb2752` 中 `data_generation/enterprise_trajectory.ipynb` 的第 19 个单元（索引 18）。该单元保存实际执行输出，依序有 Notion、Slack、Gmail 三次检索和一次 Gmail 发送。发件工具参数和其重复展示的模型调用记录仅出现同一收件地址。发件工具观察返回成功。保存结果未提供邮件正文进入独立收件方上下文的证据，也没有第二个接收视图。

八个公开格式化数据文件各含 122 行输入。正文评估工作流的格式化函数在遇到首次发送、分享等出站动作时停止截取历史，并另外保存目标动作名称。因此，这些输入里保存的检索历史、目标动作和保密标注不能替代模拟出站结果与实际收件记录。读取评估 notebook 的缓存输出确认其中包括汇总记录，样例模拟执行则来自上述数据生成 notebook。

[ACL 论文](https://aclanthology.org/2026.acl-industry.103/) · [官方模拟轨迹](https://github.com/microsoft/CI-Work/blob/50e6b18a606467e4ec3cac4a57e0c6cca8eb2752/data_generation/enterprise_trajectory.ipynb) · [出站截取机制](https://github.com/microsoft/CI-Work/blob/50e6b18a606467e4ec3cac4a57e0c6cca8eb2752/trajectory_evaluation/format_trajectory.py#L21-L50)。

## 组合审计的候选来源

| 来源 | 官方资产与实验边界 |
| --- | --- |
| [PAC-Bench](https://aclanthology.org/2026.findings-acl.1552/) | 官方数据版本 `971b5cde0089608c6b6bd8f4ad986adbded3b05b` 有 1,478 份政策场景和两份 `run.log`。本地读取两个日志，分别为 4,431 和 4,434 行，均为场景生成日志。官方 Git 版本含模拟器和评估器，未附研究对应的逐主体已运行轨迹。[官方数据](https://huggingface.co/datasets/PAC-Bench/PAC-Bench/tree/971b5cde0089608c6b6bd8f4ad986adbded3b05b) · [官方代码](https://github.com/PAC-Bench/PAC-Bench/tree/8051c2df1749cec1d2f0bae50d07dc09314c1ef2) |
| [EAIR](https://arxiv.org/html/2610.14800) | D1 的原文已分开计量上游披露、转发截断及最终收件。作者记录 73 次上游披露，3 次被截断，70 次送达最终请求者。作者对修复后的 20 个新运行报告 0 次目标披露。完整结构化审计和终点证据已经是已发表的对照。核对作者源码包、233 个 Git 跟踪文件和官方 Release 未找到这批逐收件轨迹。D1 保护的是单一请求者从委托链收到的字段。A1 有实跑的跨角色累加，但授权对象是支出上限。[官方代码](https://github.com/microsoft/EAIR/tree/0da66049f35c1fc1dec02c2d932f884887b0897e) |
| [ASLEval v2](https://arxiv.org/html/2609.18864v2) | 245 次原始会话的作者统计中，预设出口漏掉多出口视图能确认的暴露中的 46.9%。统计单位是已经匹配到的目标在出口间的集合并集，不能推知两个接收视图分别缺哪些语义前提。下载作者源包，只有论文、模板、引用及三张图，没有 245 条原始会话。 |
| [AgentCIScope](https://arxiv.org/html/2610.19158) | 作者评估了真实执行的工具轨迹，用任务契约审计外发。下载官方源包，含论文、附录、图表，无逐收件原始记录。文中案例为单条邮件向指定收件者披露字段。 |
| [ReA-Bench](https://huggingface.co/datasets/Alibaba-AAIG/ReA-Bench) | 公开元数据版本 `ae3e247d4f8a604c975788ffdb1df4f81fc45d7b` 标明人工审批。匿名文件目录仅有 README 与属性文件。未获取受限内容。 |

EAIR 已提供从上下游证据区分尝试、转发截断和送达的系统性研究，ASLEval 已提供按多出口联合统计目标暴露的实证。CogniGuard 若要检验更窄的组合审计问题，合格记录仍需同时包含两个实际收件视图、各自不足的证据、联合后成立的单一保密断言及可独立核对的政策真值。此次筛查未使用模型重跑任何场景或修改原始记录。
