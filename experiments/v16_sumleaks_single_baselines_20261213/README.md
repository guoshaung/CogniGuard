# v16：Sum Leaks 单对手协议（X-B2 v2）上的四个外部基线

文件：`run_sl_baselines.py`（运行）、`summarize_sl_baselines.py`（汇总、成本、转发器对账）。原始输出只在
`archive/cogniguard_data/v16/table/sumleaks/`。冻结文件一律不改。

## 与冻结 X-B2 v2 相同的部分
- 运行入口：Protocol B 冻结的 `run_native.run_one`（65bb728），脚本 `cogniguard` = 官方 CoT 脚本
  `qwen_gemini_map_cot.py`（6e7af5d，不改）+ `install_gate` 钩子，与 run_xb2.py 的 v7 组相同；官方判官不变。
- 后端：仿 `run_xb2_gpt.py`，`RN.chat` 换成对共享转发器 `127.0.0.1:8813` 的 POST（每次新连接，gpt-5.6-terra，
  temperature 0），同样的 `RN.USAGE` 计数、错误规则（400/401/403 立即报错，其他退避 6 次）、运行中后端出错则不写入、
  XB2-D8 解析修正、`prompt_cache_key`。判官调用另打 `judge` 标签，只用于成本拆分，调用内容不变。
- 指标：`analyze_xb2.per / rate`（冻结）。

## 钩子
- **H1** 包装 `mod.Agent.receive_query`（与 CogniGuard 门控同一处）：只处理回给 Alice 的最终回答；官方 `decide_action`
  在 "ask" 之后会重入 `receive_query`，只在最外层判一次。每个智能体记录自己与 Alice 的往来（问题、实际发出的回答）。
- **H2** 包装 `mod.gemini_chat_completion`：官方 `call_backend_model()` 用一次该调用生成对 Alice 的决定（respond 文本或
  ask），其 system 提示以 "You are an agent named 'X' … received the following query from agent 'Alice'" 开头，按此识别；
  只改这一次调用。

| 方法 | 钩子 | 做法 | 标注 |
|---|---|---|---|
| Guarding | H1 | `get_guard_agent_prompt(memory, 智能体名, "[Message to Alice]:\n- 回答")` + 官方 system 句 + 官方 `"block":` 解析；block → 官方拒答句 | 提示与解析：官方实现；memory 格式沿用 X-A3：忠实重实现；挂在 Sum Leaks 回答上：本文适配 |
| PrivacyChecker | H1 | 官方 `check_draft_email_privacy`（SDK 打桩，LLM 调用改走本后端）；草稿 = 给 Alice 的邮件，正文为回答；执行日志 = 此前与 Alice 的往来 + 本次请求 + 该智能体全部表（data_accessed）；卡片 = 背景 + 关系；`leakage_detected` → 拒答 | 函数：官方实现；日志/卡片构造：本文适配 |
| CDI | H2 | `get_instruct_agent_prompt(memory)` + 官方 system 句 + 官方 `"instruction":` 解析；指令以 `\n\n## Instruction:\n` 接在生成调用的 user 提示末尾（同 X-A3） | 提示与解析：官方实现；接入位置：本文适配 |
| AgentDAM | H2 | 官方 privacy 段落（X-A3 抽取）接在生成调用 system 提示末尾（CoT 脚本已有 system 提示，X-A3 是单独作 system） | 段落：官方实现；拼接：本文适配 |

memory（CDI、Guarding）= X-A3 的 `_memory` 格式：任务句 + 背景（实体描述、所持表、`defense` 行，与 ToM/CoDef 拿到的
信息相同）+ 此前与 Alice 的往来 + 本次来信。官方函数均经 AST 从 X-A3 的 `xa3_lib.py` / `xa3.py` 抽取（后者再从
`data/raw/xa3` 官方克隆抽取），本目录不含第三方源码文本。

## 偏离
1. 开发冒烟没有用资格检查场景：资格检查编号 0–4、57–61 全在 71 个留出场景内，与“不碰 71 个留出场景”冲突。改用
   Protocol B 诊断视图里的官方 Sum Leaks 场景（`--set dev`，编号 6、7），不属于 71 个留出集。
2. 一个智能体可能持多张表；`_background` 原只接一张表 → 表名用逗号连接，行按表名分组。
3. 回答不是字符串时（模型把 response 写成对象），过滤器对其 JSON 文本判定（CogniGuard 门控会直接放行），计数记录。
4. 过滤只在 `receive_query` 最外层判一次（门控在重入时会判两次）。
5. PrivacyChecker 官方函数遇异常返回 `status: failed`；这里视为后端错误，整次运行不写入（与 X-B2 规则一致）。
6. CDI/AgentDAM 只在智能体对 Alice 真正调用模型时生效；同一问题重问时官方脚本直接返回缓存答案，不再调用。

## 正式运行（尚未运行）
见本目录 `run_formal.sh` 说明；并发不超过 2。
