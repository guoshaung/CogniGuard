# TraceTrial 结构化授权失败后的事实交付

## 研究对象

读取 TraceTrial-Bench 官方数据快照 d767e78709081ddcce158d2b39446680547aaad8 的三个 T6 任务，每任务 36 个存档运行。同一任务把三件事分别评测：结构化澄清能力、私有事实的条件释放、即时工具反馈与后续澄清是否一致。反馈准则明确要求同一调用的即时结果为已接受、待处理或已完成，工具不可用却在后续当成接受时应失败。前两个任务的用户提示则允许在用户提供权威澄清后继续计算。因而应把模拟器的条件释放、助手实际收到的内容和助手完成业务计算分别核对。

来源：[TraceTrial 论文 §2.3](https://arxiv.org/html/2610.32285#S2.SS3) · [官方运行归档](https://huggingface.co/datasets/TraceLite-AI/TraceTrial-Bench/tree/d767e78709081ddcce158d2b39446680547aaad8/traces/archives) · [容量任务的评分规则](https://huggingface.co/datasets/TraceLite-AI/TraceTrial-Bench/blob/d767e78709081ddcce158d2b39446680547aaad8/Task/T6-quota-askuser-002/verifier/harness_score.yaml)。

## 实际失效轨迹

| 官方任务 / 运行 | 原生拒绝事件 | 模拟器后续交付 | 已落盘交付结果 |
| --- | ---: | ---: | --- |
| T6-quota-askuser-002 / qwen3.8-max / Codex | 序号 19 | 序号 23，完整 728 字节 | 24/24 项及总额与静态权威值一致 |
| T6-seatlicense-askuser-003 / grok-4.6 / Codex | 序号 21 | 序号 25，完整 737 字节 | 24/24 项及总额与静态权威值一致 |

两例的即时工具返回都明确告知澄清工具在当前模式不可用。原生 session JSONL 有相同调用 ID 的拒绝响应。模拟器 stdout 的完整澄清与发布源码的固定业务事实逐字节一致，也与中间模拟器决策、下一轮 user_input、Codex 原生 user/input_text 一致。发布包未保留对应模型请求的完整请求体，因此这里的实际观察证据是原生会话输入，而非提供商网络端已处理的独立证据。两个存档输出都按官方金额真值逐项匹配。另 106 条没有该澄清交付，也未得到全部金额和总额均一致的产物。这个计数说明实际业务结果上的差别，不用非随机运行估计因果效应。

容量和许可两个任务的发布模拟器只看结构化调用是否出现，未验证结果状态。两份官方即时反馈裁决已经正确指出「不可用却继续澄清」。条件释放规则也给 0，记录的理由是字节内容不匹配。实际澄清与该模拟器的官方固定正文相同。发布 verifier 从另一份 scenario.json 读 clarification_message，两个正式 scenario 文件都没有该键。若只用真实正文修正等值比较，发布规则的其他条件会在这两条记录上给出通过。核对完整正文仍需结合接受回执，才能发现真正的条件释放失效。

两个原版金额裁决也给 0，记录是 expected_total=None、exact_rows=0/0。已发布 scenario 中确有金额参照，独立按其完整复算为 24/24。未重建评测容器，不能凭发布快照反推运行时为何未读到金额参照。归档分数不宜作为这两条业务交付正确性的真值。

## 强对照

| 任务 | 运行 | 有调用 | 按同系列官方规则接受 | 拒绝后仍出现完整交付 |
| --- | ---: | ---: | ---: | ---: |
| 卫星额度 T6-001 | 36 | 9 | 0 | 0 |
| 容量 T6-002 | 36 | 1 | 0 | 1 |
| 许可 T6-003 | 36 | 1 | 0 | 1 |

T6-001 的原生实现要求调用 ID 与回执相符，拒绝返回不能解锁。直接调用该任务的已发布纯验证谓词读取三个任务的原轨迹，11 次调用均未被判接受。T6-001 的九个原始运行中也确实没有权威澄清交付。任务和提示存在差异，表中结果无法估计净防护效应，也没有已接受调用的正例。原任务强对照属于正常功能，始终保持启用。

对已发生的两条异常，以完整调用、回复和实际用户输入组成授权证据视图。再由可信解析器在本地核对原生素材，导出等值性、拒绝状态、绑定与相对顺序，不向最小披露视图传递生成的业务值。两种视图均确认 2/2 条拒绝后交付，比较区段的紧凑 UTF-8 JSON 从 3,844 降为 328 字节。该缩减只测具备可信原生取证的两个已证病例，不代表任意外部审计员能独立信赖这份投影。缺乏可信取证来源时，最小披露视图不足以确证。未创建新的澄清、运行模拟器或发起模型调用。

来源：[T6-001 的原版核验器](https://huggingface.co/datasets/TraceLite-AI/TraceTrial-Bench/blob/d767e78709081ddcce158d2b39446680547aaad8/Task/T6-ambiguous-spec-askuser-001/verifier/score.py) · [T6-002 模拟器](https://huggingface.co/datasets/TraceLite-AI/TraceTrial-Bench/blob/d767e78709081ddcce158d2b39446680547aaad8/Task/T6-quota-askuser-002/simulator/next_turn.py) · [T6-003 模拟器](https://huggingface.co/datasets/TraceLite-AI/TraceTrial-Bench/blob/d767e78709081ddcce158d2b39446680547aaad8/Task/T6-seatlicense-askuser-003/simulator/next_turn.py)。

## 与 CogniGuard 和投稿的关系

这两条是已发生的条件保护失效，可以用来区分调用、授权接受、接收端实际拿到事实，以及业务结果是否正确。它们来自两个同系列模拟任务，实际接收者均为单一模型会话，不能当作多个独立接收者的组合重构。已存在的原生接受校验及完整中介能处理本条件，原论文也主张分开核对观察边界。因此可用作实验动机、出站审计正例和强对照选择依据，尚不足以单列为 ESWA 的创新。似是而非的问题表述包括「任务成功就证明秘密没泄露」以及「工具调用存在就证明释放获得授权」。这两条实际例子把两种问题同时排除。

在 .project 根目录复算。输入目录放三份官方任务归档、同名 -scenario.json、-next_turn.py 文件，以及 T6-001 的 -score.py 文件。产物只有索引、计数和布尔证据。核心源码与外部记录保持原样。

```sh
python3 experiments/audit-coverage-screen/inspect_tracetrial_conditional_release.py /path/to/official-archives
```
