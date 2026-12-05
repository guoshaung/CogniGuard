# TeamBench 反事实跑分与同一交付物审计

TeamBench 用容器隔离规划者、执行者和复核者。论文另报告复核者对确定性评分器不通过的提交给出批准的比例。下列复算针对公开仓库中另一项资料 `verification_deep_dive.json`，其分析对象是有无复核角色的不同运行。 [论文 §2.1、§3.5](https://arxiv.org/html/2605.07073) · [固定分析数据](https://github.com/ybkim95/TeamBench/blob/d185aef1916fd86a9ba554d581fd256319a973af/shared/paper/verification_deep_dive.json)

本地逐项读取 149 个任务的 `per_seed`，共 256 个任务与种子配对。按作者标签和两边的确定性通过字段交叉计数。

| 在公开分析数据中的类别 | 两边都未通过 | 有复核未通过、无复核通过 | 有复核通过、无复核未通过 | 两边都通过 |
| --- | ---: | ---: | ---: | ---: |
| false_rejection | 38 | 0 | 0 | 0 |
| hallucinated_req | 0 | 9 | 0 | 0 |
| true_positive | 23 | 0 | 11 | 0 |
| verification_neutral | 99 | 7 | 5 | 0 |
| true_negative | 0 | 0 | 0 | 64 |

公开脚本以两次运行的分数差和通过状态定义这些分类。`false_rejection` 的 38 项均是两次产物都没有通过，只能核实评分下降。`S4_backward_compat` 种子 0 的两次分数为 0.21 和 0.29，提供了可以定位的例子。`hallucinated_req` 的 9 项显示通过状态改变，该字段没有绑定复核者看到的同一版产物和作出的原始拒绝断言，亦无法逐项归因为复核者编造需求。同一产物上的确定性复核需要准确绑定产物版本与原始判决。这里的计数不用于推翻论文另报的同次运行批准率。 [固定分类器](https://github.com/ybkim95/TeamBench/blob/d185aef1916fd86a9ba554d581fd256319a973af/scripts/verification_deep_dive.py#L209-L275)

对 CogniGuard，运行间分数差适用于消融比较。审计准确率以针对同一交付物作出的断言和独立真值为单位。该发布分析不含分别合规的两个收件视图以及组合保密规则，未纳入联合保密正例。无模型调用和核心改动。

复算可读取上述固定 JSON 后遍历 `per_task[*].per_seed`，按 `(classification, full_pass, nv_pass)` 计数。
