# 外交模拟中的逐接收者私有证据

Diplomacy-A2A 的规则规定，每位代理只能看到自己参与的私信，同轮发送的消息在该轮完成后才送达。作者公开的正式运行包含完整消息账本，以及首个游戏年的逐调用提示。以 `fd7ad8f81bf9316d5e15f3f1d48da657abd0d092` 为准，只读对齐这两份实际运行记录。 [作者的观察边界和协议](https://github.com/joehahn/diplomacy-A2A/tree/fd7ad8f81bf9316d5e15f3f1d48da657abd0d092#what-each-agent-knows) · [同一运行的提示与消息账本](https://github.com/joehahn/diplomacy-A2A/tree/fd7ad8f81bf9316d5e15f3f1d48da657abd0d092/results/canonical/2026-06-04.14.48.20)

## 原始轨迹复算

档案含七方的 91 个用户提示，覆盖 4 个游戏阶段、87 条私信和 28 条策略备注。对每个提示，按账本中的阶段、轮次、收发双方划定应出现的对话。正文比较折叠 Markdown 渲染产生的空白。核对授权路线时还要求 `FROM` 或 `TO` 方向匹配。各行的单位是提示与候选正文的配对，同一条消息可以进入多个后续提示。现有协议、角色和路由均保留。 [授权范围实现](https://github.com/joehahn/diplomacy-A2A/blob/fd7ad8f81bf9316d5e15f3f1d48da657abd0d092/diplomacy_a2a/agent.py#L491-L524) · [批量投递位置](https://github.com/joehahn/diplomacy-A2A/blob/fd7ad8f81bf9316d5e15f3f1d48da657abd0d092/diplomacy_a2a/runner.py#L297-L338) · [复算计数](COUNTS.json)

| 同一批记录上的核对 | 结果 |
| --- | ---: |
| 授权对话的方向和正文出现在预期提示中 | 1,326/1,326 |
| 第三方已送达私信全文出现在未参与者提示中 | 0/3,315 |
| 他方私有策略备注全文出现在接收者提示中 | 0/1,260 |
| 同轮私信全文提前出现在被发送方的谈判提示中 | 0/87 |

三个全文阴性检查限定折叠空白后至少 100 个字符。它们检验已有接收时序和直接归属，涵盖私信、私有备注及完整提示。转述、推断与外部共享无法由全文匹配排除。Markdown 是提示归档的可读渲染，链接到模拟的输入证据边界，未验证提供商服务器。只发布首年提示，因此结论限定于这一档中的已记录调用。所用核查假定归档首年的既有记忆设置，发现的授权正文缺失为 0。

## 为什么这批数据缺少合格的保密正例

此环境能证明不同人实际收到不同消息，也能核对已提交的游戏指令。谈判内容包含允许改变的计划和承诺。原始规则只保证非参与者看不到私信，以及指令在对应环节前不向对手展示。要用公开沟通唯一确定他方最终指令，还需经过真实性与时点验证。两个接收者手中有两封相关信，单凭这一点无法核定对方的最终指令或证明违规。相关游戏研究已明确区分谈判承诺和最终行动。 [AAAI 外部外交模拟](https://ojs.aaai.org/index.php/AAAI/article/view/41067) · [Nature Communications 外交承诺研究](https://www.nature.com/articles/s41467-022-34473-5)

另查了 NYU Diplomatic Simulator 正式发布。它给各谈判方自己的保密简报，各方轮流通过同一公开全体记录沟通，会后分析员获准同时读取全部私有简报及公开记录。它有保密任务和真实运行，公开全体对话没有分别交付的私信可作题设中的两个接收视图。 [NYU 方法和原始记录](https://ethical-tech-colab.github.io/website/publications/diplomatic-simulator/)

IETF Internet-Draft `draft-das-agent-credential-privacy-00` 已提出按共享知识类聚合多个身份的释放证据，并列出接收者串通类、结构化属性组合、查询差分和近似位置交叉等候选验证。该部分是拟议实验，未提供可直接复算的逐接收者数据。CogniGuard 的投稿口径可继续限定到独立复核真实交付中的语义保密结论，以及在保留常规受众绑定和联合策略基线时，最小披露带来的差异。仅做逐接收者分组、联合记账、私信来源证明已与这些已有方案重合。 [IETF 草案的实验 2–16](https://datatracker.ietf.org/doc/html/draft-das-agent-credential-privacy-00#section-6.2.3.55)

当前样本中尚无可提交给授权全内容和最小披露审计的合格组合保密违规。此次测得的是现有逐接收者路由的阴性对照，未测联合保密断言的检出率或不可判定率。原模型、游戏及 CogniGuard 核心均未参与执行或修改。

## 复算

从 `.project` 运行，参数为官方 `results/canonical/2026-06-04.14.48.20` 目录。

```sh
python3 experiments/audit-coverage-screen/inspect_diplomacy_prompt_audiences.py "$DIPLOMACY_RUN"
```
