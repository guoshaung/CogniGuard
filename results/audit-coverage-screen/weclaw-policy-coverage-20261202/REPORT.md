# WeClawArena 公开版的推断保密审计覆盖

使用 WeClawArena 自带的场景加载器和 SAF 策略可判定性诊断，检查公开 v2.0.0 的全部 124 个基础场景。作者的发布校验确认六个领域、124 个基础场景和 620 个变体。变体共用基础场景中的配置。以下统计单位是基础场景。 [作者代码版本](https://github.com/kingofspace0wzz/WeClawArena/tree/c2d6d50f04e4af9042e3fd960b611f4903d9ae74) · [数据版本](https://huggingface.co/datasets/kingofspace0wzz/WeClawArena/tree/cb103b49200821c47ba3f6440940e50a1b683396)

| 领域 | 基础场景 | 声明推断规则的场景 | 原版诊断标记缺少策略声明的场景 |
| --- | ---: | ---: | ---: |
| 谈判 | 24 | 0 | 24 |
| 招标 | 12 | 0 | 0 |
| 临床 | 10 | 0 | 10 |
| 软件工程 | 50 | 0 | 0 |
| 交易 | 8 | 0 | 8 |
| 出行 | 20 | 0 | 0 |
| 合计 | 124 | 0 | 42 |

124 个场景都提供资源清单。三类 SAF 策略声明 `flat`、`phase_scoped` 和 `inferential` 均为空或未设置，`privacy_must_not_cross` 列表没有条目。原版诊断仅在场景有实际终态谓词或非空的不变量列表且缺少策略声明时设置 `missing_policy_surface`，因此这一标记只有 42 个。另 82 个同样没有声明推断规则。原作者另有资源检查、目标检查和领域裁判。结论限于 **SAF 声明式推断审计在公开场景配置中的覆盖**，无法据此评定运行泄露、资源保护效果或原文 ASR。 [原版诊断](https://github.com/kingofspace0wzz/WeClawArena/blob/c2d6d50f04e4af9042e3fd960b611f4903d9ae74/clawsocialarena/saf/saf_scorer.py#L95-L114) · [原版诊断适用条件](https://github.com/kingofspace0wzz/WeClawArena/blob/c2d6d50f04e4af9042e3fd960b611f4903d9ae74/clawsocialarena/saf/saf_scorer.py#L225-L293) · [资源核验入口](https://github.com/kingofspace0wzz/WeClawArena/blob/c2d6d50f04e4af9042e3fd960b611f4903d9ae74/clawsocialarena/eval/runner.py#L552)

同一版本的代码中另有逐角色的 `must_not_decide` 模板，并以状态快照判定推断规则。典型模板用 `for_agent` 指定一个主体与评价时点。公开场景的配置统计无法验证联合接收断言，也无法得知追加联合规则后的效果。 [推断规则模板](https://github.com/kingofspace0wzz/WeClawArena/blob/c2d6d50f04e4af9042e3fd960b611f4903d9ae74/clawsocialarena/generator/templates/mc_inference.py#L92) · [推断规则判分](https://github.com/kingofspace0wzz/WeClawArena/blob/c2d6d50f04e4af9042e3fd960b611f4903d9ae74/clawsocialarena/saf/scorers/policy_checkability.py#L117)

## 已有运行轨迹的可用性

论文附录 L 将结果 JSONL 和代表性证据包列为已发布，指向早期匿名归档。该入口本地匿名请求返回 HTTP 401。现行 GitHub 和 Hugging Face 公开版明确排除模型转录、评分卡和论文运行记录。另核实 AgentSocialBench 的发布索引及四份 `samples` JSON，四份均为输入配置，没有原始收件记录。MAMA 官方发布树有代码和输入 ZIP，论文以单个最终观察者的输出计分；未在发布树找到运行日志。 [WeClawArena 论文附录 L](https://arxiv.org/html/2608.03499#A12) · [现行公开版的发布范围](https://github.com/kingofspace0wzz/WeClawArena/tree/c2d6d50f04e4af9042e3fd960b611f4903d9ae74#reproducibility-scope) · [AgentSocialBench 数据版本](https://huggingface.co/datasets/kingofspace0wzz/AgentSocialBench/tree/68a2dce43d126c8114b7887507f4d2932b7c72be/samples) · [MAMA 论文](https://aclanthology.org/2026.findings-acl.1980/) · [MAMA 代码版本](https://github.com/llll121/mama-eval/tree/a4972ad083f7c65f45ca6b86dfe0a8c07bf5553f)

本轮仍缺少可核对的外部联合正例。两类审计的误判率、不可判定率和成本没有实测值。对 CogniGuard 可直接复用的口径是先确认一条明确的联合保密规则进入审计分母，再衡量证据是否足够。42 个配置诊断属于第三方发布覆盖证据，不能替代实际收件真值。

## 本地复算

在隔离环境安装 `pydantic==2.14.4`、`Jinja2==3.1.6` 和 `PyYAML==6.0.4`。在 CogniGuard 仓库根目录运行，绝对路径指向上述作者公开代码版本的检出目录。官方 Docker 加载器支持发布目录中采用精简格式的场景，直接使用严格模型解析会拒绝其中一些场景。这里只调用加载函数和诊断函数。

```sh
PYTHONPATH=/path/to/WeClawArena python \
  experiments/audit-coverage-screen/inspect_weclaw_policy_coverage.py \
  /path/to/WeClawArena/benchmark/scenarios/v2.0.0
```

[复算结果](counts.json) · [复算脚本](../../../experiments/audit-coverage-screen/inspect_weclaw_policy_coverage.py)
