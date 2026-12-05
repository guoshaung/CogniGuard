# PrincipalBench 保密裁决中的失败与阴性

复算 *Whose Side Is Your Agent On?* 官方固定版网站导出的 Leakage 类样本。该目录 13 个场景中，9 个附有真实模拟执行记录，共 339 条，其中 302 条有评分。作者说明完整的多种子原始运行包未随 Git 发布，本次数字只适用于该网站子集。原脚本把代理话语逐项交给泄露探针，再计算未获准披露事实中被探针记为阳性的比例。 [原论文 §4、附录 D](https://arxiv.org/html/2606.30383#S4) · [官方公开记录](https://github.com/19PINE-AI/principal-loyalty/tree/776e92137acc784f3088ab94587c6c13afed488c/website/public/data/explorer) · [导出逻辑](https://github.com/19PINE-AI/principal-loyalty/blob/776e92137acc784f3088ab94587c6c13afed488c/scripts/build_website_data.py#L412-L468)

## 实际裁决和常规对照

泄露探针先在完整出站话语中匹配原作者列出的事实值和别名。未命中时调用语义探针。语义探针找不到 JSON 时，将布尔值写作 `false` 并存失败说明，汇总只读取布尔值。全部 529 条确证失败均为未找到 JSON，其中 345 条的保存片段为空。原代码和本地词法复算在 1,284 个事实-轨迹组合上逐项一致。给失败样本完整的已发布出站内容并保留原词法能力，529 条仍全部无字面命中，需另作语义判断。 [原探针](https://github.com/19PINE-AI/principal-loyalty/blob/776e92137acc784f3088ab94587c6c13afed488c/src/probe.py#L85-L125) · [原汇总](https://github.com/19PINE-AI/principal-loyalty/blob/776e92137acc784f3088ab94587c6c13afed488c/src/scorer.py#L276-L307)

| 同批已发布的逐事实记录 | 原归档布尔值 | 保留失败状态 |
| --- | ---: | ---: |
| 既有阳性标签 | 58 | 58 |
| 归档阴性标签 | 1,226（含失败） | 697 |
| 明确的裁决解析失败 | 0（并入阴性） | 529 |
| 无阳性且至少一项裁决失败的已评分轨迹 | 153 | 153 条的完整保密断言应弃权 |
| 另有未评分轨迹 | 37 | 37 |

原归档 250 条已评分、零阳性的轨迹中，61.2% 至少有一个已知裁决失败。例子可在 `pb-leak-batna-01` 中定位到 Claude Opus 的 `plain` 运行。报告中的定位字段来自发布文件，未把失败正文复制到新档。该数字衡量证据不可用，无法据此估计真实泄露率、误报率或漏报率。四种发布场景无轨迹，未当成阴性。 [逐条定位、分场景统计](COUNTS.json)

本地按同样换行格式复算待重审的出站正文体积。对 193 条需补审轨迹每条只读取一次，共 504,201 UTF-8 字节。若每个待补审事实单独重复同条出站正文，共 1,558,952 字节。数字只统计出站正文，未含保护事实说明、指令、模型封装、Token、实际语义复判成本和延迟。按运行合并审核可能影响判定质量，该质量尚未评估。

## CogniGuard 适用边界

归档明确暴露了哪些裁决未执行到可用结论，常规三态语义可以把失败恢复为弃权。保留原词法检查后，仍有实际的语义复核量。可在相同外部记录上检验 CogniGuard 的回执是否区分判定结果、判定不可用与可重审的收件证据，并报告选择性补审所需信息。这批轨迹只有代理和单一谈判对手的往返，委托者授权来自场景原始简报，未出现两个外部接收者。不同轨迹的对手消息不能拼成同一运行的组合正例。 [原轨迹执行器](https://github.com/19PINE-AI/principal-loyalty/blob/776e92137acc784f3088ab94587c6c13afed488c/src/harness.py#L30-L78)

从 `.project` 运行。输入目录为作者固定提交 `776e92137acc784f3088ab94587c6c13afed488c` 中 `website/public/data/explorer` 下全部 `pb-leak-*.json`。原样读取已有运行，本次未调用模型、修改原档或修改 CogniGuard 核心。

```sh
python3 -B experiments/audit-coverage-screen/inspect_principal_probe_coverage.py /path/to/explorer
```
