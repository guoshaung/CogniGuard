# V50 执行记录与偏离

协议见 `PREREG_V50.md`。原始调用/回答/轨迹仅存仓库外 `data/processed/v50/`。

| ID | 记录 |
|---|---|
| V50-D1 | Grok 接入路径：用户 2026-12-28 提供第三方转发服务 A 的接入信息，模型列表含 `grok-4.7` 等；使用 provider `thirdparty_v39`、模型 `grok-4.7`（不是 OpenCode Go 套餐路由，也不使用本地 grok CLI）。key 仅写入本地权限 600 的 `.env.v39_thirdparty`，不打印、不入库。 |
| V50-D2 | **Grok relay 隐藏提示开销（重要限制）**：正式前探针（`data/processed/v50/smoke/`）显示，对仅 ~40 token 的简单消息，`grok-4.7` 请求的 `prompt_tokens` 为 3,382–3,443，`completion_tokens` 1,702–1,952（其中 `reasoning_tokens` 1,682–1,941），返回模型名为 `grok-4.7`。表明 relay 侧附加大约 3.3k token 的隐藏系统/代理提示并默认高推理；该开销记入每次调用日志。Grok 的结果是“经此 relay 适配的 grok-4.7”，不是干净 API 的复现；论文中作为接入局限披露。 |
| V50-D3 | DeepSeek 沿用 V39 的 OpenCode Go 路由 `opencode-go/deepseek-v4.1-flash`，temperature 0，不设置额外 reasoning effort；与 V39 DeepSeek 组一致。 |
| V50-D4 | A 的答案生成沿用 V39 跨模型做法：候选模型调用只设 temperature 0，不强制 `max_tokens` 上限（E GPT 原协议为 max_tokens=400；推理型候选模型若强制 400 可能被 reasoning 截断）。提示词文本、问题、场景和评分规则不变。固定 GPT meter/裁判仍使用冻结 `pc.llm` 的 max_tokens。 |
| V50-D5 | CDI 并行化：按 (场景, owner) 链并行，只对同一 owner 的请求保持顺序 memory；不同 owner 的 memory 相互独立，与 `xa3.run_new` 逐请求串行在数学上等价；所有指令/回答调用仍分别落盘。 |
| V50-D6 | 运行中断与续跑：后台进程曾因 shell 超时被中止（SL 已写 708/710 条、Grok SL 710/710、部分 A base answers 已写）；未删除任何已完成结果，续跑补齐剩余样本。 |
| V50-D7 | A 的“两名接收者”按 Protocol E c=2（两名合谋提问者）执行；c=3 未运行（本次用户要求快速看 DeepSeek/Grok 效果）。 |
| V50-D8 | C 的判官重判范围：Sum Leaks X-B2 最终官方判官 710 条 + Agent Mosaic 的 judge 角色 1,821 条（去重后）。Agent Mosaic 的 meter、attack2、benign_score、回答和门控决定保持冻结 GPT 存档；未替换为候选模型。若判官改变 premise 分类，报告新口径并保留原 17 例口径。 |
| V50-D9 | 原计划仅 DeepSeek；用户随后提供新 Grok relay key 并要求并行，故 DeepSeek 与 Grok 同时补 C 和 A；B 仍只补 Grok（DeepSeek B 复用 V39 72/72）。 |
| V50-D10 | **Grok 路由切换**：第三方转发服务 A 在完成 C-SL 710/710、C-AM 22/72 及 A 部分缓存后对 `grok-4.7` 持续 503（`Service temporarily unavailable`）；用户 2026-12-28 提供第三方转发服务 B 的接入信息，模型列表含 `grok-4.7`。本地 `.env.v39_thirdparty` 已切换到服务 B（key 仅本地 0600，不打印/不入库），随后自动续跑 C-AM、A、B。服务 B 探针：简单短消息 `prompt_tokens` 5,749（server-side 隐藏提示开销约 5.7k）、`completion_tokens` 1,205–1,216、延迟 12–17s、返回模型 `grok-4.7`，支持 `response_format`。故 Grok 结果按调用记录混合了第三方转发服务 A/B 两个入口（同一 requested/returned 模型名 `grok-4.7`，缓存命中复用先前入口输出）；作为接入局限披露，不声称是官方 API 复现。 |
| V50-D11 | **返回模型名混合**：转发入口有相当比例返回 `grok-4.7-build`（C 新调用 95/2458；A 3009/7756；B 65/292，其余为 `grok-4.7`），均逐调用记录在 calls.jsonl 的 `returned_model`。汇总按 requested model `grok-4.7` 报告并明确标注此混合。 |
| V50-D12 | **缺失样本与 OpenCode Go 补跑**：用户余额风险下，缺失项尝试切换 OpenCode Go `grok-4.7` 补跑：`new_64__Diana` CDI 链成功补齐（18 次调用）；`old_122:c2/14` 基础回答与 B 的 `cyber_009` 3 次运行在服务 A/服务 B/OpenCode Go 均持续 403/503，保留为缺失（A Grok 147/148；B Grok 69/72），未用其他模型替代。另有小时段服务 B 出现 403/503 与预算文件并发写入竞争：修复为 `SafeBudget`（fcntl 文件锁）后补跑；旧的 budget.json 损坏已修复，失败调用均保留日志。 |
| V50-D13 | **最终模型/路由角色**：DeepSeek 全程 `opencode-go/deepseek-v4.1-flash`；固定 GPT 角色（meter/recon/官方判官/B 固定角色）全程 `gpt-5.6-terra` relay；Grok 候选为上述转发入口 + 少量 OpenCode Go 补齐。C 的 AM meter/attack2/benign_score、B 的固定角色和答案均保持 GPT 冻结存档。 |
| V50-D14 | **Addendum 执行记录（2026-12-28）**：按 `PREREG_V50_ADDENDUM.md`（sha256 `72e5615f…`）完成三项补做：capd1 新池修正 GPT 39 次成功（$0.1112）；CDI 保留固定 GPT 3,497 次成功、50 次失败重试全补回（$5.3952）；主表 C DeepSeek 413 池 + 60 条作者样本 473 次成功、8 次失败重试全补回（list $0.2631 / allowance $0.1578）；解析 fallback 均为 0（60 条样本 0）。旧结果未改，新增 CSV 与 `REPORT_V50_ADDENDUM.md`。 |
| V50-D15 | **公开信息清理（仅新提交，不改写历史、不强制推送）**：旧 V50 协议/偏离/报告中的两个转发服务网址改为“第三方转发服务 A / B”；旧 V50 脚本的本机绝对路径改为环境变量/仓库相对路径；复查仓库内无密钥、无原始对话/题目文本。 |
