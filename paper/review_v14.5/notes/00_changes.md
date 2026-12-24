# V14.4 至 V14.5 修改清单

底稿为 V14.4（提交 5215243）。本轮重写论证，不改实验数据、表格、图件、公式和定理。页数不变：中文 21，英文 24，补充材料 40。

## 论证结构

| 研究缺口 | 引言 | 方法 | 实验 |
|---|---|---|---|
| 单条授权不等于合并后安全 | 第 2 段 | 4.1 节 | 5.2 节 |
| 两类风险相互关联，拒绝与降级也是证据 | 第 3 段 | 4.2、4.3 节 | 5.4、5.6 节 |
| 检查不能补上从未生成的策略（核心） | 第 4、5 段 | 4.4 节 | 5.5 节 |
| 授权与交付是否一致 | 贡献三 | 4.5 节 | 第 6 章 |

## 修改位置

| 位置 | 修改 |
|---|---|
| 摘要 | 未改，与作者提供的中英文原文一致 |
| 引言 | 重写第 2 至 5 段；中文贡献点为作者 12 月 22 日原文，英文对应重写 |
| 相关工作 | 四小节均改为“已解决什么、尚余什么、本文有何区别”，英文减少约 200 词 |
| 4 节开头、4.4 节 | 说明各小节对应的问题；明确改变的是进入检查的策略集合，而不是检查本身 |
| 5 节开头、5.2、5.4、5.5、6 节开头 | 按问题组织；注明三种分离式对照是为比较而构造的 |
| Highlights | 第 4 条改为联合合成的收益 |
| 5.1 节、补充材料 S4.8 | 更正两个文本基准的来源说明 |

## 文献核实

| 文献 | 核实结果 | 论文中的处理 |
|---|---|---|
| Sum Leaks（arXiv:2509.14284） | 研究跨交互的组合泄露，原设定为单一攻击者 | 删去“分给多名用户”的说法，注明多接收者为本文改编 |
| Agent Mosaic（arXiv:2610.30418） | 度量由获准文档拼合出的结论，并报告拒绝仍会透露结论 | 作为缺口二的证据 |
| OCELOT（arXiv:2606.12341） | 为整条轨迹上的信念增益设预算，涵盖合谋接收方，在提议的变体中授权 | 补充准确描述，不再只写“账本中介” |
| Calmon 与 Fawaz（arXiv:1210.2123）、Salamatian 等（arXiv:1408.3698） | 已用凸优化设计随机化输出 | 写明优化输出概率本身不是本文首创 |
| Wang 等（arXiv:2405.13804） | 在一次数据发布中同时保护多个汇总统计量 | 新增引用 |

核实范围：前三项与末项查阅了原文，Salamatian 等只查阅摘要；其余沿用原有引用。两类保护相互影响“还很少得到考察”限定为本文检索的文献。

## 摘要备选开头（未写入论文）

中文，替换前两句：

> 多智能体服务中，即使每条答复都经过授权，接收者合并多轮答复后仍可能恢复组织内部规则，并推断他人未公开的评价，拒绝与降级同样提供证据。最终检查只能否决不安全的策略；分别生成知识保护与隐私保护策略再选择或混合，可能遗漏同时满足两类约束的有效策略。CogniGuard 直接在两类约束共同确定的可行域中，联合求解不同可能状态下的输出概率，并认证接收者最终可见的输出。

英文，替换前三句：

> In multi-agent services, recipients who pool individually authorised replies can reconstruct an organisation's decision rules and infer how those rules apply to another individual; refusals and partial answers are evidence too. A final check can only reject unsafe policies, so generating knowledge and privacy policies separately and then selecting or mixing them may miss useful policies that satisfy both constraints. CogniGuard solves jointly for the output probabilities across possible states within the region both constraints define, then certifies the outputs that recipients can observe.
