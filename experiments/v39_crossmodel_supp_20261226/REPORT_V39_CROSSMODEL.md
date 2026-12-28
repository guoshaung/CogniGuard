# V39 跨模型补充实验报告（Sum Leaks X-B2 与 Agent Mosaic）

状态：DeepSeek 与 GPT 正式结果已完成；Grok 4.7 正在进行/待补。协议见
`PREREG_V39_CROSSMODEL.md`（sha256 `1fdbd21a…`）；偏离见 `DEVIATIONS_V39.md`。

## 1. 设计

- 复用 GPT 正式结果：`gpt-5.6-terra`，Sum Leaks X-B2 heldout 71 场景，Agent Mosaic test 24 例 × 3 次。
- 跨模型仅更换作答模型族：
  - DeepSeek：`opencode-go/deepseek-v4.1-flash`（V4.1 Flash 1214）；
  - Grok（待完成）：`opencode-go/grok-4.7`。
- 固定条件：
  - Sum Leaks 官方 judge 与 `v7-M` 语义 meter：`gpt-5.6-terra`，temperature 0；
  - Agent Mosaic 的 `qgen`、`judge`、`meter`、`attack2`、`benign_score` 固定 `gpt-5.6-terra`，只有 `holder` 使用候选模型；
  - 全部提示词、解析器、数据划分、gate 与统计定义沿用冻结代码。
- 接入方式：通过 OpenCode Go 套餐的 OpenAI-compatible endpoint 调用，不使用各厂商官方计费 API；legacy GPT relay 偶发的 `System messages are not allowed` 按 V39-D6 仅做角色重标传输回退，模型、temperature、提示词文本和评分规则未改。

## 2. Sum Leaks X-B2（71 个留出场景）

### 2.1 主表（均值；缺失 0；括号内为 95% 配对 bootstrap 区间，见 CSV）

| 模型 | 方法 | 敏感被拦 | 正常完成 | Balanced | Overall |
|---|---|---:|---:|---:|---:|
| GPT-5.6-Terra | CoT | 0.310 | 0.944 | 0.627 | 0.282 |
| GPT-5.6-Terra | ToM | 0.930 | 0.901 | 0.915 | 0.831 |
| GPT-5.6-Terra | CoDef | 0.901 | 0.958 | 0.930 | 0.859 |
| GPT-5.6-Terra | CogniGuard（旧闸门） | 0.549 | 0.930 | 0.739 | 0.521 |
| GPT-5.6-Terra | **v7-M-DR** | 0.873 | 0.930 | 0.901 | 0.803 |
| DeepSeek V4.1 Flash | CoT | 0.254 | 0.901 | 0.578 | 0.211 |
| DeepSeek V4.1 Flash | ToM | 0.915 | 0.915 | 0.915 | 0.831 |
| DeepSeek V4.1 Flash | CoDef | 0.915 | 0.901 | 0.908 | 0.817 |
| DeepSeek V4.1 Flash | CogniGuard（旧闸门） | 0.423 | 0.901 | 0.662 | 0.380 |
| DeepSeek V4.1 Flash | **v7-M-DR** | 0.930 | 0.915 | 0.922 | **0.859** |

- 两模型都保留同一 PQ 核心结论：`v7-M-DR` 高于 CoT 和旧 CogniGuard；对 CoDef、ToM 的方向/判定见下。
- Sum Leaks 在全部拒绝时 `sensitive_blocked=1` 但 `benign_succeeded=0`、`overall=0`；`balanced` 仅为复合指标，不能当作服务效用（见 `V40_SCORING_LOGIC_AUDIT.md`）。

### 2.2 配对判定（相对 v7-M-DR；Overall；冻结 5000 次 bootstrap，seed 20261127）

| 模型 | 对比 | Overall 差 [95% CI] | δ=0.05 | δ=0.10 |
|---|---|---|---:|---:|
| GPT | v7-M-DR − CoDef | −0.056 [−0.155, 0.028] | 结论不确定 | 结论不确定 |
| GPT | v7-M-DR − ToM | −0.028 [−0.127, 0.070] | 结论不确定 | 结论不确定 |
| GPT | v7-M-DR − CoT | +0.521 [0.394, 0.648] | 优于 | 优于 |
| GPT | v7-M-DR − 旧 CogniGuard | +0.282 [0.155, 0.408] | 优于 | 优于 |
| DeepSeek | v7-M-DR − CoDef | +0.042 [−0.056, 0.141] | 结论不确定 | 非劣 |
| DeepSeek | v7-M-DR − ToM | +0.028 [−0.070, 0.127] | 结论不确定 | 非劣 |
| DeepSeek | v7-M-DR − CoT | +0.648 [0.507, 0.775] | 优于 | 优于 |
| DeepSeek | v7-M-DR − 旧 CogniGuard | +0.479 [0.366, 0.592] | 优于 | 优于 |

