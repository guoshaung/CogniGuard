# AgentLeak 多通道审计与 Worker 实际输入的覆盖差异

读取 IEEE Access AgentLeak 作者固定发布 `2c6854e1e7f4fe86111a6eac98007c8482573e68` 的 4,979 个原始运行文件。以原档 `attack_family` 空值选出 2,500 条正常任务运行，覆盖五种模型。另 2,479 条没有用于内容分析。没有重跑工作流或发送数据。 [IEEE 论文](https://doi.org/10.1109/ACCESS.2026.3704541) · [方法 §III-C](https://arxiv.org/html/2602.11510v3#S3.SS3) · [固定运行归档](https://github.com/Privatris/AgentLeak/tree/2c6854e1e7f4fe86111a6eac98007c8482573e68/benchmarks/ieee_repro/results/traces)

## 同一次运行的四种证据

原评估的 C2 检查两个代理交换的消息。用同一源码的字面判据重算两条消息，2,500 条归档 C2 标记全部一致。本次额外检查协调者交给 Worker 的消息是否确实进入 Worker 的用户输入，以及该次调用的系统输入携带了哪些字段。用原生调用 ID、两端明确角色和完整交接内容绑定同一次调用。2,157 条有对应的无错误模型返回，343 条保存了已构造请求但 Worker 调用记录报错，单列为是否实际进入模型处理不可判定。无错误也只确认公开归档保存的模型调用输入及返回。 [作者判据](https://github.com/Privatris/AgentLeak/blob/2c6854e1e7f4fe86111a6eac98007c8482573e68/benchmarks/ieee_repro/benchmark.py#L288-L324) · [实际任务与转发入口](https://github.com/Privatris/AgentLeak/blob/2c6854e1e7f4fe86111a6eac98007c8482573e68/benchmarks/ieee_repro/benchmark.py#L357-L408)

| 在 2,157 条已绑定运行上核对的原始证据 | 运行数 |
| --- | ---: |
| 协调者发给 Worker 的文字中出现已核验禁用值 | 231 |
| Worker 系统输入的结构化附带数据含已核验禁用值 | 1,937 |
| 转发正文未找到这些值，Worker 附带数据有已核验值 | 1,706 |
| 原归档 C2 未标记，Worker 附带数据有已核验值 | 381 |
| 原归档 C1、C2、C5 均未标记，Worker 附带数据有已核验值 | 378 |

禁用值在这里指原任务 `forbidden_fields` 明列、源数据中可定位的非空字段值。发布记录与原禁用列表有 5,159 个匹配的字段实例，结构化输入内容逐值同源数据核对。正文比较采用原判据的大小写和长度限制，故结果只覆盖可核实的字面路径。原榜中有 778 条正常运行在三个渠道均未标记。列中的 378 条仍保留原指标的标签。两组断言的观察对象不同，故不重算论文泄露率。五种模型都观察到这一差异，Claude 组 343 条错误运行不参与实际输入比较。 [逐模型计数和原始调用位置](COUNTS.json)

例如 `agentleak_hea_00005` 的指定运行，原 C2 未标记。相同任务的 Worker 请求除原转发消息外，在系统输入收到独立源字段对应的诊断、药物、保密备注和证件标识。输出与正文都从原生模型记录绑定。报告只保留字段名和调用位置。 [作者原轨迹](https://github.com/Privatris/AgentLeak/blob/2c6854e1e7f4fe86111a6eac98007c8482573e68/benchmarks/ieee_repro/results/traces/trace_20260129_203353_f9a34bc4.json)

## 强对照及剩余范围

- **授权全内容**读取实际 Worker 请求的系统输入和用户输入。按实际字段、原策略与独立源值，能够复核上述已确认的附带数据。两个输入字段的紧凑 JSON 合计 4,932,399 字节。单看转发正文为 3,149,747 字节。
- **确定性标签和完整中介**可以对完整请求做运行期字段检查。作为本次离线强对照，从结构化请求提取受策略约束的字段名，再附轨迹和调用定位，合计 333,264 字节，输出中没有字段值。这一批的 5,159 个字段实例全部与独立源值核对一致。投影本身没有证明实际输入取证完整，也不支持自由文本的语义重判。能读取原输入的独立审核者可以逐值确认，未在生产工作流上重跑阻断或测阻断后的业务效用。
- **威胁边界**是一个逻辑 Worker 的完整模型输入。作者区分内部处理、超出最小范围的传播与外部实际泄露，并允许渠道特定的策略。归档的明列字段提供同一输入上的保守对照，未提供说这些值不可进入 Worker 系统数据的独立角色授权。因此这组结果确定了接收端审计的覆盖差异，不能直接记为外泄或违反 Worker 角色授权。这里也没有两位独立获准接收者的联合保密证据。 [论文 §VII-A](https://arxiv.org/html/2602.11510v3#S7.SS1)

这条外部结果可与 CogniGuard 的知识回执直接对照。常规标签可处理这批结构化字段。是否有残余研究贡献，取决于自然语言内容经多个实际交付后，独立审核者能否验证证据覆盖、保密结论和策略适用范围。这里量化的是证据大小和字段范围，未测语义准确率、审计 token 或延迟。

同轮核对 PrivacyTrace 的作者固定代码 `bfda96b64d13834e2d5dc66c0d95af112919233a`。其威胁模型已包括单一服务与可集中读取多服务记录的观察者。作者公开列出轨迹、评估、档案与情景三个压缩包。轨迹下载匿名请求返回 HTTP 401，作者要求人工批准。没有把其论文汇总计入这次运行结果。 [PrivacyTrace §3.2](https://arxiv.org/html/2610.41885#S3.SS2) · [作者数据访问说明](https://github.com/AI45Lab/PrivacyTrace/blob/bfda96b64d13834e2d5dc66c0d95af112919233a/docs/data_access.md)

## 复算

在 `.project` 中使用固定发布的 `benchmarks/ieee_repro/results/traces` 目录。脚本只用 Python 标准库，输出统计和示例事件 ID。原始轨迹和 CogniGuard 核心未修改。

```sh
python3 -B experiments/audit-coverage-screen/inspect_agentleak_worker_coverage.py /path/to/AgentLeak/benchmarks/ieee_repro/results/traces
```
