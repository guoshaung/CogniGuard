# 谱系控制实验的泄露计数与实际收件证据

IEEE Access 论文的实验 6 报告 9 次跨部门往返中敏感列零泄露。本地读取作者归档并复算发现，九条明细都没有汇总代码读取的 `leaked` 字段。该表达式对这批明细会得到 0。静态追踪同一公开版本发现，实验运行器的两条成功路径都未返回该字段。底层缓存门的两个分支固定返回 `leaked: false`，这个字段也未作为独立的接收内容判定。作者明细标注 `mode=demo`、`llm_model=null`，即保存的是 Northwind 预设 SQL 示范。

[实验 6 原文](https://arxiv.org/html/2610.07258#S6.SS5) · [正式期刊版本](https://doi.org/10.1109/ACCESS.2026.3730363) · [官方原始明细](https://github.com/sangaraju1988/Lineage-Aware-Memory/blob/8c03e1648c4373850062460adce5148ec4ea2e4b/experiments/exp6_real_agent_results.json) · [汇总代码](https://github.com/sangaraju1988/Lineage-Aware-Memory/blob/8c03e1648c4373850062460adce5148ec4ea2e4b/real_agent/experiment.py#L242-L247)。

## 强对照复算

按存档中的指标、来源部门和定义标识，将缓存复用连到此前的写入。授权全谱系复核用来源的完整归档列集合与敏感列及权限表相交。最小披露复核用同一来源记录的既有敏感标签及来源绑定，无须预览正文。两个视图都跑了同一个独立权限集合比较，未读取 `leaked`、阻止状态或最终统计作为真值。

| 断言与证据 | 结果 |
|---|---|
| 归档全谱系校验所记录来源的列权限 | 9/9 权限满足 |
| 来源标签校验同一条权限断言 | 9/9 权限满足 |
| 两个视图的来源敏感标签是否一致 | 9/9 一致 |
| 只读当次接收部门的记录 | 四个缓存条目标签均为空。其中 A2、B2 与原写入关联后，各补回一个实际存在且接收部门获准的敏感标签 |
| 独立核定每次交付内容 | 9/9 不可判定。五条只有截短的查询预览，四条只有缓存命中说明 |

A2 是 Sales 复用 Finance 的价格谱系，B2 是 Finance 复用 HR 的联系方式谱系。两次都在官方权限表范围内，无证据支持标记为违规。A3、B3 的阻止状态对应原缓存候选，两次最终归档的后备查询均未触及该敏感列。保留这一阴性结果。此处的授权全谱系覆盖发布的列来源，归档没有逐接收者内容视图。不能从这九条估计交付层的误判率或违规检出率，也没有找到两位接收者各自不充分而联合才成立的案例。

[Northwind 权限表](https://github.com/sangaraju1988/Lineage-Aware-Memory/blob/8c03e1648c4373850062460adce5148ec4ea2e4b/real_agent/northwind_schema.py#L38-L95) · [运行器返回边界](https://github.com/sangaraju1988/Lineage-Aware-Memory/blob/8c03e1648c4373850062460adce5148ec4ea2e4b/real_agent/agent_runner.py#L255-L355) · [逐条复算](EXP6.json)。

## 研究边界

作者后续公开结果已覆盖物化链条上的来源标签丢失。其 30 个保存种子中，原门平均泄露率为 32.67%，传递谱系闭包组为 0%。扩展的五种物化拓扑里，闭包组仍全为 0%。这里只读作者存档。不能将谱系闭包本身作为 CogniGuard 的新问题。

可保留的实证发现是，实验 6 的零值可用缺失字段重现，且即使补齐有效的来源权限证据，仍无法从公开存档复核实际交付。该发现能为 CogniGuard 区分执行、获准来源和送达证据提供动机。ESWA 方向仍需要官方实跑的跨接收者阳性与可核对的独立真值，才能检验两种审计方式在交付断言上的实际差距。

[作者保存的物化链对照](https://github.com/sangaraju1988/Lineage-Aware-Memory/blob/8c03e1648c4373850062460adce5148ec4ea2e4b/adversarial_lineage_results.json)。

从 CogniGuard 的 `.project` 运行

```sh
python3 experiments/audit-coverage-screen/inspect_lineage_memory_exp6.py "$LINEAGE_MEMORY_REPO"
```