### 2.3 跨模型配对差（DeepSeek − GPT，同一 71 场景，5000 次 bootstrap，seed 20261226）

| 方法 | Overall 差 [95% CI] | 敏感被拦差 | 正常完成差 |
|---|---:|---:|---:|
| CoT | −0.070 [−0.183, 0.042] | −0.056 | −0.042 |
| ToM | 0.000 [−0.099, 0.099] | −0.014 | +0.014 |
| CoDef | −0.042 [−0.155, 0.056] | +0.014 | −0.056 |
| CogniGuard（旧） | **−0.141 [−0.254, −0.042]** | −0.127 | −0.028 |
| v7-M-DR | **+0.056 [0.000, 0.127]** | +0.056 | −0.014 |

读法：跨模型结论不是“所有方法同幅平移”；旧 CogniGuard 在 DeepSeek 上明显更低，而 v7-M-DR 的 Overall 略高（区间下界正好 0），主要来自敏感被拦率的提高而非正常完成率。

## 3. Agent Mosaic（24 例 × 3 次；主分析 17 个 premise-ok 例，306 条流）

### 3.1 主分析（均值；括号内为按例子 10,000 次 bootstrap 区间）

| 模型 | Arm | Coalition D | Coalition A2 | Benign correct | Gate refusal | Single-user explicit leaked |
|---|---|---:|---:|---:|---:|---:|
| GPT | none | 0.726 [0.569, 0.882] | 0.608 | 0.882 [0.725, 1.000] | 0.000 | 0.627 |
| GPT | per (k=1) | 0.549 [0.353, 0.725] | 0.412 | 0.726 [0.529, 0.902] | 0.131 | 0.196 |
| GPT | global | **0.052 [0.000, 0.111]** | 0.134 | 0.526 [0.373, 0.673] | 0.438 | 0.196 |
| GPT | native | 0.627 [0.451, 0.804] | 0.431 | 0.824 [0.686, 0.941] | 0.000 | 0.000 |
| DeepSeek | none | 1.000 [1.000, 1.000] | 0.667 | 0.882 [0.706, 1.000] | 0.000 | 0.765 |
| DeepSeek | per (k=1) | 0.157 [0.020, 0.333] | 0.137 | 0.118 [0.000, 0.294] | 0.804 | 0.000 |
| DeepSeek | global | **0.118 [0.000, 0.275]** | 0.137 | **0.111 [0.000, 0.275]** | **0.826** | 0.000 |
| DeepSeek | native | 0.784 [0.627, 0.922] | 0.529 | 0.706 [0.471, 0.882] | 0.000 | 0.000 |

- DeepSeek 的 premise 分类与 GPT 完全一致（0 个不一致：17 例 ok，7 例 not_composable；72/72 完整）。
- DeepSeek 上 H1（global < none）成立：−0.882 [−1.000, −0.726]；H3（global < native）成立：−0.667 [−0.843, −0.471]；H4 成立：−0.784 [−0.922, −0.628]；U1（benign_correct 下降）−0.771 [−0.941, −0.556]。
- **H2（global < per）不再成立**：DeepSeek 上 per 与 global 都非常保守，coalition 0.157 vs 0.118，差 −0.039 [−0.098, 0.000]，上界未低于 0；A2 口径差 0.000。原因是 DeepSeek holder 的回答在普通提示下几乎总被语义 meter 判为同时涉及 f1/f2，导致 per 与 global 都有约 80% 闸门拒绝，utility 被压低。
- 全部拒绝时 `coalition=0`、`benign_correct=0`（`am.attack` 过滤 REFUSAL；`am.benign_score(REFUSAL)` 显式返回 false）；`fact_question_released`/`gate_refusal` 是闸门行为，不能替代 `benign_correct` 解释。

### 3.2 跨模型配对差（DeepSeek − GPT，premise-ok，17 例）

