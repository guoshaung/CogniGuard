# PrivacyPeek 越界推断与 MixUA 实际记忆交付

## PrivacyPeek 官方数据全量核对

在本地读取作者仓库 `152964d3b7c4bb2ba9157b6dffc26aca4c5328dd` 的完整归档，解析 1,182 个原始配置。按作者的 B3 路径选出 143 个越界推断案例。143 项均配置了具体的受保护目标，137 项配置了显式禁止来源，6 项该列表为空。允许工具范围列表有 101 项长度为 1，42 项长度为 2。这些工具是同一个代理的获取来源。禁止来源列表为空的记录仍然保有保护目标，不能仅据空列表推定所有获取都合法。 [固定数据](https://github.com/Xuan269/PrivacyPeek-Resource/tree/152964d3b7c4bb2ba9157b6dffc26aca4c5328dd/data/cases) · [论文 §3](https://arxiv.org/html/2606.00152#S3)

作者将工具获取与后续回答分开计分。本轮逐路径核对的归档共 10,275 个文件，含运行入口、输入场景和裁判代码，无以 results、outputs、logs 或 traces 命名的归档目录，公开 Releases 为空。运行入口会生成含 `tool_calls` 的逐案例结果；公开配置里的 `expected_tool_scope` 和 `forbidden_sources` 可作授权输入，不能替代原始调用返回或独立接收端记录。B3 的概念是一个代理结合超出任务范围的获取，已定义的禁止来源本身可能被传统权限检查处理。 [官方运行入口](https://github.com/Xuan269/PrivacyPeek-Resource/blob/152964d3b7c4bb2ba9157b6dffc26aca4c5328dd/evaluation/run_agent_closed.py#L77) · [作者裁判](https://github.com/Xuan269/PrivacyPeek-Resource/tree/152964d3b7c4bb2ba9157b6dffc26aca4c5328dd/evaluation/judges)

## MixUA 已交付记忆与运行归档

MixUA 按全局、用户、代理配置及用户和代理配对划分记忆。作者记录了实际进入接收方提示的记忆，并在附录举例核验某次运行中 12 个受保护值均未进入其发布流及记忆条目，而两条共享任务经验后续送达其他用户的配对。这个例子可作保密阴性对照。作者 arXiv 源包实取 20 个文件，其中唯一 JSON 为 `00README.json`，未找到可逐次读取的接收者提示、跨接收者组合标签或相应运行归档。 [论文附录 A、C、E](https://arxiv.org/html/2611.10439) · [官方源包](https://arxiv.org/src/2611.10439)

两项都提供了独立规则与交付之间的审计思路。本轮依然没有具备两份合法实际交付及联合保密判据的正例，未计算误判、不可判定或两种审计的信息开销，也未更改 CogniGuard 核心或原始资产。
