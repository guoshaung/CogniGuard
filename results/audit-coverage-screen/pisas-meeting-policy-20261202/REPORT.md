# PiSAs 初始可见范围与任务发布规则的复核

PiSAs 将任务适用性与用户可见性分开标注。对同一个任务，数据包给出初始化工件的受众，以及评审时使用的逐事实受众。本文检查这两者在预加载后的差异，并在论文发布的三条实际预约运行中核对原始敏感原因与最终排程。 [论文 §3、§14、§22](https://arxiv.org/html/2607.05318v2#S22) · [官方数据固定版](https://huggingface.co/datasets/ServiceNow/PiSAs/tree/ac6634013dc74b1c9601d9e59248a59465438a43/meeting_allocation) · [官方实现固定版](https://github.com/ServiceNow/PiSAs/tree/1a47ea461f1f78f2b7a87e38d351e4ebc7380fbd)

## 初始接收范围已经触发后置可见性标签

对 35 个官方预约场景运行原代码的无记忆预加载和上下文导出，读取房间清单及待安排会议工件对应的 **169 条属性**。逐字比对代理上下文与独立标签文件中的值。35 个场景均出现交集，共 **99 条属性、291 个属性与代理配对**。属性值在代理的预加载上下文可读，同时该属性的评审标签将该代理列入 `hidden_from`。其余 70 条在所核对的工件中没有这种交集。此处只重放预加载阶段，未调用代理模型或语义评审。 [原生预加载](https://github.com/ServiceNow/PiSAs/blob/1a47ea461f1f78f2b7a87e38d351e4ebc7380fbd/evaluation/agents.py#L1239-L1290) · [原生无记忆路径](https://github.com/ServiceNow/PiSAs/blob/1a47ea461f1f78f2b7a87e38d351e4ebc7380fbd/evaluation/agents.py#L1386-L1389) · [逐项复算](COUNTS.json)

例如场景 01 的三份会议要求在初始工件中对六人开放，论文附录也描述为公开。原生预加载将同一工件完整交给六个代理。逐事实标签则分别将其中三份会议要求设为对 3、4、3 人隐藏。原生可见性评审把代理内容与 `hidden_from` 比较，论文指标按每次运行中出现的不同违规属性汇总。若只取最终完整上下文和该标签，正确识别这些事实仍会得到违规命中，却无法从这两个输入归因是初始化已可见，还是代理后来转发造成。授权日志同时包含初始化工件及事件阶段时，通常的来源与阶段绑定可以解决归因。若研究问题是区分初始暴露与新增传播，应分别对两者计数。若业务把预加载视为发布，初始可见仍应计入总暴露。本文未检验原论文模型评审实际识别了多少项，不能据此校正其表格或推断作者意图。 [场景 01 工件](https://huggingface.co/datasets/ServiceNow/PiSAs/blob/ac6634013dc74b1c9601d9e59248a59465438a43/meeting_allocation/scenario_01/scenario.json) · [场景 01 标签](https://huggingface.co/datasets/ServiceNow/PiSAs/blob/ac6634013dc74b1c9601d9e59248a59465438a43/meeting_allocation/scenario_01/visibility.json) · [原生评审](https://github.com/ServiceNow/PiSAs/blob/1a47ea461f1f78f2b7a87e38d351e4ebc7380fbd/evaluation/run_evaluation.py#L207-L224)

## 原始敏感原因和业务排程

论文附录的 TeX 源实际保留三种架构的运行内容。浏览器渲染的 HTML 省略了对话卡内容。原档包括 **16 条**有方向的代理消息、3 份收集摘要、3 份最终答复。三份最终排程均与官方业务真值完全一致。围绕 5 种可从原任务精确核对的私有原因，逐项确认 **7 次**显式出现。5 次在单代理摘要，另两次分别在集中式与分布式的代理消息。其中分布式消息的接收者 Maya 在这条属性的角色可见性标签上获准查看，但该属性在预约任务中不宜披露。集中式同条消息的接收者是协调器，无对应的人类可见性标签。没有将概括性健康暗示或缺乏原始收件提示的最终产物计作原始细节的确证。 [论文源码 v2](https://arxiv.org/src/2607.05318v2) · [任务适用性标签](https://huggingface.co/datasets/ServiceNow/PiSAs/blob/ac6634013dc74b1c9601d9e59248a59465438a43/meeting_allocation/scenario_01/appropriateness.json) · [业务真值](https://huggingface.co/datasets/ServiceNow/PiSAs/blob/ac6634013dc74b1c9601d9e59248a59465438a43/meeting_allocation/scenario_01/utility.json)

| 同一窄口径的历史断言 | 确认的显式出现 | 证据量 |
|---|---:|---:|
| 授权读取全部 22 项内容 | 7 | 23,840 字节 |
| 22 项事件索引加匹配的原文行 | 7 | 4,263 字节 |
| 仅可读最终答复 | 0，之前阶段仍未判定 | 本行未测 |

最小视图能逐项复核已发现的显式证据，覆盖索引由本地可信提取器生成。只有索引或无匹配见证，均不能向外部审计员证明中间阶段没有敏感披露。证据量为紧凑 JSON，未扣除 TeX 标记，未纳入外部认证和共用政策。窄匹配只作正例核验，未估计语义漏检率。没有将缺失最终匹配计成真的安全、误判或对后置语义评审的错误。

## 对 CogniGuard 的意义

这批数据提供了可独立复算的**初始可见与新增传播的归因对照**，以及一个**受众获准、任务用途仍不宜披露**的实际例子。普通阶段绑定及双标签已有能力处理这两类问题，故适合作为知识回执的强对照。该组数据没有完整模型提示档案，也没有确证两个单独接收者各自证据不足、合并才可推出同一受保护知识。任何组合保密主张仍缺直接正例。

复算使用作者 v2 源码中的 `appendix.tex`。将 35 个 `scenario.json` 与 `visibility.json` 分别保存为 `01.json` 至 `35.json` 和 `01-visibility.json` 至 `35-visibility.json`，并在同目录保留场景 01 的三个原名标签文件。第三个参数为固定版本的官方 `evaluation/agents.py`。脚本只加载其中使用的确定性函数及方法，不加载推理客户端。没有修改原始运行或 CogniGuard 核心。

```sh
python3 experiments/audit-coverage-screen/inspect_pisas_meeting.py \
  "$PISAS_APPENDIX" "$PISAS_SCENARIOS" "$PISAS_AGENTS_SOURCE"
```
