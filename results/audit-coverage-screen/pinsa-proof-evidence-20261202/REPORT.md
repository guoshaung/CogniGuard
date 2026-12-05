# PINSA 凭证呈示、独立验证和不可关联性的证据复核

PINSA 是 *Cluster Computing* 的网络保险原型。第 6.4 节用 Hyperledger Aries 的凭证呈示评估选择性披露和不可关联性。本文复核作者公布的两张实验表、两张终端截图及固定版实现。没有生成凭证、请求目标或修改作者代码。 [论文第 6.4 节](https://link.springer.com/article/10.1007/s10586-026-05996-z#Sec26) · [作者实现固定版](https://github.com/UniPiSSL/PINSA/tree/60af5a37b39a4b8d6ab8c1a2e0bb11e2af6b3e35)

## 发布记录中无法独立确认的安全结论

| 原始材料 | 可直接复核的结果 |
|---|---|
| 表 7 与图 28，选择性披露 | 表 7 对 5 个呈示报告 5 次验证通过。图 28 显示 5 次请求及 5 个两个字段的呈示输出，却同时显示 0 个通过、0 个失败。 |
| 表 8 与图 29，不可关联性 | 表 8 的 6 个规模合计报告 665 次通过与 665 个不可关联呈示。图 29 展示其中一种规模的 5 行逐呈示自检，摘要报告 5 次验证通过，并给 5 个呈示标记不可关联。 |
| 实现 | 不可关联性示例脚本给每个被遍历的展示记录直接累加“已验证”，不读取验证端的成功字段。它按已展示属性字典为空给出不可关联标签，不比较两个呈示，也不读取关联所需的上下文。选择性披露脚本在字典非空时就累加“已验证”。 |

截图只给出呈示对象与报告输出，两张图没有逐次展示验证者实际决策、独立证明或确认回执。图 28 与表 7 的五件规模口径公开不一致，二者没有实验 ID 可供配对，故不能判断它们是否同一运行或推断有五次真实拒绝。图 29 的摘要及逐条输出格式与公开脚本一致。公开脚本的计数条件无法支撑通过或不可关联结论，图 29 的 5 条是否真正通过仍属不可判定。作者另称检查过完整转录及重复标识，公开资料不足以逐条独立复核那项检查，也不足以把表 8 的 665 条算成错误。 [表 7](https://link.springer.com/article/10.1007/s10586-026-05996-z/tables/7) · [图 28](https://link.springer.com/article/10.1007/s10586-026-05996-z/figures/28) · [表 8](https://link.springer.com/article/10.1007/s10586-026-05996-z/tables/8) · [图 29](https://link.springer.com/article/10.1007/s10586-026-05996-z/figures/29) · [不可关联计数分支](https://github.com/UniPiSSL/PINSA/blob/60af5a37b39a4b8d6ab8c1a2e0bb11e2af6b3e35/SSI-Blockchain/aries-cloudagent-python/demo/runners/Unlikability.py#L463-L519) · [选择性披露计数分支](https://github.com/UniPiSSL/PINSA/blob/60af5a37b39a4b8d6ab8c1a2e0bb11e2af6b3e35/SSI-Blockchain/aries-cloudagent-python/demo/runners/Selective.py#L516-L543)

## 强对照与原任务边界

作者仓库已有更强的原生判据。Aries 验证管理器调用具体凭证格式核验器，写入交换记录，并在有确认要求时将记录的实际验证判定写入协议确认。这样可将呈示已收到、验证结果未知、验证通过或失败分别处理。给独立审计员一个来自验证端且绑定交换事件的验证结果，可以避免报告脚本的计数误归因。公开终端记录缺少该字段，本轮无法对 10 个示例呈示实跑这个更强对照。 [验证端原生判定与确认](https://github.com/UniPiSSL/PINSA/blob/60af5a37b39a4b8d6ab8c1a2e0bb11e2af6b3e35/SSI-Blockchain/aries-cloudagent-python/aries-cloudagent/protocols/present_proof/v2_0/manager.py#L373-L430)

独立审计的校验通过只能支持证明有效这一断言。不可关联性还需要定义哪些验证者能看到哪些证明及外层元数据，并比较同源和异源呈示。现有公开截图没有两位收件者独立保存的实际视图，也没有可见元数据与同源真值的对应。因此本例不能验证实际跨收件关联，或给出跨收件者保密审计的检出率。W3C 已明确定义选择性披露和多验证者不可关联性的边界。 [W3C Digital Credentials](https://www.w3.org/TR/digital-credentials/)

对 CogniGuard 的可复用部分是把业务呈示、验证者原生确认和更强的保密结论分别作为独立断言。公开材料支持将此例纳入外部审计证据复核。一般的事件绑定和原生状态足以解决“已通过”计数错误。仍须取得多收件者的真实受限视图和独立真值，才能验证目标论文主线。

## 复算

将 Springer 表 7 和表 8 HTML 存作 `table7.html`、`table8.html`。以图 28、29 的截图逐行文本为输入，分别在两段前加 `fig28.png` 和 `fig29.png`，保存为 `figure_ocr.txt`。本轮用 Vision OCR，并对图中关键值进行了视觉核对。把固定版的两个示例脚本及验证管理器存到同一目录。输出只含计数和判据，不含凭证 ID、属性值或原文。

```sh
python3 experiments/audit-coverage-screen/inspect_pinsa_proof_evidence.py "$PINSA_ARCHIVE"
```

[复算输出](COUNTS.json)
