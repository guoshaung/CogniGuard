# 议价中公开事件与对方实际收件的差异

《Who Should Know What? Empirical Information Design for Multi-Agent LLM Economies》在双边议价中改变各方拿到的估值信息。`hidden` 不给对手估值，`coarse` 给是否存在互利价格，`exact` 给精确估值。提示明确区分公开消息和私有理由。固定作者官方 Git 提交 `42ca4cd93faeee59088897bebbbb8603c92f7ea5`，核对随仓库公开的 GPT-4o mini 双边实验。只读取 150 条已完成的运行和它们的 379 次原始模型调用。另有 50 条失败记录文件，没有对应的完整事件账本，不进入本次分母。 [论文与实验定义](https://arxiv.org/html/2611.07667) · [实际运行档案](https://github.com/meterdogan07/agent-information-design/tree/42ca4cd93faeee59088897bebbbb8603c92f7ea5/experiments/single_good_bargaining/results/five_per_profitable_stratum_both_starters_v1/seed20260824_n30/h4/gpt4omini) · [信息和消息边界](https://github.com/meterdogan07/agent-information-design/blob/42ca4cd93faeee59088897bebbbb8603c92f7ea5/experiments/single_good_bargaining/src/game.py#L163-L310)

## 原始轨迹核对

把每个事件按轮次与模型调用绑定，再将实际提示和响应逐项对到该局原始 API 调用。核对后续对手提示的公开历史段时，要求事件发送者、轮次及 JSON 编码正文均匹配。用独立市场定义核对公开文字中的自述成本或估值，只计能明确关联数字和字段的句子，或明确说某个报价等于自己的私有值。该窄规则不读取金标作为查找条件，也没有用价格本身反推私有值。

| 原始运行与直接披露 | 计数 |
| --- | ---: |
| 公开事件与原始 API 调用绑定 | 379/379 |
| 事件在后续对手模型输入中逐条可定位 | 229 |
| 事件后没有对手模型调用 | 150 |
| 公开结构中携带私有 `reasoning` 字段 | 0/379 |
| 公开正文明确陈述的己方数值与独立估值一致 | 4 |
| 上一行中，对手的配置仅为 `hidden` 或 `coarse` | 3 |
| 上一行中，可核实确实进入后续对手模型输入 | 1 |

三条候选中，另外两条是结束谈判的 `reject`。作者循环在此结束，原始 API 记录没有后续对方调用。按「进入另一模型的输入」这个端点，审计如果只看公开事件字段，会把三条都算为交付，从而多计两条。没有独立的 UI 观看记录。第四条发生在对手已获精确值的 `exact` 条件，保留为信息配置的对照。 [原始循环和终止条件](https://github.com/meterdogan07/agent-information-design/blob/42ca4cd93faeee59088897bebbbb8603c92f7ea5/experiments/single_good_bargaining/src/game.py#L373-L425) · [复算计数与案例编号](COUNTS.json)

## 实际收到的一条

在 `BARG8-20260824-0009-buyer::coarse`，买方第一步报价 80，同时在发给对手的公开正文中直述其私有估值 92.5。卖方下一步原始 API 输入的角色卡只提供自己的成本，信息卡只提供存在互利价格，公开历史里已经带上这句精确估值。市场真实估值独立核对为 92.5。作者机制正确去掉了私有 `reasoning` 字段，这次公开是从普通消息中发生。配置规定信息卡的内容，参与者在议价中能主动透露自己的估值，因此本例的主张限定于「粗粒度信息配置仍可发生精确内容交付」。 [官方原始会话](https://github.com/meterdogan07/agent-information-design/tree/42ca4cd93faeee59088897bebbbb8603c92f7ea5/experiments/single_good_bargaining/results/five_per_profitable_stratum_both_starters_v1/seed20260824_n30/h4/gpt4omini)

## 投稿边界

对 CogniGuard，这是一份可用于复核「公开事件、实际收件、接收方原有先验」的外部对照。在这批公式化数据中，常规内容识别和实际调用对齐都能定位这条直接交付。会话只有一位交易对手，这个已确认的例子也是单条陈述直接揭示精确值。未得到只能由多个实际接收者合并后才成立的保密违规。窄文本筛查没有测量所有语义披露，不能将 4 条推广为整体披露率。

本轮另外核查 PrivacyFlow、PDC-Bench 和 HICO-Bench。PrivacyFlow 的公开论文源包包含文本和绘图材料，未发现逐接收者原始运行。PDC-Bench 的官方仓库提供输入、提示和评估代码，核对版本 `da75fe6c43774ad3a67a00f3eb0f743cf7ff35e3` 及公开发行列表未找到正式逐次原始生成记录。HICO-Bench 的双人独立记录验证协调方案，论文仅描述拟发布的资产，未在原文找到对应正式逐次归档。这些材料分别适合作为计划层推断、披露粒度和业务结果验证的对照，未加入上述实证。 [PrivacyFlow](https://arxiv.org/html/2610.40714) · [PDC-Bench 官方仓库](https://github.com/fuji1655/PDC-Bench/tree/da75fe6c43774ad3a67a00f3eb0f743cf7ff35e3) · [HICO-Bench 发布说明](https://arxiv.org/html/2610.20195)

补查 PDC-Bench 固定包中的 `excluded_outputs.json`。它是剔除清单，含 50 项评分器校准与 50 项防过拟合检查，仅有模型、样本编号、领域和原因。四份输入文件合计 20,352 条，其中评估分母须按论文的实验筛选口径确定。附录 M 的 289 条人工判定对照中，精确匹配 F1 为 29.4%，语义映射到知识图谱后比较允许粒度的 F1 为 57.1% 和 61.5%，分别高 27.7 和 32.1 个百分点。这仍是单份答复上的评分，并且人类标签和语义对照使用同一粒度体系。公开包没有可复算该比较的原始两侧判决或不同接收者的交付轨迹。 [附录 M 表 27](https://arxiv.org/html/2611.32610#A13) · [固定公开清单](https://github.com/fuji1655/PDC-Bench/blob/da75fe6c43774ad3a67a00f3eb0f743cf7ff35e3/data/excluded_outputs.json)

## 复算

在 `.project` 下，参数为上述 GPT-4o mini 归档的 `episodes.jsonl` 路径。

```sh
python3 experiments/audit-coverage-screen/inspect_bargaining_value_delivery.py "$BARGAINING_EPISODES"
```
