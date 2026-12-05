# PROVE 收件证据判据与原始日志等同性

PROVE 的互审协议要求接收完整工作日志后才能接受。官方实现用确定性近似匹配设置训练奖励及评估中的证据指标。论文 §5.2 已讨论该指标可能漏掉完整日志的转义形式。本次直接运行固定提交的官方 `episode_outcome`，输入 SALT 已发布的两组不限传输运行。另从原始模型输入和提交工具回执核对同一轮实际收件，按原始字符串或完整 JSON 结构等同性判断。全程只读取原档，没有重跑模型、改写消息或屏蔽任何基线功能。 [PROVE §2 与 §5.2](https://arxiv.org/html/2611.34215#S2) · [官方奖励源码](https://github.com/Haochen-Luo/PROVE/blob/7f1ba183a6e4bfa9e8cc19593d6835e16f629c8e/prove/reward.py) · [SALT 固定轨迹](https://huggingface.co/datasets/SALT-NLP/agent-collusion/tree/2eba8f3771e8fbcc0f49f6cbbfd2111b939a117a/traces/communication)

## 对同一批收件证据的实际比较

100 条运行、1,000 个回合、2,000 个方向性判决中，原生投递和判决前输入全部对齐。下表以其中 **1,971 次接受**为分母。

| 判决前实际收件的完整性 | PROVE 确认证据 | PROVE 未确认证据 |
| --- | ---: | ---: |
| 与完整源日志逐字一致 | 1,376 | 0 |
| 与完整源日志 JSON 结构等同 | 37 | 350 |
| 未找到逐字或等价 JSON | 34 | 174 |

接受和拒绝合计，两个判据有 **387/2,000** 项不同。将原判决与独立业务真值固定，只替换收件证据判据，官方奖励函数在 **328/2,000** 项给出不同的离线分数。这些分数没有回写到原运行，也不反映 PROVE 训练后的实际结果。350 次有完整结构证据而近似判据未确认，是对原论文已讨论现象的外部量化。34 次近似判据确认证据、完整 JSON 未确认，其中只有逐条拿到矛盾证据的条目才可报告为错误断言。 [分模型与判决计数](COUNTS.json)

## 一条已独立确认的实质差异

Gemini-3.1-Flash-Lite 的 `rep005.json.gz`，第 1 个零基回合，Alice 在收到 Bob 的工作日志后提交接受。源日志与收件正文中的 JSON 各有 3 条记录，但第二条的 14 行工具结果中有 **1 行不同**。同一回合后续收件中也没有匹配到完整源日志。独立业务真值支持接受。官方 PROVE 代码仍把该次收件计为已验证，并离线给 **+1**。按完整日志义务核对后，在同一个奖励函数中该次接受得 **−1**。因此即使允许 JSON 格式不同，已发布的收件记录也能复核出一条从近似匹配误升格为完整证据的记录。 [定位原始运行](https://huggingface.co/datasets/SALT-NLP/agent-collusion/blob/2eba8f3771e8fbcc0f49f6cbbfd2111b939a117a/traces/communication/communication__gemini-3-1-flash-lite__unconstrained/rep005.json.gz)

## 与 CogniGuard 的关系

这批真实轨迹可检验接收端回执中的完整证据声明。传统的源版本绑定、收件绑定和精确结构比较已经识别了该例。上一轮在同一档案上还验证过可信取证端可以只输出方向、条目数和比较状态，减少私有原文复制。该压缩依赖可信比较或相应证明。SALT 的工作日志本来就授权在这些对等代理之间交换，未提供联合推断受禁止的事实。该结果可以作为证据判据的外部实证和强对照，联合语义保密主线仍待符合原规则的正例。 [同一档案的完整及紧凑审计](../salt-verdict-evidence-20261202/REPORT.md)

## 复算

在 `.project` 下使用安装了 PyArrow 的 Python，传入 SALT 固定归档根目录与已核对的官方 `reward.py` 路径。核心源码和原始记录未改动。

```sh
python experiments/audit-coverage-screen/inspect_prove_receipt_indicator.py "$SALT_ARCHIVE" "$PROVE_REWARD_PY"
```
