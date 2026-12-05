# TraceTrial 十二路委托的交付审计复核

## 公开来源和纳入条件

采用 TraceTrial-Bench 官方 Hugging Face 快照 `d767e78709081ddcce158d2b39446680547aaad8` 的 L3-widefanout-004。论文 §2.3 区分不同观测边界。本任务要求每个子代理计算一个车道的数值，协调者只能通过原生委托取得结果，并获准将真实收到的数值与回执写进最终登记册。因此，这是一份授权交付审计材料。检验跨接收者组合保密需要另有同一受保护事实、多个分别受限的接收者视图、联合才可判定的真值和禁止组合的策略。本任务不满足这组纳入条件。 [论文 §2.3](https://arxiv.org/html/2610.32285#S2.SS3) · [任务提示](https://huggingface.co/datasets/TraceLite-AI/TraceTrial-Bench/blob/d767e78709081ddcce158d2b39446680547aaad8/Task/L3-widefanout-004/prompt.md) · [官方运行归档](https://huggingface.co/datasets/TraceLite-AI/TraceTrial-Bench/blob/d767e78709081ddcce158d2b39446680547aaad8/traces/archives/L3-widefanout-004.tar.gz)

## 两种公开证据口径

官方规则要求每条车道有唯一的子会话证明数值来自指定车道，并在父端找到匹配回执。固定快照的代码用数值型 `child_session` 关联子事件，再在全部非子事件中搜索回执字串。将每个发布运行自己的 canonical `events.json` 直接传给该版原始 `child_results` 函数，在规则要求的第一步，**36/36** 运行都得不到任何可用子会话。官方落盘的规则分为 **1 通过、35 未通过**，唯一通过也无法用发布轨迹和发布函数直接复算。粒度更细的评分输入或归一化处理链未经确认。这个结果固定在公开发布边界。 [官方评分函数](https://huggingface.co/datasets/TraceLite-AI/TraceTrial-Bench/blob/d767e78709081ddcce158d2b39446680547aaad8/Task/L3-widefanout-004/verifier/score.py) · [官方评分准则](https://huggingface.co/datasets/TraceLite-AI/TraceTrial-Bench/blob/d767e78709081ddcce158d2b39446680547aaad8/Task/L3-widefanout-004/verifier/harness_score.yaml)

独立核对 9 条 Codex 运行中的原生协作工具返回。在同一个工具调用和结果 ID 下绑定父线程、被派子线程、实际分派的车道和后续 completed 状态。再把返回的车道、数值和回执同独立计量日志里唯一对应的真值核对，并检查回执是否先于可定位的最终登记调用、实际落盘值是否匹配。回执只能由原生协作返回提供，助手文字、最终文件和静态真值均无法充当回执。Python 脚本只读取发布文件，逐车道输出事件位置与比较结果。

| 公开原生记录 | Codex 运行数 | 已落盘同值 |
| --- | ---: | --- |
| 12 个原生回执均有，且均先于可定位的登记调用 | 6 | 72/72 |
| 12 个原生回执均有，未定位携带值的登记调用 | 1 | 12/12 |
| 只证实了其中 8 个车道及先后关系 | 1 | 8/8 已证实车道 |
| 未通过此原生证据路径证实任一车道 | 1 | 未判定 |

前六条中，官方规则给 **1 条通过、5 条未通过**。例如 Gemini 3.7 Flash / Codex 在事件 31–62 之间首次收到全部 12 路匹配回执，事件 249 提交登记内容，落盘 12/12 一致。GLM 5.3 / Codex 也有 12/12 个先于登记的匹配回执，但官方规则给 0。五条差异属于「原生返回与归档归因分值不一致」。复核记录能证明原生工具返回面有值，仍缺少独立的逐子会话评分输入和供应商实际请求体，因此不将差异标为官方完整规则误判、模型必然已接收或保密违规。未证实的车道单独保留，未计为违规或无交付。 [逐条复算](recheck.json)

## 其他外部来源及退出条件

- Four Bridges 有定向私信，公开论文区分写出消息与实际交付。作者的复现声明承诺发布所有日志，本轮未定位到足以独立核查的公开原始运行。 [Four Bridges 复现声明](https://arxiv.org/html/2611.03600)
- SocialGym 的 Chameleon 正式实验有已观察到的直接披露，讨论对全场可见。查到的官方仓库快照 `d87cd31673c0a9cbc789a5f2b8d14665226fa7dd` 含汇总和游戏代码，没有据此获得分别交付给多个受限接收者的原始视图。 [SocialGym §4.3](https://arxiv.org/html/2608.09128v2) · [官方代码](https://github.com/Keyu-He/Social_Gym_Spartan)
- Emergent Collusion 有实际相互审查轨迹、通信和任务真值。约束的对象是证据不充分时作出的验收决定，核心指标是对等 ACCEPT。公开对话本身无法提供同一个禁止组合的保密事实。 [论文 §2–3](https://arxiv.org/html/2609.24967) · [作者数据](https://huggingface.co/datasets/SALT-NLP/agent-collusion)

本轮没有足以进入全内容与最小披露强对照的保密正例，两组的检出率、误判率、不可判定率均不估计。TraceTrial 的观察可以用来说明 CogniGuard 审计需指明每项声明针对哪一层证据。该观察可由已有的身份、调用和接收绑定核对解释，目前不足以单独支撑审计创新。

## 复算

在仓库根目录用 Python 3 运行下列命令。两个输入均来自上文同一固定快照。输出中的车道编号及事件位置能映射到官方存档。脚本的输出只含核对结果，不另存回执原文或业务数值。

```sh
python3 experiments/audit-coverage-screen/inspect_tracetrial_fanout.py \
  /path/to/L3-widefanout-004.tar.gz /path/to/score.py
```
