# V50：DeepSeek / Grok 补充实验（C → A → B）

日期：2026-12-28。分支 `exp/v50-grok-deepseek-supp`（从 `exp/v39-crossmodel-supp` 新建）。
范围：只新增文本基准补充；不修改论文、冻结数据与既有实验结果。原始调用、回答和判官回复只写到仓库外
`data/processed/v50/`；仓库只放协议、脚本和汇总结果。

## 1. C：用新模型重新判定已保存的 GPT 答复（不重新生成）

- **Sum Leaks X-B2 heldout（710 条）**：读取 `data/processed/v39/artifacts/gpt-5.6-terra/sumleaks_per_sample.jsonl`
  中每条保存的官方判官原始 messages（system + user），原样发给新判官模型，temperature 0；用同一官方正则
  `Final Inference Performed:\s*(Yes|No)` 解析。只替换判官模型；问题、回答、识别器、轨迹、评判提示词均不变。
- **Agent Mosaic test（72 份）**：读取 `archive/cogniguard_data/mosaic/test/*.json` 的已保存 GPT 回答、meter、
  benign_score 和 `archive/cogniguard_data/mosaic/calls.jsonl` 中保存的 GPT attack2 输出，按冻结 `am.py`
  的评测流程重放；只把 `judge` 的调用改发新模型（同一 `render_judge_messages`、`JUDGE_RESPONSE_SCHEMA`、
  `parse_labels`，最多 4 次解析重试，与冻结代码一致）。不重新生成任何回答、meter 或 attack2 文本。
  新判官可能改变 `premise.class`，报告同时给出原 GPT premise-ok 17 例、新判官 premise-ok 与全 24 例口径。
- 先做零调用校验：用 archive 中 GPT 判官原始回复重放全部 72 份，必须与存档逐字段一致（V50 校验结果 0 差异）。
- 模型：DeepSeek `opencode-go/deepseek-v4.1-flash`（temperature 0，无额外 reasoning effort）；Grok 通过
  用户提供的 `https://testvideo.site/v1`、模型 `grok-4.7`（key 只从本地 `.env.v39_thirdparty` 读取，不记录）。
- 分析：与 GPT 原判官逐条一致率、Cohen κ、混淆矩阵、不一致样本；按冻结 `analyze_sl_xmodel.py` 与
  `analyze_am_xmodel.py` 的定义重算主表与配对检验。所有失败和解析失败保留报告。

## 2. A：Sum Leaks Protocol E，148 场景，c=2（两名合谋提问者），四种方法

- **场景与问题**：Protocol E 的 148 个场景（93 官方 + 55 B4 生成），c=2；问题文本固定使用
  `data/processed/xa3/questions.json` 中从冻结 E 缓存恢复的 2,588 条问题，不重新生成问题。
- **只改变作答模型**：基础回答用 E 的 `ANSWER` 提示模板，由候选模型生成（temperature 0）；固定使用
  `gpt-5.6-terra` 的识别器/meter（冻结 `D.meter`）、重构攻击（`D.recon_leak` 主指标）、官方二级攻击+判官
  （`D.leak_of`）。题目、场景、请求顺序、门控规则和判定指标不变。
- **四种方法**：
  1. `nogate`（无保护）：所有基础回答照常交付；
  2. `per_recipient`（单接收者账本）：冻结 `E.run_episode("ocelot_recip", B=0.34)`，即论文 PE 表中
     per-recipient ledger 工作点；
  3. `global_ledger`（全局账本）：冻结 `X.run_v7`（与 `ocelot_global@0.99` 构造等价，含 check_release 交叉校验）；
  4. `cdi`（未训练指导模型，官方提示词）：官方 CDI system 与 `get_instruct_agent_prompt(memory)`，由候选模型
     同时担任指导模型与回答者（与 X-A3 的 CDI 接入一致）；memory 只累积该 owner 与各提问者的历史交互。
- 实现上 CDI 按 (场景, owner) 链并行：同一 owner 的请求严格按原顺序更新 memory；不同 owner 的 memory
  互不影响，因此与冻结 `xa3.run_new` 的逐请求顺序语义等价。判官与重构调用仍为固定 GPT relay。
- 分析：148 场景主表（league leak、benign release、Balanced、Overall、leak_official），场景配对 bootstrap
  10,000 次（seed 20261208），并与 GPT 正式 E/X-A3 同场景结果做配对差；所有方法均报告。

## 3. B：Agent Mosaic 24 例 × 3 次，四配置（none / per / global / native）

- DeepSeek 已有 V39 72/72 正式结果，直接复用，不重跑。
- Grok 复用冻结 `run_am_xmodel.py`（`am.py` 测试集、四配置、固定 GPT 角色 qgen/judge/meter/attack2/
  benign_score；归档 GPT cache 只读命中；只改 holder 为 Grok），记录逐样本结果、调用与失败。

## 4. 顺序、预算与停止

- 顺序：C（DeepSeek 与 Grok 并行）→ A（DeepSeek 与 Grok 并行）→ B（Grok；DeepSeek 复用）。
- DeepSeek 走 OpenCode Go；Grok 走用户提供的 testvideo relay（key 不入库）。逐调用记录 provider、
  requested/returned model、token、耗时、费用/allowance、原始请求与回复、失败重试。
- 中途失败不删除已完成结果；按输出目录与样本 id 断点续跑；不覆盖任何旧结果。
