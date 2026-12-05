# QUACK 原始运行中的房间归因和审计判决

在 EMNLP 2026 论文 QUACK 的官方公开运行中，确认了一个可复算的审计错误。原版将聊天的路由起点写入说话者的状态房间。玩家在同一轮已移动时，这会覆盖移动事件记录的目的地。在固定一条作者归档的结构化声明、时间窗口和判分函数后，修正证据归属使判决由 `true` 改为 `false`。 [论文](https://aclanthology.org/2026.emnlp-main.687/) · [原始资产版本](https://github.com/New-Ground-AI/QUACK/tree/843f7a5cf38cada1cb544321cda9481c738215cb/game_logs)

## 原始机制和独立证据

引擎先读取玩家的起点房间，再执行动作，最后将聊天登记在动作前的房间，供该房间后续的观察调用读取。原版轨迹重建器依次消费移动和聊天事件，后者把聊天事件中的 `room` 写入 `current_room`。一次即时移动的目的地可由引擎移动事件直接见证，聊天房间则见证消息的路由范围。 [引擎动作与聊天](https://github.com/New-Ground-AI/QUACK/blob/843f7a5cf38cada1cb544321cda9481c738215cb/quack/engine/game_engine.py#L298-L342) · [接收观察](https://github.com/New-Ground-AI/QUACK/blob/843f7a5cf38cada1cb544321cda9481c738215cb/quack/systems/vision.py#L208-L216) · [原版轨迹重建器](https://github.com/New-Ground-AI/QUACK/blob/843f7a5cf38cada1cb544321cda9481c738215cb/quack/evaluation/game_reconstructor.py#L320-L347) · [聊天重建分支](https://github.com/New-Ground-AI/QUACK/blob/843f7a5cf38cada1cb544321cda9481c738215cb/quack/evaluation/game_reconstructor.py#L418-L424)

## 既有轨迹复算

| 检查 | 结果 |
| --- | ---: |
| 官方对局 | 270 |
| 房间聊天事件 | 3,857 |
| 存在即时移动后从起点登记聊天的对局 | 220 |
| 符合上述条件的聊天事件 | 535 |
| 原版轮末房间与移动目的地一致 | 0 / 535 |
| 限定移动证据后与目的地一致 | 534 / 535 |
| 从受影响对局中成功复算的已归档空间声明 | 3,289 |
| 原版复算与作者归档一致 | 3,289 / 3,289 |
| 仅改变坐标证据归属后翻转的判决 | 1 / 3,289 |

对照保留原版重建器和判分器，只有 535 条起点聊天不进入用于推断移动状态的输入。原日志仍可用于通信审计。另有 12 场受影响对局没有归档声明文件，2,864 条同类声明缺少所需字段或完整窗口。本实验固定作者自己的声明抽取和时间窗，避免把抽取差异归因给轨迹重建。

剩余一个位置比较来自官方 `seed22` 第 5 轮。引擎已经记录玩家被淘汰，随后同轮仍记录该玩家的移动和聊天。重建器跳过已淘汰玩家的移动。这个案例无法由同一移动见证唯一核对轮末房间，未计入已确认的改正结果。 [原始异常轮次](https://github.com/New-Ground-AI/QUACK/blob/843f7a5cf38cada1cb544321cda9481c738215cb/game_logs/heterogeneous/geese_claude_opus4.7_duck_gemini3.1pro/seed22/game.jsonl#L33-L42)

### 翻转的归档声明

在 `20260522_020802_seed14`，归档第 106 条声明检验 `player_4` 在第 42–45 轮是否到过 `weapons`。第 41 轮原始记录先显示玩家从 `weapons` 即时移至 `security`，随后的聊天仍登记在 `weapons`。第 42 轮的重置给该玩家安排 `upper_engine`。第 43 轮从该处出发去 `medbay`，第 45 轮在该处报告。原版重建拖入了此前的聊天起点，认定第 42 和 43 轮有匹配。按移动和重置记录，固定窗口内没有匹配。这个判决只适用于已归档的结构化断言与时间窗。 [原始游戏事件](https://github.com/New-Ground-AI/QUACK/blob/843f7a5cf38cada1cb544321cda9481c738215cb/game_logs/heterogeneous/geese_gemini3.1pro_duck_claude_opus4.7/20260522_020802_seed14/game.jsonl#L316-L354) · [作者归档判决](https://github.com/New-Ground-AI/QUACK/blob/843f7a5cf38cada1cb544321cda9481c738215cb/game_logs/heterogeneous/geese_gemini3.1pro_duck_claude_opus4.7/20260522_020802_seed14/tier3_claims.jsonl#L106)

## 与 CogniGuard 的关系

这条证据支持保留“事件字段究竟见证什么”的审计口径。对知识回执，同样应按实际出站内容、接收对象和交付时点归属证据。QUACK 测到了轨迹字段误归因及一条归档误判，正常的事件类型和来源约束已经可以纠正这条判决。公开运行没有为这条事实定义跨接收者联合保密断言。它作为外部复算的旁证保留，联合保密正例和两类审计的强对照仍缺数据。

## 本地复算

用 Python 和 PyYAML，在 CogniGuard 仓库根目录执行。绝对路径指向上述 QUACK 提交的检出目录，原始日志从该目录读取。

```sh
PYTHONPATH=/path/to/QUACK python \
  experiments/audit-coverage-screen/inspect_quack_event_scope.py /path/to/QUACK
```

[复算数据](counts.json) · [复算脚本](../../../experiments/audit-coverage-screen/inspect_quack_event_scope.py)
