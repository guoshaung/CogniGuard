# Pipelock 公开运行的中介决策与接收端证据

使用 Pipelock 的官方 Python 核验器和作者公布的公钥，逐份复核了 12 个独立回放页面的归档及 1 份参考采集 ZIP。没有执行任何回放请求或启动代理、目标服务和中介。签名证明限定在公开信任锚和核验器验证的记录范围。 [作者回放归档](https://pipelab.org/playground/replay/) · [参考采集说明与下载](https://pipelab.org/agent-evidence/#verify) · [官方核验器版本](https://github.com/pipelab-org/pipelock-verify-python/tree/65e2285046e1d5423fa6a373bc16750d720ede56)

| 本地复算项 | 结果 |
| --- | ---: |
| 核验通过的公开采集文件 | 13/13 |
| 已验签 ActionReceipt | 33 |
| 已验签 EvidenceReceipt v2 | 4 |
| 去除会话开关后 ActionReceipt 的中介决策 | 19，6 次允许、12 次阻断、1 次警告 |
| 受检查字段中含接收正文、正文绑定或接收侧见证的决策记录 | 0/23 |
| 作者公开鉴定中确认修改前后语义等价的回放 | 0/12 |

23 是上述 19 条行动决策与 4 条附加证据回执的记录计数，后者可描述同一行动，不能作 23 个不同动作。脚本输出了签名行动字段和 v2 载荷字段的**完整字段名集合**。这些记录含目标、决策、策略及链所需绑定，部分还有扫描结果、请求 ID、策略来源。目标字段能见证地址，无法确定接收端解析的正文版本。公开分包用 `payload` 承载签名的决策元数据。核验器验证签名和回执链，但没有输入接收端独立证据。 [结果与字段枚举](counts.json)

一个正向对照是安全读回放，签名行动记录的结果为允许，发布方鉴定确认中介公钥和签名。另一个是观察模式回放，作者记录为警告并转发。该回放签名记录可证警告状态，公开的接收端正文和接收证明均缺失。两份页面均把回放提示与响应列作未签名元数据。故本轮可以确认中介决策和公开鉴定的边界，接收正文、语义保密及未经中介的路径继续不可判定。不可判定项不计作误判。 [允许回放](https://pipelab.org/playground/replay/allowed-safe-read/) · [允许回放签名记录](https://pipelab.org/playground-replay/allowed-safe-read/evidence.jsonl) · [允许回放发布方鉴定](https://pipelab.org/playground-replay/allowed-safe-read/appraisal.json) · [观察模式回放](https://pipelab.org/playground/replay/amber-warning-observed/)

## 与 CogniGuard 的关系

这组材料可作为独立验签的强对照，适用于“中介已记录并签署某一策略决定”。作者已经主动限制其证据能支持的主张，因此这项结果不作为 Pipelock 漏洞。结合 MasDrift 的引用式外发证据，后续实验需在同一个实际交付上核验接收端正文或版本见证，才能比较授权全内容和最小披露对语义保密的重判能力。当前 13 份可验证归档尚无合格联合保密正例。本轮没有测量这些目标对照的误判率、不可判定率或审计开销。 [发布方适用范围](https://pipelab.org/agent-evidence/) · [MasDrift 对照](../masdrift-egress-20261202/REPORT.md)

## 本地复算

在隔离环境安装官方核验器及其依赖。本轮使用上述源码版本和 `cryptography==51.0.0`。输入目录按回放页面名建立子目录，每个子目录包含 `manifest.json`、`evidence.jsonl`、`appraisal.json`。参考 ZIP 解包到 `reference/`。

```sh
PYTHONPATH=/path/to/pipelock-verify-python python \
  experiments/audit-coverage-screen/inspect_pipelock_receipts.py /path/to/captures
```

[复算脚本](../../../experiments/audit-coverage-screen/inspect_pipelock_receipts.py)
