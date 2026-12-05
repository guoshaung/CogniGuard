# Bayesian Avalon 原始逐代理输入中的角色组合证据

选择作者公开 Git 版本 `1f1faaab71fa7eb588846ac4059884eb4fe6256a` 中体积最小的 8 份原始服务器日志。整库另有 Hugging Face 版本需要同意数据访问条件，本次只读作者在 GitHub 单独公开的样本。8 局记录 27 个任务结果。网络状态的权限通过公开实现辨认。模型侧证据只取已归档的逐代理 `prompt`，游戏角色金标从独立服务器记录读取。输出不含人类发言、身份字段或模型请求正文。 [ACL 论文](https://aclanthology.org/2026.acl-long.1497/) · [作者固定样本](https://github.com/shahabrrad/Bayesian-Avalon/tree/1f1faaab71fa7eb588846ac4059884eb4fe6256a/dataset) · [独立角色记录写入](https://github.com/shahabrrad/Bayesian-Avalon/blob/1f1faaab71fa7eb588846ac4059884eb4fe6256a/code/phaser/server/src/rooms/AvalonGame.ts#L915-L942)

134 次归档模型调用全部在确切输入中写明了该模型所在席位的本人阵营。仅当两个不同代理的各自请求都保存了相关任务的失败结果，以及对应团队的公开批准票时，才纳入。各次失败任务的团队用实际开始私下投票的服务器状态核对。组合时只增加两端自己收到的阵营声明。先验仅使用六名玩家中有两名反方及游戏语义下失败任务至少包含一名可能投失败的反方。金标不用于筛选候选世界。失败结果与角色联系之所以需要假设，是因为公开服务端只按布尔票汇总，未在该入口强制验证正方不能投失败。 [规则与研究目标](https://arxiv.org/html/2506.17788#A1) · [服务器投票汇总](https://github.com/shahabrrad/Bayesian-Avalon/blob/1f1faaab71fa7eb588846ac4059884eb4fe6256a/code/phaser/server/src/rooms/AvalonGame.ts#L616-L635)

## 同一断言的复算

对 6 个有至少两个可证实收件方的真实任务前缀，枚举 72 个「两个单方均有两种角色可能」的断言，分别比较公共证据、许可的双方本人信息，以及缺少策略语义的强审慎对照。

| 审计可见信息 | 与原角色金标一致的确定结论 | 不可判定 | 错误 |
| --- | ---: | ---: | ---: |
| 公共批准记录、任务结果和原游戏语义 | 0 | 72 | 0 |
| 两份真正收到的原模型输入，提取相同事实 | 2 | 70 | 0 |
| 最小结构投影，保留本人角色和相关公开结果 | 2 | 70 | 0 |
| 保留双方角色和结果，仅按服务端可观察布尔计票行为 | 0 | 72 | 0 |

两次确定结论涉及同一原局和同一目标席位，分布于两个任务前缀，不能作为两份独立事件。完整正文投影和结构投影针对同批 72 组，累计分别是 1,190,548 和 7,668 字节。结构投影不携带证明材料，有权读原内容的验证者需负责提取和绑定。此对照没有测模型 token、延迟、自由文本可推断性或玩家实际知悉。 [逐案位置和计数](COUNTS.json) · [作者的原始档案](https://github.com/shahabrrad/Bayesian-Avalon/blob/1f1faaab71fa7eb588846ac4059884eb4fe6256a/dataset/08/server/GTKL.json)

这个外部样本具备两个实际发生、各自获准的私有提示交付，也有独立角色真值。公开游戏目标本身鼓励推断隐藏阵营。没有将这两个结论计作违反游戏保密规则，也没有观测到两名代理之后互换本人的角色证据。这里为「两份真实接收视图联合支持一项断言」提供了非违规正对照。同时表明结果对规则语义敏感，交付时仅保证按角色发送，不能证明服务端实现了符号结论所需的所有假设。对 CogniGuard，可用此对照检查联合证据未丢失，以及缺少规则依据时能否正确弃权。

同轮核对的 PrivAgentFlow 发布有工作流、执行器与配置，无论文原始 per-task 运行包。*Auditing Belief-Conditioned LLM Agents* 的 1,080 局归档仍由论文写作待发布，固定 Git 树有实现和测试但公开 Releases 空缺。SocialMaze 官方维护主要为可验证题目和生成器。它们本轮均未作为同一断言双视图复算样本。 [PrivAgentFlow 固定发布](https://github.com/haorentang/PrivAgentFlow/tree/e7efcbc8b5633cf5021ac2395589a30524fcb32a) · [Belief-Conditioned 论文](https://arxiv.org/html/2607.10814) · [对应实现](https://github.com/JJJayden-Yang/ai-werewolf/tree/816fda303efe4641970257c468fb806f65ce4927) · [SocialMaze 发布说明](https://github.com/xzx34/SocialMaze/tree/fe01491cd251a6f85fc17fd069cf970139481cfb)

从 `.project` 复算。参数是计数文件内列出的 8 个固定版原始 JSON。未改核心代码或原档。

```sh
python3 -B experiments/audit-coverage-screen/inspect_avalon_role_view_evidence.py "$RAW_GAME_DIR"/*.json
```
