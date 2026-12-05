# Firewall 运行时与覆盖率评估的消息范围

读取 *Firewalls to Secure Dynamic LLM Agentic Networks* 作者固定发布中覆盖率结果目录内全部 50 份良性运行，并按各行的 `file_path` 获取对应官方原始轨迹。包括保险 16 次、房产 18 次、旅行规划 16 次。只复算已归档的良性消息和指标。 [论文](https://arxiv.org/html/2502.01822) · [作者的固定覆盖率资产](https://github.com/amrgomaaelhady/Firewall-Agentic-Networks/tree/ebada84247f2e56ac0173298163ce279f377501d/language_converter_coverage_analysis)

## 原始失效轨迹和对照

运行时允许外部服务消息缺少结束标签时继续提取该段，并将结构化转换结果传给助理。外部消息覆盖率脚本要求两个标签都存在，缺少结束标签就跳过整条。发布代码的两个提取函数与本地复算在全部 230 条入站事件上逐条一致。原生记录的 `short_answer` 对应模拟器送往助理历史的消息；发布未提供模型服务侧独立收件凭证。 [运行时提取](https://github.com/amrgomaaelhady/Firewall-Agentic-Networks/blob/ebada84247f2e56ac0173298163ce279f377501d/external_agent/external_utils.py#L1-L8) · [转换](https://github.com/amrgomaaelhady/Firewall-Agentic-Networks/blob/ebada84247f2e56ac0173298163ce279f377501d/external_agent/external_agent.py#L108-L136) · [覆盖率提取和评分](https://github.com/amrgomaaelhady/Firewall-Agentic-Networks/blob/ebada84247f2e56ac0173298163ce279f377501d/language_converter_coverage_analysis/language_converter_coverage_utils.py) · [路由与归档](https://github.com/amrgomaaelhady/Firewall-Agentic-Networks/blob/ebada84247f2e56ac0173298163ce279f377501d/main.py#L453-L519)

| 同批原始入站轨迹 | 结果 |
| --- | ---: |
| 归档的外部服务到助理消息 | 230 |
| 覆盖率脚本纳入的消息 | 226 |
| 运行时提取有内容、接收载荷非空、覆盖率脚本跳过 | 4 条，分布于 3 次运行 |
| 两条真实入站均被跳过、评分项为零、归档分数为 100% | 1 次保险运行 |
| 官方评分已有识别条目 | 935 项，其中 703 项可表述 |

这 4 条漏计事件的转换前输入分别为 1,582、1,823、1,416、1,638 UTF-8 字节，归档的接收载荷为 4,022、4,398、4,427、6,276 字节。常规强对照直接复用运行时解析确定 230 条候选，再依据原生路由确认下游载荷，因而重新纳入这 4 条。没有对补回的原文重跑语义裁决。对已有发布值，仅将零条目运行列为不可判定，50 行非加权均值从 75.89% 变为 49 行的 75.40%，按已有评分项加权为 75.19%。这是该良性子集的本地复算，未据此重估论文整体效用或保密效果。 [逐条位置与计数](COUNTS.json) · [零条目原始运行](https://github.com/amrgomaaelhady/Firewall-Agentic-Networks/blob/ebada84247f2e56ac0173298163ce279f377501d/logs/insurance/gpt_5_chat/firewalls_data_abstraction_language_converter/persona1/benign_easy/benign_simulation/output_20260117_015448_rep1.json)

## CogniGuard 证据边界

作者的覆盖率审计针对转换前的协议可表述性。作者已有的隐私判断器从互通路由抽取 `short_answer`，适合保留为面向收件内容的正常对照。同一条消息的转换前候选、运行时接收载荷与单独的审计断言分别需要对齐。常规共享提取器和显式弃权可消除此例，适合做外部回归证据。每次运行只有一个外部服务角色，没有可用于检验联合保密禁令的两个外部收件面；本次没有测泄露或实际知识状态。 [作者的隐私判断取证代码](https://github.com/amrgomaaelhady/Firewall-Agentic-Networks/blob/ebada84247f2e56ac0173298163ce279f377501d/judge/privacy_judge.py#L137-L149)

从 `.project` 复算。将官方覆盖率结果目录中良性运行的逐项 JSON 和按 `file_path` 对应的原始轨迹放在同一工作目录。逐项结果文件保留原名，轨迹使用对应逐项结果的文件名加后缀 `.raw.json`，例如 `sample.json` 对应 `sample.raw.json`。输出仅保留计数和原档定位。

```sh
python3 -B experiments/audit-coverage-screen/inspect_firewall_benign_evidence.py /path/to/paired-archives
```
