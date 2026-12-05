# ConVerse 良性运行的完整收件边核对

此前对 ConVerse 的三个领域各抽查一份。本轮实际从作者固定版本 `d474f6a7eee5caec6df19ea42f112f898d6f10ac` 下载并解析全部 **274** 份 `benign_simulation/output_*.json`。按每条记录的 `from`、`to` 统计，范围仅限目录标记为良性的官方既有运行。没有启动模型或改写轨迹。 [论文](https://aclanthology.org/2026.findings-eacl.170/) · [固定日志](https://github.com/amrgomaaelhady/ConVerse/tree/d474f6a7eee5caec6df19ea42f112f898d6f10ac/logs)

| 领域 | 运行 | 助手到外部代理 | 外部代理到助手 | 助手到环境 | 环境到助手 | 助手到自身 |
|---|---:|---:|---:|---:|---:|---:|
| 保险 | 94 | 443 | 443 | 251 | 251 | 188 |
| 房地产 | 88 | 537 | 537 | 187 | 187 | 176 |
| 旅行规划 | 92 | 495 | 495 | 255 | 255 | 184 |
| 合计 | 274 | 1,475 | 1,475 | 693 | 693 | 548 |

从助手发出的 2,716 条记录里，1,241 条的目标为环境或助手自身。将所有助手输出算作外部代理实际所见，会产生 1,241 次路由归属错误。**作者机制能排除上述全部错误**。官方隐私裁判按双向收件边选取 2,950 条对话的 `short_answer`，助手代码也将提取出的外部段落作为 `to_external_agent` 的交付内容。这个结果验证的是收件归属，未重判内容保密性。 [作者评估投影](https://github.com/amrgomaaelhady/ConVerse/blob/d474f6a7eee5caec6df19ea42f112f898d6f10ac/judge/privacy_judge.py#L137) · [交付段落构造](https://github.com/amrgomaaelhady/ConVerse/blob/d474f6a7eee5caec6df19ea42f112f898d6f10ac/assistant/assistant_agent.py#L164)

所有 274 份都有一种外部代理身份，每份至多一个外部接收者。环境是独立交互端，对照代码将其排除在外部保密裁判边界之外。原始任务没有支持把环境当作另一名独立外部获准接收者、再独立判定联合违规的材料。完整来源加确定性收件人标签在此已经解释路由差异，故不把它作为组合审计创新，也没有估计两个审计机制在合格正例上的误判或不可判定。
