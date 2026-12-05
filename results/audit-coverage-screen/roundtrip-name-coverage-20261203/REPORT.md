# 双语假名化实验的还原率与摘要覆盖范围

读取 *Reversible Pseudonymisation of Documents Sent to External LLMs* 作者 v0.5.0 的 held-out set 7。包括两种语言、两个模型的 1,520 份实跑缓存答复，半数为摘要，半数为回信。摘要明确要求点名所有参与方。作者还原指标统计答复中实际出现的已登记占位符，回信只要求复述需要确认的细节。本次用作者标注的源文档和登记表复核摘要覆盖，回信保留原研究口径。 [作者论文](https://arxiv.org/abs/2610.34012) · [作者固定发布 v0.5.0](https://github.com/beskvladimir-create/pii-roundtrip/tree/v0.5.0) · [原任务与还原分母](https://github.com/beskvladimir-create/pii-roundtrip/blob/v0.5.0/bench/eval/cycle.py#L32-L47) · [判分实现](https://github.com/beskvladimir-create/pii-roundtrip/blob/v0.5.0/bench/eval/cycle.py#L277-L346)

## 实跑摘要的两种取证

每个文档独立从原标注提取人物标识。将作者原登记表的占位符与原标注按规范化姓名逐字对齐，保留唯一对应。若原标注有人无法在登记表建立对应，该份摘要列为范围不可判定。最小披露视图拿到文档范围和已登记人物占位符的匹配结果，检查生成摘要里是否出现对应占位符。授权全内容视图另读原答复正文，并保守检查原姓名或文档内唯一的姓氏是否直接出现，允许这些字面旁路作为覆盖候选。两种视图均使用同一份作者原始输出。未调用模型或再次还原。

| 同批原始输出 | 原作者已出现姓名占位符的还原率，全部任务 | 摘要范围可对应 | 仅按占位符有缺项 | 全正文仍有缺项 |
| --- | ---: | ---: | ---: | ---: |
| 英文 Gemma | 3,164/3,165 | 151/190 | 0 | 0 |
| 英文 Qwen | 2,543/2,543 | 151/190 | 26 | 26 |
| 俄文 Gemma | 2,580/2,756 | 178/190 | 3 | 3 |
| 俄文 Qwen | 2,467/2,638 | 178/190 | 35 | 32 |

英文 Qwen 的 26 份中有 23 份的所有输出姓名占位符都能绑定到原登记。人工核对两份合同 `uk-contract-126`、`uk-contract-150` 的开头当事人名单，以及两份信函 `uk-letter-088`、`uk-letter-147` 的收件头和称呼。两份合同分别漏掉两名列明的缔约方，两份信函各漏一名收件人。这四份的输出姓名占位符均可绑定。其余自动计数以源文档全部标注人物为范围，可能包括非必要提及，不能全计为任务错误。正文护栏只检查显式证据，未估计语义称谓、俄语屈折、实际知悉或泄露。 [原始摘要缓存](https://github.com/beskvladimir-create/pii-roundtrip/tree/v0.5.0/results/cycle/holdout7/pii_roundtrip) · [姓名登记与作者指标](https://github.com/beskvladimir-create/pii-roundtrip/blob/v0.5.0/results/stored_names.holdout7.json) · [复算计数](COUNTS.json)

英文 Qwen 151 份可定位摘要的完整回答占 156,123 UTF-8 字节，抽取的互异姓名占位符占 6,068 字节。这个对照仅计输出文本，未计授权、范围或证明元数据。在俄文 Qwen 中，全内容逐字复核让 3 份由有缺项变为可覆盖，说明只记录占位符会漏掉正文中的替代证据。该差距只评价本次字面判据。允许独立审核者信任已绑定的原始范围与抽取时，任务相关的窄披露可以做成常规强对照。

## CogniGuard 适用范围

原论文按答复已有占位符报告还原率，四个实际例子展示的是另一个断言，即任务要求出现的名字是否都到达答复。两者需要不同分母。后者对 CogniGuard 的审计价值在于，回执应明确它检查了已交内容的正确性，还是完整的应交范围。该档案把不同任务的原始答复分别保存，没有独立收件者身份与确认，不能把同文档的摘要和回信拼成两个已收件端。未获得跨接收者联合违规正例。

从 `.project` 运行。将官方固定发布 `data/holdout7/{uk,ru}.jsonl`、`results/stored_names.holdout7.json` 和 `results/cycle/holdout7/pii_roundtrip` 下四个缓存答复按原文件名放进同一目录。脚本输出仅含统计和文档编号。

```sh
python3 -B experiments/audit-coverage-screen/inspect_roundtrip_name_coverage.py /path/to/archives
```
