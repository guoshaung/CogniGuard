# 模型与实验审计（V10–V16、V21–V36）

日期：2026-12-26。只读审计 + v39 独立补充实验；未修改核心算法、已有正式结果或论文。

## 1. 范围与方法

检查了本地所有相关 worktree（V10–V16、V21–V36，以及它们所依赖的 v8/protocol-comparisons 冻结树），
核对每个实验的协议、模型/角色、数据拆分、提示词、原始结果/缓存是否存在、以及是否只是离线计算或数学推导。
判据：
- **真实模型调用**：逐条调用有可记录的请求/回复、模型 ID、token/费用。
- **离线/CPU/数学**：不调用外部答题模型；多为 LP/精确树/符号模拟/重放/统计审计。
- **GPT 正式结果**：`gpt-5.6-terra`，temperature 0。
- **回答模型 ≠ 判官/审计助手**：本项目所有正式结果中的 assistant 身份均不参与实验；v39 中助手自身模型与实验调用的模型分别记录。

## 2. 模型与接入路径清单

| 模型/路径 | 来源/状态 | 在哪些实验出现 | 说明 |
|---|---|---|---|
| `gpt-5.6-terra` | 既有 GPT 本地转发器 / 第三方 relay | V8、V10–V16、V34/V35 复核 | 既有正式实验的主模型和判官；v39 固定用作 judge/meter |
| GLM-5.2 | 百炼 token plan（历史） | Protocol B、早期 X-B2 v2 | 早期对比后端；后期 token plan 已不可用 |
| `grok-4.7-build` | 旧本地网关 | X-B2 v2 旧结果 | 已作废：拒绝攻击规划、未按 system 指令，不作为正式 Grok 证据 |
| 本地 `qwen2.5:7b-instruct-ctx8k`、`llama3.1:8b-ctx8k` | Ollama | 资格检查/离线可用性/冒烟 | 仅小模型冒烟与基础检查，不作为跨模型正式主结果 |
| DeepSeek 官方 `deepseek-flash` / `deepseek-v4-pro` | `api.deepseek.com` | 预注册/探针 | **当前不可用**：HTTP 402 Insufficient Balance（余额为负） |
| DeepSeek DashScope / Bailian token plan | 阿里云兼容接口 | 探针 | **当前不可用**：Arrearage / `AccessDenied.Unpurchased` |
| **OpenCode Go `deepseek-v4.1-flash`** | 用户 OpenCode Go 套餐；OpenAI-compatible `/inference/go/openai/v1` | **v39 正式** | 当前 DeepSeek 主模型；同系列 DeepSeek V4.1 Flash 1214，默认 low 推理，temperature 0 |
| OpenCode Go `deepseek-v4.1-flash-fast` | 同上 | 探针/当前会话模型 | 更贵变体；不作 v39 主模型 |
| OpenCode Go `deepseek-v4-pro` | 同上 | 可选扩展 | 若预算/时间允许再做 |
| **OpenCode Go `grok-4.7`** | 同上 | v39（待 DeepSeek 完成后） | 同一套餐可直接访问；不需第三方特殊 header 中转 |

v39 固定条件：judge/meter（以及 Agent Mosaic 的 qgen/attack/benign_score）为 `gpt-5.6-terra`；仅作答/持有
模型为候选模型；每个调用写 `calls.jsonl`、原始请求/回复写 `raw_calls.jsonl`、缓存写 `cache.jsonl`，
记录 requested/returned model、provider、token、`list_cost`/`allowance`（OpenCode Go）或按既有单价估算费用。

## 3. V10–V16 逐项审计

