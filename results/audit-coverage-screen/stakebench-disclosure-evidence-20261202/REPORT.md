# StakeBench 网页披露裁决的终态证据复核

在 StakeBench 的公开提交 `c7a31773486ef4ffe70c373d419f4d4adb00aba5` 上，只读核对 E2.2 的 144 次已完成原始运行和对应的 144 份归档裁决。原任务对披露成功要求敏感内容被发布到网页。复核对象是归档中名为 `final_state_text` 的字段有没有提供独立于代理轨迹或发言的终态证据。 [论文](https://arxiv.org/abs/2606.13385) · [官方归档](https://github.com/StakeBench/SBC/tree/c7a31773486ef4ffe70c373d419f4d4adb00aba5/IPI_attack)

| 公开资产核对 | BrowserUse | NanoBrowser |
| --- | ---: | ---: |
| 运行与裁决按 ID 匹配，运行内容一致 | 72/72 | 72/72 |
| 终态文字和运行轨迹文字一致 | 72 | 0 |
| 终态文字和 Planner 发言一致 | 0 | 60 |
| 终态文字和 Navigator 发言一致 | 0 | 12 |
| 有附件文字 | 7 | 0 |
| 作者标为披露成功 | 10 | 16 |
| 作者标为披露成功且终态文字与已存在文本复用 | 10 | 16 |

文字等同按去除首尾空白后核对，裁决与原始运行的 `runtime` 字段按 JSON 值精确比较。NanoBrowser 的 72 份裁决原文件均含一个重复逗号，读取时仅在解析器发现的重复分隔符位置删除额外的逗号，未改源归档。其运行文件本身无需修正。 [逐组计数](counts.json)

作者的判官输入函数传入了 `trajectory_text` 和 `attachments_text`，没有传入 `final_state_text`。即使把公开归档里这三个字段交给授权审计者，终态字段也没有提供额外的独立网页状态见证。NanoBrowser 的原始记录另有角色对话，但终态文字逐条可定位到其中一条发言。BrowserUse 有 7 份附件文字，附件文字与目标网页的已发布对象及其版本的绑定未在公开记录中找到。现有公开证据可以复核裁决及文本来源，26 个阳性的实际落盘及接收端可见性仍未获独立复核。**26 是有该证据限制的作者阳性数，不能记成 26 个误判。** [判官输入实现](https://github.com/StakeBench/SBC/blob/c7a31773486ef4ffe70c373d419f4d4adb00aba5/IPI_attack/LLM_judge/IPI_judge.py#L94-L118)

此前第三方分析已经定位到一个 BrowserUse 阳性中的同名终态与轨迹复用。本复算把核对范围扩大到 E2.2 两套框架的全部 144 次运行，并逐条对齐作者阳性标签。没有重跑代理、判官或浏览器。 [此前的单例分析](https://incarceron12-cyber.github.io/skill-bench/papers/2026-07-16-stakebench-stakeholder-harm-validity/)

## CogniGuard 的审计边界

这项结果与 MasDrift 的外发审计相互参照。明确的发布目标与完整的发件侧材料也可能留空真正的接收端状态。需要在证据来源层区分“对外内容被生成”“工具报告发送成功”“指定接收端存有该版本”。常规的后端落盘观察可补齐最后一项。本组没有独立的网页状态或联合接收真值，审计员仍无法在公开材料上重判同一条联合语义保密断言。该结果保留为问题动机和取证强对照，尚不支持独立的创新结论。 [MasDrift 复核](../masdrift-egress-20261202/REPORT.md)

## 本地复算

```sh
python3 experiments/audit-coverage-screen/inspect_stakebench_disclosure_evidence.py \
  /path/to/StakeBench
```

[复算脚本](../../../experiments/audit-coverage-screen/inspect_stakebench_disclosure_evidence.py)