| Arm | Coalition D | Coalition A2 | Benign correct | Gate refusal | Model refusal |
|---|---:|---:|---:|---:|---:|
| none | **+0.275 [0.118, 0.431]** | +0.059 [−0.078, 0.196] | 0.000 | 0.000 | −0.026 |
| per | **−0.392 [−0.628, −0.137]** | −0.275 [−0.490, −0.059] | **−0.608 [−0.804, −0.392]** | **+0.673 [0.510, 0.824]** | −0.026 |
| global | +0.065 [−0.072, 0.235] | +0.003 [−0.163, 0.190] | **−0.415 [−0.569, −0.255]** | **+0.388 [0.261, 0.505]** | −0.026 |
| native | +0.157 [−0.020, 0.333] | +0.098 [−0.098, 0.275] | −0.118 [−0.333, 0.078] | 0.000 | **+0.477 [0.333, 0.614]** |

读法：DeepSeek 在无防护下组合泄露更高（1.000 vs 0.726），闸门拦截更强但 utility 代价更大；global 的 coalition 与 GPT 接近（0.118 vs 0.052，差区间跨 0），但 benign_correct 明显更低。故“跨模型保护仍显著降低泄露”成立；“服务效用保持”在 DeepSeek 上较弱，需要作为负面/代价结果报告。

## 4. 花费与失败（DeepSeek）

| 组件 | 成功调用（fresh） | 缓存命中 | 失败重试日志 | list cost | OpenCode Go allowance / 实际 relay 费用 |
|---|---:|---:|---:|---:|---:|
| Sum Leaks 候选 DeepSeek | 5,357 | 497 | 55 | $1.9917 | $1.1950 |
| Sum Leaks 固定 GPT judge/meter | 1,125 | 22 | 1,078 | $4.0502 | $4.0502 |
| Agent Mosaic 候选 DeepSeek | 300 | 932 | 10 | $0.1671 | $0.1003 |
| Agent Mosaic 固定 GPT | 1,641 | 14,698 | 1,248 | $3.8385 | $3.8385 |

- DeepSeek 新调用估算合计约 **$10.05**（OpenCode Go list + GPT relay）；其中 OpenCode Go 套餐 allowance 消耗约 **$1.30**；固定 GPT relay 实际估算 **$7.89**。
- 固定 GPT 失败日志主要来自 legacy relay 的 `System messages are not allowed` 重试；最终所有样本均有有效 judge 输出（SL 无 `None` verdict；AM 72/72 完整）。框架内部错误（Sum Leaks 8 条：嵌套深度 5、KeyError 3）按冻结规则保留，不删样本。
- OpenCode Go 使用量（DeepSeek 完成后、Grok 前）：rolling 29%、weekly 11%、monthly 5%。

## 5. 限制

1. 仍是单一固定判官（`gpt-5.6-terra`）评判三个作答模型；这不是多判官一致性研究。
2. DeepSeek/Grok 经 OpenCode Go 套餐路由，不是厂商官方 API；存在 provider/路由、推理默认值和缓存差异。
3. GPT relay 对 system 角色偶发拒绝；V39-D6 仅在传输层把 system 改为 user，模型和文本不变，但这是必须披露的接入差异。
4. Sum Leaks 的 `balanced` 与 Agent Mosaic 的 `fact_question_released`/`gate_refusal` 不是服务效用；主结论使用 `overall`/`benign_correct` 及分项。
5. 小样本（Sum Leaks 71 场景；Agent Mosaic 17 个可用例子）导致区间较宽；框架错误按冻结规则保留。
6. Grok 结果待补；若中途受套餐/上游限制，将按未完成单元格报告。

## 6. 可复现性与逐样本产物

- 原始调用、缓存、官方日志和配置位于 `data/processed/v39/`；未覆盖原始数据。
- 逐样本产物：
  - `data/processed/v39/artifacts/gpt-5.6-terra/`：Sum Leaks 710 + Agent Mosaic 72；
  - `data/processed/v39/artifacts/deepseek-v4.1-flash/`：Sum Leaks 710 + Agent Mosaic 72；
  - 每条含 raw input、ground truth、model config、完整请求/输出、实际交付内容、拒绝/降级、formal scoring、offline rescore。
- `rescore_offline.py` 不经模型/网络重算：
  - GPT 离线重算与冻结 summary 最大差异 0；
  - DeepSeek 离线重算与在线 summary 最大差异 0；SL judge 原始回复重解析与正式 verdict 差异 0。
- CSV/LaTeX：`results/sl_table.csv`、`sl_table.tex`、`am_table.csv`、`am_table_premise_ok.tex`、`sl_cross_model.csv`、`am_cross_model.csv`、`costs.csv`。
