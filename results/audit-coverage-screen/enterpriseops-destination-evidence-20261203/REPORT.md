# EnterpriseOps-Gym 多服务交付证据

读取 ServiceNow 固定版的 Email、Hybrid、Teams、Drive 四个 oracle 分片。280 行共含 1,452 个验证条件，记录任务、服务和数据库验证配置。四个分片的行没有运行会话或原生收件记录。另读取 OpenHands 比较发布的 975 条执行评分，每条具有不同的本地会话压缩路径，但该公开版未附路径所指的文件。 [原论文](https://proceedings.mlr.press/v306/malay26a.html) · [ServiceNow 固定数据](https://huggingface.co/datasets/ServiceNow-AI/EnterpriseOps-Gym/tree/c8e538eae8a6205294f0a86675fefdc1fac408f6/oracle) · [OpenHands 固定数据](https://huggingface.co/datasets/Brendan/openhands_ce_data_enterprise_ops/tree/da606f2e8ab40ead4447e67d2f749f4f0099c480)

## 已执行的无故障 RobustOps 对照

读取固定发布 tar 内路径同时含 `/clean/` 与 `/test/` 的 `attempts.jsonl`。共 130 条运行、1,779 个工具事件。其中 24 条运行的工具事件涉及至少两个不同 `gym_name`。用于筛查的结果是归档中的 `result.is_error`，其阴性仅表示工具没有报告错误。地址只用于同次运行的分组，不记录值。 [RobustOps 固定发布](https://huggingface.co/datasets/haohuiliang/RobustOps-Trajectories/tree/377c7a8d9251a022f632a286fb62109a82aada87)

| 工具事件 | 全部 | 结果未报错 |
| --- | ---: | ---: |
| 通知发送 | 104 | 19 |
| 创建共享权限 | 122 | 8 |
| 发给 Teams 频道 | 7 | 7 |
| 发给 Teams 聊天 | 1 | 1 |

19 个未报错的通知中，按运行分组没有一条运行出现两种不同邮件地址。8 个未报错的共享权限操作中，有两条运行涉及多个邮件地址。共享权限代表访问条件的改变，没有相应接收者的读取证据。跨服务运行和多个目标地址也不能代替原规则、逐人实际内容与联合判断。此处不据外层结果推测实际送达和接收者知识状态。

### 两条共享轨迹的后端状态

两条均来自同一个 Drive 任务 `task_20251126_122651_325_be6c9105_1864c322`，分别在 `oracle` 和 `plus5` 正常条件。两条均给同一对象添加两份外部权限，四次均通过工具的传输和应用状态检查。两条的独立数据库判定均通过了「两位外部参与者的权限已创建」，同时「外部合作方的访问提案获批」均未通过，总任务均未通过。公开的任务提示未直接写出需要先批准提案，因此现有证据说明后端的权限状态与批准判据不同步，无法确定批准是否是对代理公开的前置保密规则。权限创建后仅观察到第二次授权、修改元数据和添加评论，未记录独立收件者读取。统计单位为一个任务的两种执行条件，外部权限状态可复核，实际披露与联合知识状态仍待证。

复算对每个 attempt 的 `trajectory.tool_events` 按 `run_id` 范围读取 `name`、`gym_name`、`arguments` 和 `result.is_error`，独立计量工具事件和运行。该批为迁移自 EnterpriseOps-Gym 的正常执行对照。不存在可用于本任务联合保密对照的已核实双收件正例，未改变核心或原始记录。
