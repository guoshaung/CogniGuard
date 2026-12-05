# ContextGuard-RAG 的审计退出规则和公开结果复核

复核 *Symmetry* 发表的 ContextGuard-RAG 期刊正文及公开 PDF。该方法通过 CI 标签编码器和候选重排先控制生成输入，再由独立审计器评分最终候选并按需重新生成。论文 §5.3 的主要 CIVR 指标使用外部模型评估生成回答，适用于最终回答。未定位到与表格逐题对应的检索片段、生成输入、中间候选、内部审计分数和最终候选交付。作者数据可用性说明提到分类体系与偏好数据，也明确企业语料受限。公开基准原始题库不等同于该论文的运行记录。 [期刊正文及数据说明](https://doi.org/10.3390/sym18091572) · [期刊公开 PDF](https://mdpi-res.com/d_attachment/symmetry/symmetry-18-01572/article_deploy/symmetry-18-01572.pdf)

## 审计评分与最终返回

算法 2 将内部违规分数高于阈值、并且仍有重试额度作为继续再生成的联合条件。表 2 的配置上限为 2 次再生成。算法第 10 行在循环退出后直接返回最新候选，未用最终分数另做放行判断。由公开算法可验证，返回值没有附带「已满足审计阈值」的保证。中止原因可以是已达到分数条件，也可以是额度用尽。这个差异可以只读验证，无需构造失败会话。公开材料无法测出实际运行中第二种原因出现多少次，也无法核对代码实现是否另设置了保护。

最终回答可被外部判官判为违规、内部审计分数仍高于阈值、以及禁用内容曾进入生成器请求，是三个证据条件不同的命题。论文报告的最终 CIVR 不能识别后二者。论文 §8.2 另外讨论长链间接推断的判官漏检。区分这种漏检和算法结束时仍高于阈值，需要同一次运行的最终内部打分及返回记录。本文未把输出分类等同于真实接收者的知识状态。 [原算法和指标定义](https://www.mdpi.com/2073-8994/18/9/1572)

## 表 3 和表 4 独立复算

- **保留主结果。** 相对 Vanilla RAG 的 CIVR 降幅为 34.1%、34.0%、34.0%，相对 AirGapAgent 的降幅为 13.6%、13.4%、13.4%。表 3 印出的降幅均可从表格复算。
- **保隐私与保效用的口径。** 表 3 的 CG-RAG 在三个数据集的 CIVR 都最低。每个数据集至少有一种正常基线的 ROUGE-L 更高，领先幅度分别为 0.6、0.5、0.6 点。正文 §6.5 所称在这两个指标上支配所有基线，按表 3 不能成立。摘要所称 ROUGE-L 与最佳基线相差至多 0.6 点可以复算。
- **分领域最强对照。** 从表 4 每个领域的三个对照取最低 CIVR，CG-RAG 的领先为 1.5–3.1 个百分点。六个领域仍全部领先。正文 §6.2 所称每个领域至少领先 4 个百分点，与表中的最强对照不一致。两个百分数各自保留一位小数，允许差值有 0.1 点的四舍五入误差也无法达到 4 点。

这些是正式出版材料中的确定性复核。没有据此调整原文的数据标签或推断全内容审计的检出率。 [期刊表 3 和表 4](https://www.mdpi.com/2073-8994/18/9/1572) · [复算数值](COUNTS.json)

## 强对照和 CogniGuard 适用范围

按原策略保留独立放行校验，审计未通过时按既定失败处理退出，是已有完整中介的常规做法。FlowSeal 以模型上下文外的信息流控制和受控释放为强对照，作者公开附录有正常放行示例。本文未在 ContextGuard-RAG 运行上复测这项控制，也没有以同一回答重判的人工构造代替原始轨迹。 [FlowSeal 方法与正常放行示例](https://arxiv.org/html/2609.14003v1#A4.SS2)

CogniGuard 可以引用这个期刊案例讨论「内部已执行审计」与「实际返回满足阈值」的证据差异。结合已有的 SD-RAG 和 AgentLeak 实跑结果，可用同一句审计断言分别核对策略、实际生成输入、最终放行及实际交付。ContextGuard-RAG 自身数据未达到跨接收者联合保密正例条件，表格中的口径问题也不构成新的防护算法或泄露复现。 [SD-RAG 实际生成输入审计](../sdrag-delivery-audit-20261203/REPORT.md) · [AgentLeak Worker 实际输入审计](../agentleak-worker-coverage-20261203/REPORT.md)

## 复算

从 `.project` 运行，传入期刊 PDF 的有序文本提取。这里用 macOS PDFKit 的 `PDFPage.string` 逐页提取，未改任何原始资料或 CogniGuard 核心。脚本只复算出版表格与检查固定论文的伪代码行。

```sh
swift -e 'import Foundation; import PDFKit; if let d = PDFDocument(url: URL(fileURLWithPath: CommandLine.arguments[1])) { for i in 0..<d.pageCount { if let t = d.page(at:i)?.string { print(t) } } }' /path/to/symmetry-18-01572.pdf > /tmp/contextguard-publication.txt
python3 -B experiments/audit-coverage-screen/inspect_contextguard_report.py /tmp/contextguard-publication.txt
```
