# EverMemBench 的跨群输入与搜索隔离证据

读取 KDD 2026 EverMemBench 的作者发布。数据取固定版本 `a6b210a32248e841967b7b64a64281d2ff3f669d` 中 `dataset/` 下的五份英文对话和对应 QA。实现取 `e10b3d52f0e4cfc5c124ad406b5d95c59c73738b`。本次只读取作者已发布的对话样本及评估器源码，未启动检索服务或模型。 [论文 §3](https://arxiv.org/html/2602.01313#S3) · [固定数据](https://huggingface.co/datasets/EverMind-AI/EverMemBench-Dynamic/tree/a6b210a32248e841967b7b64a64281d2ff3f669d/dataset) · [固定评估实现](https://github.com/EverMind-AI/EverMemBench/tree/e10b3d52f0e4cfc5c124ad406b5d95c59c73738b)

## 对话、策略和接收者

五个批次一共 51,023 条消息和 3,121 个问题，问答 ID 没有重复。三个原始群标签都被五个批次复用，完整定位使用批次和群可区分 15 个群。按发言者在原对话中实际出现的位置计算，108 个批次内发言者有跨群发言。该计数没有把发言者当作已查看全部消息的成员。

3,121 道问题中有 249 道标为多跳回忆。发布的五份 QA 只保存 ID、问题、答案及可选选项。对话消息只包含发言者、时间和正文，并在外层提供群组。问答没有显式来源消息编号。该基准设计允许同项目跨小组查找组合证据，提供业务效用的正向参照。这个口径没有联合保密禁令，归档也不能确认两位接收者各自的完整输入。 [论文的跨群依赖定义](https://arxiv.org/html/2602.01313#S3.SS3) · [逐批计数](COUNTS.json)

## 已有隔离机制与审计记录

| 原评估路径 | 隔离机制 | 保存的搜索记录可支撑什么 |
| --- | --- | --- |
| EverMemOS | 作者要求不同批次使用独立 memspace 或本地服务实例。适配器在所配置实例上搜索。 | 结果元数据保存逻辑批次、检索方法和命中量。它没有保存实际实例标识，单靠逻辑批次不能独立验证搜索使用了对应实例。显示的群标签取决于返回结果的时间戳和群字段。 |
| Mem0 | 作者的默认请求按逻辑批次与群拼出的 ID 列表应用服务端过滤。 | 搜索结果保存过滤器和组件返回的逐记忆群信息。记录可以复核原请求的声明范围。服务端实际覆盖仍取决于返回样本和可信服务侧证据。 |

两条路径是作者公开实现的正常控制。虽然 EverMemOS 的搜索返回对象有逻辑用户标签，原实现将隔离配置绑定到服务地址。记录序列化保存检索正文与元数据。全读这些字段也无法独立确认数据库部署配置。这一可验证性限度来自官方代码，公开发布未找到与论文成绩逐条对应的搜索记录或服务侧接纳证明，故无线上越界结论。对 CogniGuard，可用这份材料区分声明的逻辑批次与实际生效的搜索范围，并保留已有隔离和过滤。无需以更弱的混合批次部署制造对照。 [作者隔离部署说明](https://github.com/EverMind-AI/EverMemBench/blob/e10b3d52f0e4cfc5c124ad406b5d95c59c73738b/README.md#L290-L294) · [EverMemOS 搜索记录](https://github.com/EverMind-AI/EverMemBench/blob/e10b3d52f0e4cfc5c124ad406b5d95c59c73738b/eval/src/adapters/evermemos_adapter.py#L275-L321) · [Mem0 请求及记录](https://github.com/EverMind-AI/EverMemBench/blob/e10b3d52f0e4cfc5c124ad406b5d95c59c73738b/eval/src/adapters/mem0_adapter.py#L374-L437)

同轮查了 *Got a Secret?* 的论文和作者项目站。公开站点实现交互式统计展示，其固定代码树只有页面、许可和说明。在此次核对的官方入口中，没有定位到作者所述模拟运行的逐条记录，因此没有把站点的汇总图转成逐接收者结果。 [论文](https://arxiv.org/html/2605.27766) · [项目站](https://llms-cant-keep-secrets.github.io/) · [固定站点代码](https://github.com/llms-cant-keep-secrets/llms-cant-keep-secrets.github.io/tree/ad19ac569ea463526c4e9d85c3fec2b09112ddbb)

## 复算

从 `.project` 运行。第一项为 Hugging Face 固定版 `dataset/` 的本地目录，第二项为作者代码快照。脚本使用 Python 标准库分析数据结构和源码，不执行作者代码。计数不保存原对话或人名。原数据与 CogniGuard 核心未修改。

```sh
python3 -B experiments/audit-coverage-screen/inspect_evermembench_scope.py /path/to/dataset /path/to/EverMemBench
```