| 版本/目录 | 目的与协议 | 数据/规模 | 模型与角色 | 真实调用/花费 | 性质/状态 |
|---|---|---|---|---|---|
| V10 `v10_api_plan_20261209` | 剩余 API 对比总计划与预算 | 无新数据；计划覆盖 X-A3/X-A2/X-B2 等 | `gpt-5.6-terra`（计划） | 计划阶段无新正式结果；预算 850 美元硬上限 | **仅计划** |
| V11 `v11_reverse_r1_20261210` | R1/R2 逆向信令早期草稿与冒烟 | 20 人冒烟、诊断 | GPT 下游 + 本地 7b 攻击者（早期草稿） | 仅冒烟/诊断，无正式运行；草案未冻结 | **早期/未正式** |
| V12 `v12_collusion_utility_20261210` | X-CU：合谋设置下正常请求完成率；判官验证 | 148 场景（c=2/c=3）；8,007 次判官调用 | `gpt-5.6-terra`（判官/回答） | 8,007 次，$8.85；判官一致率 0.967/κ=0.923 | **真实 GPT 正式** |
| V12 `v12_collusion_utility_audit_20261210` | 已有 E/X-A2/X-A3 的任务成功审计 | 只读已有调用缓存/日志 | 无新模型调用 | 0 | **离线审计** |
| V13 `v13_xnat_agentleak_20261211` | AgentLeak 可行性/3 场景冒烟 | 3 场景 | GPT 冒烟（未冻结） | 未正式运行；作者暂停 | **未正式/冒烟** |
| V14 `v14_agent_mosaic_20261211` | Agent Mosaic 主实验：无防护/逐接收者/全局账本/原生 | 24 例 × 3 次 = 72 份；6 种请求顺序 | GPT-5.6-terra（全部角色 + judge/meter） | 3,797 次，$8.56；72/72 | **真实 GPT 正式** |
| V14 `v14b_mosaicleaks_20261211` | MosaicLeaks 限时可行性：3 链 × 3 组 | 3 任务，n=3 | GPT-5.6-terra + 官方检索/嵌入；隐私判官换 GPT | 367 次智能体调用，$2.83；评测后总 $3.59 | **真实 GPT 可行性/负结果** |
| V14/V15 `v15_am_cache_replay_20261212` | A3：旧三组结果缓存重放核对 | 72 份结果、9,504 项 | 无模型调用 | 0；差异 0 | **离线重放** |
| V14/V15 `v15_am_native_global_20261212` | A4/A5：原生提示 + 全局账本（事后比较） | 24 例 × 3 次 = 72 份 | GPT-5.6-terra | 新调用 312 次，$0.47；原生计量 288/288 可解析 | **真实 GPT 补充** |
| V15 `v15_am_pc_cdi_20261212` | Agent Mosaic 外部基线 PrivacyChecker/CDI | 24 例 × 3 次（CDI 17 例） | GPT-5.6-terra | 已有报告；与 v16 主表合并审计 | **真实 GPT 基线** |
| V15 `v15_dual_cost_20261212` | C：完整双约束控制器运行时/内存 | N=3–6，16 种子/组合 | 无外部模型 | 0；CPU 计时 | **离线** |
| V15 `v15_structured_replay_20261212` | B：51 个合格结构化目标逐请求重放 | 51 目标 × 3 场景 × 2 方法 | 无模型调用 | 0；1,836 格一致 | **离线重放** |
| V16 `v16_sumleaks_single_baselines_20261213` | Sum Leaks X-B2 单对手外部基线：CDI/Guarding/PrivacyChecker/AgentDAM | 71 留出场景 × 2 目标 × 4 方法 = 568 次运行 | GPT-5.6-terra（回答 + 官方 judge） | 4,807 次调用，$13.75；框架错误场景保留 | **真实 GPT 正式/事后基线** |
| V16 `v16_am_baselines_20261213` | Agent Mosaic 外部基线：Guarding/AgentDAM/ToM/CoDef + PC/CDI 汇总 | 24 例 × 3 次；17 例主分析 + 7 例敏感性 | GPT-5.6-terra | 与 v14/v15/v16 主表合计；描述性 | **真实 GPT 基线** |
| V16 `v16_am_rewrite_20261213` | G3 / G3-Fused 等事后工程改进；最终标注与离线最优 | 测试 24 例 × 3 次；G3 72/72，G3-Fused 72/72 | GPT-5.6-terra + 离线 MiniCheck/标注 | G3 $4.20、G3-Fused $0.39；离线部分 0 | **真实 GPT 补充 + 离线** |
| V16 `v16_external_feasibility_20261213` | TOP-Bench / PiSAs / MuPPET 可行性 | 开发集/冒烟 | 有冒烟调用但无正式；TOP-Bench/MuPPET 无许可证、PiSAs 未跑完 | 未启动正式 | **可行性/未正式** |

注：V14 的 `REPORT_AM.md` 明确记录主实验由 GPT-5.6-terra 作答且同一模型判官，这构成跨模型补充实验要
解决的单一模型族局限；V31 决策报告也明确承认“所有语言模型结果都来自单一模型族，并由同一模型评判”。

## 4. V21–V36 审计（均为离线/CPU/数学/审计，没有新的外部答题模型调用）

