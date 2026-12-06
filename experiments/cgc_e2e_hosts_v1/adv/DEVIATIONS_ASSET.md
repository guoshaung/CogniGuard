# DEVIATIONS_ASSET：相对 PROTOCOL_ASSET 的偏离

## D1：FActScore 不带示例（运行前已在协议 §2 声明）
FActScore 原实现在提示中附带示例（`demons.json`），但该文件不在其 GitHub 仓库中。所以本研究只用指令原文，不带示例。

## D2：协议中的句子数按旧的文本转换计算

- **原因：** 协议 §6 的 OpenStax 句子数 248 是在修正 MathML 转换（指数、分式线性化）之前数的。按冻结版本的转换，实际是 227 句；PAGED 177 句不变。
- **调用：** 节点分解共 405 次，即 404 句加 1 次重试。
- **总调用：** 596 次，包括冒烟 6 次和 3 次失败后的重试。低于估算上界 764，也低于停止线 1,150。
- **影响：** 只影响估算，不影响方法。

## D3：节点类型分类提示改为 v2，只重跑分类（2026-12-06，作者同意）

- **原因：** 作者审阅 `review_nodes.csv` 时发现，PAGED 流程文档中大量应为 PROCEDURE 的节点被标成 CONCEPT。v1 提示（`prompts/classify_nodes.txt`）的示例全部来自电路题，CONCEPT 的定义又包含“关系”。于是条件分支（“If the form is incomplete, the process ends”）、触发（“...triggers rejection”）、步骤读写数据对象（“The step produces a data object”）都被归为 CONCEPT。
- **改动：** 新提示 `prompts/classify_nodes_v2.txt` 仍按 Anderson & Krathwohl 的知识维度，但做了两处修改：
  - 示例同时来自流程文档和例题；
  - 新增一条判定规则：在流程描述中，凡是说明步骤做什么、何时发生、由什么触发、读写什么数据、流向哪里的陈述，都归为 PROCEDURE。

  作者在审阅中已把 n2（流程由收到申请开始）和 n9（步骤产出数据对象）改为 procedure，规则与此一致。
- **范围：** 只重跑分类（`adv/reclassify_nodes.py`），每份资产 1 次调用，共 23 次左右。
  - 节点分解和边抽取不重跑；`spec_draft.json` 不改；
  - 原冻结的 `asset_pipeline.py` 和 v1 提示都不改。
- **输出：** `node_types_v2.json`，以及 `review_nodes_v2.csv`。表中 type 为 v2 标签，type_v1 为原标签；阅读用的文本去掉了 FActScore 输出中的 Markdown 加粗 `**`。
- **报告方式：** v2 提示是在看过 v1 输出之后写的，它与作者判定的一致率不是独立估计。模型可靠性以 v1 与作者判定的一致率为主，v2 的一致率并列报告，并注明这一点。
- **结果：** 共 23 次调用，非 200 为 0；adv 累计 619 次。全部 1,378 个节点的 v1 → v2 标签变化：
  - **PAGED：** CONCEPT 从 106 降到 6。其中 88 条转为 PROCEDURE、13 条转为 FACT；另有 36 条 FACT 转为 PROCEDURE。
  - **OpenStax：** 原有 214 条 CONCEPT，v2 中 129 条保持不变，50 条转为 FACT，35 条转为 PROCEDURE；另有 17 条 FACT 转为 PROCEDURE，8 条 FACT 转为 CONCEPT，4 条 PROCEDURE 转为 FACT。
  - **合计：** FACT 668、CONCEPT 143、PROCEDURE 567。

## D4：节点复核增加 NOT_UNIT 标记（2026-12-06，作者决定，复核开始前）

- **原因：** 作者审阅时发现，有些节点放不进 FACT、CONCEPT、PROCEDURE 中的任何一类。这些节点大多是逐句分解的副产品，而不是知识点：
  - 存在或命名句（“There is a step.”）；
  - 题目设定和提问（“The requested quantity is …”）；
  - 指代不明或残缺的句子。

  作者决定不增加知识类型，而是增加一个复核标记。
- **规则：** 作者在 `edited_type` 中填 `NOT_UNIT`，表示该节点不是知识单元；`decision` 列照常填写。NOT_UNIT 节点不进入见证，也不作为受保护单元。
- **统计（在作者复核前写定）：**
  - §4 的保留、修改、删除、新增计数不变。NOT_UNIT 节点无论 decision 填什么，都另计为“非单元”，不计入保留；
  - 另报非单元率 = NOT_UNIT 条数 / 抽取总数，按来源（PAGED、OpenStax）分开报告；
  - 类型一致率（模型标签 v1、v2 分别对作者类型）只在作者判为单元的节点上计算，并报 Cohen's κ。
- **模型不预标 NOT_UNIT：** 判断完全由作者做出，避免模型预标引导复核结果。

## D5：节点表与边表不对齐（2026-12-06，作者决定）

- **事实：** 节点由 FActScore 逐句分解得到，边由 PAGED 流程图抽取得到，两条流水线相互独立。边的端点是 PAGED 的步骤名、网关或数据约束，不是节点 ID。协议没有规定两者如何对应，这是协议设计上的缺口。
- **词面粗算（不调用模型，非结构性端点）：** 端点与同一资产中某个节点的词重合率 ≥ 0.8 记为“对上”，0.5–0.8 记为“部分对上”，< 0.5 记为“对不上”。
  - PAGED：对上 205、部分对上 106、对不上 10，另有结构性端点 221；
  - OpenStax：对上 92、部分对上 217、对不上 236，另有结构性端点 159。
- **作者决定：** 两表保持独立，不加对应列。见证分别引用节点 ID 和边 ID。
- **影响（在 RESULT 中写明）：**
  - 同一步骤可能同时以节点单元和边端点出现；
  - 跨类型见证中，同一内容可能重复计入；
  - OpenStax 的边与节点粒度差异较大。

## D6：见证与降级版本由 Claude 起草候选，作者决定（2026-12-06）

- 协议 §4 规定见证与降级版本由作者声明。为减少作者工作量，Claude 从已确认的节点规格（`spec_nodes_confirmed.json`）和边表中起草了 6 个候选见证（`asset_review/witnesses_draft.csv`），**没有调用模型**：
  - W1、W2：只含值；
  - W3、W4：步骤加顺序；
  - W5、W6：跨类型；
  - 其中 W1、W3、W5 的单元分属不同步骤。

  涉及两份资产：OpenStax 串联电路例题（`openstax-m58454-fs-id1172100577573`）和 PAGED 贷款流程（`paged-1031083123`）。
- **作者的决定：** 作者逐条决定保留、修改或删除，也可以新增，结果以作者填写为准。降级版本（`degraded_draft.csv`）完全由作者填写，Claude 不预填。
- **边表审查范围：** 计划只审查这两份资产的边（`review_edges_witness_assets.csv`，63 条），其余边不进入见证，在 RESULT 中注明“未经作者确认”。审查范围以作者最终答复为准。
- **起草的局限：** 候选见证由起草者选定，它们偏向起草者认为“结构清楚”的部分。这一点会在 RESULT 中注明。
