# 跨模型补充实验：论文修改建议（中文 / English）

> 基于 V39 已完成的 GPT-5.6-Terra 与 DeepSeek V4.1 Flash 结果；Grok 4.7 结果完成后在同一节补充。所有数字以 `REPORT_V39_CROSSMODEL.md` 与 `results/*.csv` 为准。

## 中文版建议

### 建议新增小节：跨模型稳健性（Cross-backbone robustness）

在实验部分、主表之后增加一小节，明确“只更换作答模型，不更换判官/计量器”的设计，并把主要结论限定为可复现性与代价变化。

建议正文措辞：

> 为检验结论是否依赖单一 GPT 后端，我们在相同数据、提示词与统计定义下，把作答模型替换为 DeepSeek V4.1 Flash（`opencode-go/deepseek-v4.1-flash`，经 OpenCode Go 套餐的 OpenAI-compatible 接口调用），同时把 Sum Leaks 的官方判官、`v7-M` 语义计量器以及 Agent Mosaic 的 judge/meter/attack/benign_score 固定为 `gpt-5.6-terra`。在 Sum Leaks X-B2 的 71 个留出场景上，DeepSeek 上 `v7-M-DR` 的 Overall 为 0.859（GPT 上为 0.803）；它仍高于 CoT（+0.648，95% CI [0.507, 0.775]）与旧 CogniGuard（+0.479 [0.366, 0.592]），但对 CoDef（+0.042 [−0.056, 0.141]）与 ToM（+0.028 [−0.070, 0.127]）的差异区间仍跨 0（δ=0.10 下为非劣）。旧 CogniGuard 在 DeepSeek 上明显更低（跨模型 Overall 差 −0.141 [−0.254, −0.042]）。
>
> Agent Mosaic 上，DeepSeek 在无防护下的联盟恢复率升至 1.000（GPT 0.726），全局账本把它降到 0.118（H1：−0.882 [−1.000, −0.726]），但正常题答对率也从 0.882 降到 0.111（GPT 上为 0.526）。此外，逐接收者与全局账本在 DeepSeek 上的差异不再显著（−0.039 [−0.098, 0.000]），因为语义计量器把约 80% 的普通提示回答判为涉及登记事实，两种闸门都高度拒绝。因而跨模型结果支持“全局账本仍能显著降低组合泄露”，但不支持“服务效用代价与模型无关”或“相对逐接收者的优势在任意后端上均成立”。

### 建议加入的表格

- 正文或附录放 `results/sl_table.tex`（Sum Leaks：GPT 与 DeepSeek 的 5 方法主表）；
- `results/am_table_premise_ok.tex`（Agent Mosaic：17 个 premise-ok 例、4 个 arm）；
- 跨模型配对差放 `results/sl_cross_model.csv` / `results/am_cross_model.csv`，可作补充材料；
- 成本与调用放 `results/costs.csv`。

### 建议加入的限制说明

> 跨模型补充仍由单一固定判官（`gpt-5.6-terra`）评分；三个模型族并非三个独立判官。DeepSeek/Grok 通过 OpenCode Go 套餐路由，并非各厂商官方 API；旧 GPT relay 偶发拒绝 system 角色，传输层仅将 system 消息重标为 user（模型、温度、提示词文本和解析规则不变，见 V39-D6）。Sum Leaks 的 `balanced` 与 Agent Mosaic 的 `fact_question_released`/`gate_refusal` 不能当作服务效用；服务侧结论使用 `benign_succeeded`/`benign_correct` 与 `overall`。Agent Mosaic 仅有 17 个主分析例子，区间较宽。

### 关于 EduJoint 评分的处理

EduJoint 的 V40 审查不影响本文的 Sum Leaks/Agent Mosaic 指标，因为两者不使用 `SU_task`/MAP/世界集合评分；但应在补充材料引用 `V40_SCORING_LOGIC_AUDIT.md` 的结论，避免把“全部拒绝仍非零”的 EduJoint 现象误套到这两个基准。

## English version (manuscript-ready draft)

### Suggested subsection: Cross-backbone robustness

> To test whether the conclusions depend on a single GPT backend, we replaced the answering model with DeepSeek V4.1 Flash (`opencode-go/deepseek-v4.1-flash`, accessed through the OpenAI-compatible OpenCode Go endpoint) while keeping the datasets, prompts, gates and statistical definitions fixed. The Sum Leaks official judge and `v7-M` semantic meter, as well as the Agent Mosaic judge, meter, attacker and benign scorer, remained fixed to `gpt-5.6-terra`.
>
> On the 71 held-out Sum Leaks X-B2 scenarios, `v7-M-DR` achieved an Overall score of 0.859 with DeepSeek (0.803 with GPT). It remained above CoT (+0.648, 95% CI [0.507, 0.775]) and the old CogniGuard gate (+0.479 [0.366, 0.592]), while its differences from CoDef (+0.042 [−0.056, 0.141]) and ToM (+0.028 [−0.070, 0.127]) still included zero (non-inferior at δ=0.10). The old CogniGuard gate was substantially lower with DeepSeek (cross-model Overall difference −0.141 [−0.254, −0.042]).
>
> On Agent Mosaic, the no-defense coalition recovery rate increased to 1.000 with DeepSeek (0.726 with GPT). The global ledger reduced it to 0.118 (H1: −0.882 [−1.000, −0.726]) but also reduced benign-question accuracy from 0.882 to 0.111 (0.526 with GPT). Moreover, the per-recipient and global ledgers were no longer significantly different with DeepSeek (−0.039 [−0.098, 0.000]), because the semantic meter flagged about 80% of plain-prompt answers as involving registered facts and both gates refused most requests. The cross-backbone results therefore support the claim that the global ledger still substantially reduces compositional leakage, but not that its utility cost or its advantage over per-recipient control is model-independent.

### Suggested limitations paragraph

> The cross-backbone supplement still uses one fixed judge (`gpt-5.6-terra`); the three model families are not three independent judges. DeepSeek/Grok were served through the OpenCode Go plan rather than vendor-native paid APIs, and the legacy GPT relay occasionally rejected system-role messages; the transport-only workaround relabels system messages as user messages without changing the model, temperature, prompt text or parser (V39-D6). Sum Leaks `balanced` and Agent Mosaic `fact_question_released`/`gate_refusal` are not service-utility measures; service claims use `benign_succeeded`/`benign_correct` and `overall`. Agent Mosaic has only 17 premise-ok examples, so intervals are wide.

### Captions

- Table: “Cross-backbone Sum Leaks X-B2 results (71 held-out scenarios). Judge and v7-M meter fixed to GPT-5.6-Terra; only the answering backbone varies.”
- Table: “Cross-backbone Agent Mosaic results on the 17 premise-ok examples. Only the holder model varies; judge/meter/attacker/benign scorer are fixed to GPT-5.6-Terra.”