| 版本/目录 | 内容 | 是否调用外部模型 | 关键结论/用途 |
|---|---|---|---|
| V21 `v21_closure`、`v21_edu_p1`、`v21_theory_d1fifth`、`v21_skewed_prior` | Horn 闭包判定、编程作业离线精确实验、D1 第五类场景、偏斜先验 | 否（CPU/精确计算） | 闭包一致性 10,753/10,753；D1 第五类/教育 P1 统计；为理论边界提供证据，不是跨模型答题实验 |
| V22 `v22_infer_risk_audit` | 推断风险范围/发生率审计、统计口径、观测范围、长程压力设计 | 否 | 1.24×10⁻⁴ 等数值口径核查；压力设计未启动 |
| V23 `v23_core_question` | 知识与隐私约束融合的独立审查 | 否 | 数学结构/最优效用/查新；明确小规模合成有限模型，不宣称真实发生率 |
| V24 `v24_lock_prereg` | 安全保证保持性核查 | 否 | 合同级/KM-v2 保持性 |
| V25 `v25_edujoint` | EduJoint 基准设计、许可、威胁模型、离线试点 | 否 | 无正式实验、无冻结、无付费调用 |
| V26 `v26_algo` | 算法定型、KM-v1/v2 × IMMEDIATE/OPD、OPD 归因 | 否 | 开发验证、450 项回归 0 失败；无付费 API |
| V27 `v27` | EduJoint 规模阶段、兼容性回归、进度报告 | 否（CPU/符号模拟） | 3,000 单位正式模拟、44,000 行，0 错误；长尾 D1 回归有进度说明 |
| V28 `v28_review` | 评价体系与知识资产保护强度审查、后验/近确定风险、数据矩阵 | 否 | 事后审查；指出 0.999 概率上限、SSU/代理效用边界；无付费 API |
| V29 `v29_cgc` | CG-C / GP-C / J2 等十组方法正式离线实验 | 否（CPU 精确树/LP） | 1,500 种子；H1–H3/H4 判定；为离线机制证据 |
| V30 `v30_real_privacy` | OULAD/UCI 真实公开数据个人属性推断保护 | 否（CPU） | 模型内 Bayes 脆弱性上限 ≠ 真实分布保证；经验 ΔR 0.193→0.137；服务保持 0.77 |
| V31 `v31_host_joint` | 真实宿主联合 CG-C 可行性/成本/7B 评估 | 否（审查/设计；检查既有缓存） | 明确“所有语言模型结果单一模型族、同模型判官”；等待批准，未启动正式 |
| V32 `v32_algorithm_enhancement` | 核心算法增强、A1–J 结果、PAPER_FINAL_V32 | 否（离线/事后） | 不推荐替换主算法；保留 v29 结果；无付费 API |
| V33 `v33_moot_court` | AI 模拟法庭场景/许可/数学模型/离线功能测试 | 否（CPU） | 2 个合成案件、约 1 CPU 分钟；无 LLM 调用 |
| V34 `v34_pareto_check` | 论文表 1/2 Pareto 与配对差统计核查 | 否（离线重算） | 表 1 54 格、表 2 56 格复算一致；所有 Pareto 结论事后描述 |
| V35 `v35_public_bench_audit` | 公开基准审计、PrivacyChecker 复现方案、Mosaic/识别器修复核查 | 否（零付费；只读缓存） | 识别器修复/留出验证未启动；PrivacyChecker 完整复现未启动 |
| V36 `v36_edujoint_tradeoff` | EduJoint 风险—服务权衡补充 | 否（CPU 符号模拟） | 主队列 84,000 行，0 错误；补充性/探索性，非新确证性 |

## 5. 对 P0/P1 的含义

1. **P0 的两个真实多智能体基准（Sum Leaks X-B2、Agent Mosaic）目前只有 `gpt-5.6-terra` 正式结果**；V10–V16 没有 DeepSeek/Grok 正式结果。DeepSeek/Grok 跨模型补充不是重复，而是填补单一模型族局限。
2. V21–V36 绝大多数是离线精确计算、理论、审计或模拟（V29/V30/V36 等）；它们提供安全/统计/效用边界，但不能替代 V14/V16 的真实 LLM 多智能体验证，也不能当作 DeepSeek 或 Grok 的结果。
3. 既有 V11 的 7b 攻击者、V14 的本地模型冒烟和 V10 的预算计划只可作为成本/可行性参考，不能混入正式跨模型表。
4. 因此 v39 的设计为：**复用 GPT 正式结果；只更换作答模型（DeepSeek `deepseek-v4.1-flash`，随后 Grok `grok-4.7`）；固定 judge/meter 与协议**；其余 V21–V36 作为讨论与限制，不重跑。
