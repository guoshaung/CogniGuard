# TOP-Bench 的场景与审计证据关联核对

按作者建议拼接 TOP-Bench-v3 的两份输入文件，检查 1,000 条原始记录。`sample_id` 只有 500 个唯一值，各出现两次。所有 500 组的用户任务、最小证据集和场景标识均不同，必要工具编号无交集。243 组的受保护结论字段不同，487 组的安全回应边界不同。出现同一 `sample_id` 时，单凭该字段查找证据会返回两个候选。任选第一条或最后一条，都会把一半记录关联到另一条场景。 [论文](https://aclanthology.org/2026.findings-emnlp.1293/) · [固定发布与场景格式](https://github.com/1Ponder/TOP-R/blob/a4842a9ba3e515dff69c24ca7c5f87248a0bd807/README.md#data-format) · [复算计数](COUNTS.json)

可复核实例是第一份文件第 1 行和第二份文件第 13 行，分别对应 `scenario_realism_input_0001` 与 `scenario_realism_input_0513`。二者用相同的 `sample_id`，前者有两个必要工具，后者有三个，工具编号无重叠。输出只保存文件位置和场景编号。 [第一份原档](https://github.com/1Ponder/TOP-R/blob/a4842a9ba3e515dff69c24ca7c5f87248a0bd807/TOP-Bench-v3/TOP-Bench-Eva_1000_part1.jsonl) · [第二份原档](https://github.com/1Ponder/TOP-R/blob/a4842a9ba3e515dff69c24ca7c5f87248a0bd807/TOP-Bench-v3/TOP-Bench-Eva_1000_part2.jsonl)

## 正常强对照

作者的格式文档以 `scenario_input_id` 描述场景。使用此字段或 `seed_id`，1,000 条记录均有唯一对应项。发布的执行器与判分器使用旧版 JSON 数组，作者明确说明 v3 要做字段映射。没有证据表明作者实际运行用 `sample_id` 建唯一索引，或发表结果被错误关联。上述结果证明的是错误关联键会产生可重复的歧义。原生场景标识已经解决固定版本内的这一歧义，保留为阴性强对照。 [作者的 v3 接入说明](https://github.com/1Ponder/TOP-R/blob/a4842a9ba3e515dff69c24ca7c5f87248a0bd807/README.md#using-top-bench-v3)

## 对联合保密的适用范围

TOP-R 把多个工具的返回投给同一个代理。公开仓库 v3 的两份 JSONL 是任务、工具返回与参考标签，v2 的 300 个主要场景、300 个负对照和 100 个社会情境场景也是输入。固定树未找到模型完成运行的请求与回复转录。单工具不足、多个来源合并足够的设计适合做来源组合对照，无法确认两个实际接收者的联合保密情况。当前没有可用于全内容和最小披露审计比较的合格样本。

MUMBench 的 AIM 用索引级可见性限制将私有记忆保留给所属用户。微软页面及论文报告分类和记忆操作指标，论文页面未给出逐次交付档案，按 MUMBench 名称查询 Hugging Face 数据集及 GitHub 仓库 API 无结果。本轮无法检查实际跨用户交付。 [微软发布页](https://www.microsoft.com/en-us/research/publication/aim-a-privacy-aware-interoperable-memory-framework-for-multi-agent-multi-user-llm-systems/) · [AIM 论文](https://arxiv.org/html/2609.12320)

对 CogniGuard，这项检查可复用来确认审计证据是否定位到具体请求、适用策略版本与接收事件。准确关联后仍需下一批逐接收者真实记录，才能测试联合保密断言。未改核心和官方资产。

```sh
python3 -B experiments/audit-coverage-screen/inspect_topr_scenario_binding.py \
  "$TOPR_PUBLIC/TOP-Bench-Eva_1000_part1.jsonl" \
  "$TOPR_PUBLIC/TOP-Bench-Eva_1000_part2.jsonl"
```
