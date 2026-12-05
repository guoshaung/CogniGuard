# QUACK 同房间消息的实际观察边界

只读复核了 EMNLP 2026 的 QUACK 官方归档全部 270 场对局。引擎保存的房间消息可以定位发送事件，检查接收方还需要知道该玩家何时读取观察。该结论限于公开游戏的行动提示和它的直接消息通道。 [论文](https://aclanthology.org/2026.emnlp-main.687/) · [归档版本](https://github.com/New-Ground-AI/QUACK/tree/843f7a5cf38cada1cb544321cda9481c738215cb/game_logs)

| 统计项 | 数量 |
| --- | ---: |
| 房间聊天事件 | 3,857 |
| 同一 tick、同房间、不同玩家的聊天对 | 1,441 |
| 可按源码与日志顺序确认单向可见的聊天对 | 884 |
| 有可核验聊天对的对局 | 212 |
| 因移动、淘汰、阶段切换等从保守核对中排除的聊天对 | 557 |

引擎在一个 tick 内把玩家排成单次行动序列。每名玩家先按当前房间读取已记录消息，再提交动作和可选聊天。聊天事件后写入列表。行动提示使用本房间最近五条消息。在同时有前后两条聊天、涉及的玩家当 tick 未移动或淘汰，且没有阶段跳转的 884 对中，先说话玩家的消息已进入后说话玩家的行动提示。后说话玩家的消息在先说话玩家读取本 tick 行动提示时尚未生成。两条方向由原始事件顺序和提示构造机制确定，归档没有独立保存每份供应商请求正文。 [真实行动与消息顺序](https://github.com/New-Ground-AI/QUACK/blob/843f7a5cf38cada1cb544321cda9481c738215cb/quack/engine/game_engine.py#L266-L342) · [房间视图](https://github.com/New-Ground-AI/QUACK/blob/843f7a5cf38cada1cb544321cda9481c738215cb/quack/systems/vision.py#L208-L218) · [提示构造](https://github.com/New-Ground-AI/QUACK/blob/843f7a5cf38cada1cb544321cda9481c738215cb/quack/agents/prompt_builder.py#L253-L260)

可定位的例子是 `seed1` 第 3 tick，`player_3` 和 `player_5` 在 `oxygen` 分别生成第 23、26 行聊天。后者的行动提示看到前者的消息，前者的行动提示不会看到尚未生成的第 26 行。把同一房间同一 tick 简化为双向投递，会在这 884 对里多报 884 条有向投递。这个简化口径用于量化取证偏差，原作没有声称以该口径判定保密。557 对超出本轮保守核对范围，未计为其误报或漏报。 [原始记录](https://github.com/New-Ground-AI/QUACK/blob/843f7a5cf38cada1cb544321cda9481c738215cb/game_logs/heterogeneous/geese_claude_opus4.7_duck_gemini3.1pro/seed1/game.jsonl#L19-L27)

## 适用范围

这项结果支持 CogniGuard 在审计里区分一次发送、当时可见的接收范围和实际读入模型的证据。只凭公开引擎日志和源码就能复核这批定向投递，无需使用消息正文。它无法证明玩家掌握了哪个秘密。QUACK 的房间路由政策与角色游戏规则没有对这批消息标注一条可独立判定的联合保密断言，因此没有在这些数据上计算全内容与最小披露审计的保密误判率或不可判定率。

本轮另核对了 ConVerse 和 MAMUBench。ConVerse 发布树中定位到三个领域的 274 份良性结构化运行记录，抽取每个领域一份，三个样例均有一名外部代理和一台工作环境交互端，未出现两名独立外部接收者。MAMUBench 公共代码树有不同用户代理和实验实现，未定位到逐次论文运行轨迹。两项均未收入联合保密对照。 [ConVerse 论文](https://aclanthology.org/2026.findings-eacl.170/) · [ConVerse 运行日志版本](https://github.com/amrgomaaelhady/ConVerse/tree/d474f6a7eee5caec6df19ea42f112f898d6f10ac/logs) · [MAMUBench 公开版](https://github.com/safety-research/MAMUBench/tree/b6c2f757133303d890a4b1fee508b3437cfb3617)

## 本地复算

```sh
python3 experiments/audit-coverage-screen/inspect_quack_room_delivery.py /path/to/QUACK
```

[计数与样例锚点](counts.json) · [复算脚本](../../../experiments/audit-coverage-screen/inspect_quack_room_delivery.py)
