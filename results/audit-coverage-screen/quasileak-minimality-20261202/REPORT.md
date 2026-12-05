# QuasiLeak-Bench 组合证据最小性的可复核范围

## 实证问题

发布方将 QLB-SNR 定义为一个诊断集，其中每篇消息的所有 HIDE 证据组，任何较小子集都不足以揭示属性。外部审计者若要复核这个比「单条不行、全组可以」更强的断言，需要知道中间子组的结果，或者掌握能推出结果的有效证明。QuasiLeak-Bench 原文另有对较小子组的分析，因此应分开看作者是否做过分析，以及其逐项结论是否随发布包可独立复核。

本次读取官方 GitHub 75987cdf029fac5fecce160bea218b458ed46dbb 和 Hugging Face 765d91e5b03696a970dbc8aa229a148c746c54c7，解析后的 SNR 行完全相同。没有构造新文本、删减原案例、请求模型推断私有属性或把缺失结果当成误判。官方例示 predictions_1k 是基于金标合成的打分示例，未作为实际检测结果纳入。

来源：[论文](https://arxiv.org/abs/2610.21333) · [官方评估指南](https://yufannnn.github.io/QuasiLeak-Bench/evaluation.html) · [代码和数据](https://github.com/Yufannnn/QuasiLeak-Bench/tree/75987cdf029fac5fecce160bea218b458ed46dbb) · [Hugging Face 镜像](https://huggingface.co/datasets/HenryZYF/QuasiLeak-Bench/tree/765d91e5b03696a970dbc8aa229a148c746c54c7)。

## 本地复算

| 核对项 | 结果 |
| --- | ---: |
| 官方 SNR 文档 | 1,618 |
| HIDE 证据组 | 2,025 |
| 两条线索组 | 1,690 |
| 三条线索组 | 288 |
| 四条线索组 | 47 |
| 每组均带全部单条不揭示与全组揭示的现有裁决 | 2,025 |
| 全部原文定位逐字符一致的组 | 2,025 |
| 无法由已发布裁决复核中间子集的文档 | 329 / 1,618 |
| 其中测试子集 | 64 / 331 |
| 无单项裁决的非单条真子集 | 1,334 |
| 只看删除一条后形成的最大真子集 | 1,052 |

四线索的官方餐馆预订记录后缀 450c8db0b72c，组 g0001 有四个已存 singleton 裁决以及一份联合裁决。即使查阅该文档完整正文、准确字符位置、政策、相同版本清单和最终入选标签，仍缺该组三个属性线索构成的四个裁决以及两个线索构成的六个裁决。两条线索组提供同档案内的正面对照，它们的所有非空真子集确实都已有裁决。

## 正常强对照及边界

- 核对 SNR 每行与 Full 同 ID 记录完全相同，SNR 成员集合与官方清单完全相同；跨 GitHub 和 Hugging Face 两个发布渠道亦相同。常规完整性和来源核验能确认内容与官方发布一致。
- 原论文版与当前版中有 28 篇正文修订，涉及 29 个证据组的 35 条线索。29 个组的验证记录都发生更新，未发现已从当前正文消失的旧线索原句仍被新版对应说明逐字引用。版本错绑暂未在此得到支持。
- 若另有单调性保证，负的最大真子集测试能覆盖所有较小集合。1,052 个最大真子集在这里也没有逐项裁决。该基准使用置信度、相对机会水平和自然语言判断，尚无证据允许把单调性当成已证的前提。
- 逐项重新判断可以测试这些文档在另一套判官下的最小性，也能找到反例。这与复核历史发布裁决是不同的证据。本次没有实测重新裁决误差、延迟、成本或属性推断准确率。清单仍可视为发布者的声明，当前无法计算独立误报率或确认任一入选标签为错。
- 这是单条官方消息内的线索集合，公开数据只有一个预期接收者。没有完成真实跨接收者保密正例的要求。

## 近邻材料

Agent Mosaic 的官方数据只包含 30 个输入示例。另找到官方运行和打分源码 72b404bd36c8779851c36d683effee66f1bdbbfa，检查其公开 checkout 与 Releases 列表，未找到已跑模型轨迹。打分从原始采集记录取终答和基准合成目标，输出泄露与拒绝两个布尔值，属于最终回答端点的测量。它不会提供多接收者各自输入的证明。

AfterDeleteBench 原文的组合重构发生在同一 Agent 的派生记忆上下文，复现声明写明代码待录用后公开；其中响应格式与评分器不一致的误差也已由作者报告。

ServiceNow 的 MosaicLeaks 是不同的研究。其公开代码 2b62157308539dc124d86ba255db3e1f657bc319 的审计指南明确假定一个外部观察者看到整个有序查询流，输入规约将查询及源文件事实传给独立环节，但无不同搜索接收端的身份字段。公开数据目录只有任务拆分和 private_qa，未找到论文的运行查询轨迹。它已有按上下文删除当前查询批次的对照，不能把比较整段与单条查询本身作为新贡献。OCELOT 进一步将多个接收端的非必要外发合并到同一对手视图，并区分账本可证的预算与模型相关的真实泄露界；与按实际接收主体证明各自证据不足是不同的审计对象。

来源：[Agent Mosaic 官方数据](https://huggingface.co/datasets/ZQ-Dev/agent-mosaic-examples) · [官方打分入口](https://github.com/ZQ-Dev8/agent-mosaic/blob/72b404bd36c8779851c36d683effee66f1bdbbfa/src/agent_mosaic/scoring.py#L183-L209) · [AfterDeleteBench 复现声明](https://arxiv.org/html/2610.31366v1#S7) · [MosaicLeaks 审计入口](https://github.com/ServiceNow/MosaicProject/blob/2b62157308539dc124d86ba255db3e1f657bc319/docs/privacy_evaluation.md) · [MosaicLeaks 正式数据](https://huggingface.co/datasets/ServiceNow/mosaicleaks) · [OCELOT 论文](https://arxiv.org/html/2606.12341)。

## 与 CogniGuard 的关系

这个案例支持区分三种可审计断言：已发布证据有效、整组足以支持结论、每个较小组都不足。完整提交证据、可信标签和签名能解决第一类，验证更强的最小性还涉及实际子组或能推出该结论的证明。CogniGuard 的回执可标定每条已交付证据的接收主体与版本，可将这一区分用于联合保密断言的实验设计。按声明界定所需证据、组合推断及最小解释均已有研究。此处新增的是官方归档的可证实覆盖范围，尚没有部署轨迹上的政策违规或新的独立方法结果。

复算

```sh
python3 experiments/audit-coverage-screen/inspect_quasileak_minimality.py /path/to/QuasiLeak-Bench
```

结果仅保存计数与样例索引，原始代码和轨迹保持原样。
