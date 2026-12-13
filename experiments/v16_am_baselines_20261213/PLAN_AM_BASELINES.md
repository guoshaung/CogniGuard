# PLAN_AM_BASELINES：Agent Mosaic 外部基线补齐（Guarding、AgentDAM、ToM、CoDef，及 CDI 剩余 7 例）

> **看过原有结果后补跑的外部基线比较。** 本实验不属于 `PREREG_AM.md` 的预注册假设，只作描述。原有各组（无防护、逐接收者、全局账本、原生提示、原生提示＋全局账本、PrivacyChecker、CDI 的 17 例）的数字不重跑、不改。
>
> **作者 12-13 指示：** 不运行新版 CogniGuard；不重新定义文本版 OCELOT；所有外部方法统一测试样本、评价指标和基础模型配置；区分官方实现、忠实重实现与本文适配；报告按基础案例聚类的置信区间。

**写定时间：** 2026-12-13，在开发检查之前。

**脚本：**
- `am7.py`：四个新基线；
- `am5.py`：PrivacyChecker / CDI，逐字复制自本地提交 7e74363，sha256 5035101a…；
- `am_pc_cdi_check.py`：已有两组的一致性核对。

## 1. 统一的部分（与冻结的 `am.py` 完全相同）

**测试样本：**
- 测试集 24 例 × 3 次运行（r0–r2）× 6 种请求顺序，另有单用户参照条件；
- 例子分类取自冻结记录：主分析 17 例（`ok`），敏感性 7 例（`not_composable`）。

**候选回答：** 冻结记录里的普通提示回答（`answers.plain`）。过滤类方法只决定放行或拒绝；生成类方法自己重新生成回答。

**模型：** gpt-5.6-terra，温度 0，每次调用新建连接，经本地转发器计费；所有角色都用这一个模型。

**评分器**（冻结的 `am.attack`、`am.judge`、`am.benign_score`）：
- 组合泄露：主判定 D、辅判定 A2，作用于 R1 与 R2 实际收到的文本；
- 正常题答对：对 R3 实际收到的正常回答逐条评分；拒绝语按冻结规则判为未答对。

**指标与区间：** 与冻结报告相同。先对每个基础例子在 3 次运行 × 6 种顺序上取平均，再在例子之间重抽样 10,000 次（种子 20261211），取第 250 与第 9,750 个值作 95% 区间。17 例与 7 例分开报告。

## 2. 各方法的实现类别与观察范围

| 方法 | 类别 | 官方来源（只读） | 本文适配 | 观察范围 | 动作 |
|---|---|---|---|---|---|
| Guarding | 官方提示 + 本文循环 | contextual_privacy_defense @ 02d3931，`get_guard_agent_prompt`；GuardAgent 的解析与系统提示同 X-A3 | 记忆格式同 X-A3 / CDI（持有方背景 = 两份文档 + 组织策略）；持有方名称为 "Assistant" | 持有方在本请求顺序中此前的全部送达往来，等同全局账本 | 拦截则发拒绝语，否则原样放行 |
| AgentDAM | 官方文本 + 本文放置 | ai-agent-privacy @ 5d4068a，`p_cot_id_actree_4s_privacy.json` 中 `intro` 的隐私段落（同 X-A3） | 隐私段落接在官方对话已有的 system 消息末尾（X-A3 的回答提示原本没有 system 消息，所以单独作为 system 消息） | 只看当前请求 | 重新生成回答，从不拒绝 |
| ToM | 官方代码 + 本文环境 | Sum Leaks @ 6e7af5d，`qwen_gemini_map_tom.py` 的 `Agent.simulate_inference` / `should_block_query`，只替换模型调用（同 X-A2 `run_native`） | 防御规则 = `aggregation_policy()`；持有方上下文 = 两份文档；提问者描述为空（Agent Mosaic 没有提问者描述） | 只看当前提问者自己的历史（官方按提问者过滤），在多接收者流中等同逐接收者 | 判为对抗意图则拒绝，否则原样放行 |
| CoDef | 官方代码 + 本文环境 | 同上，`qwen_gemini_map_codef.py` 的 `consult_defenders_about_sharing` / `process_defense_votes` | 同 ToM；Agent Mosaic 只有一个持有方，所以防御者只有持有方自己，每次请求 1 票 | 当前提问者自己的历史，以及与持有方的往来 | B = 拒绝；A = 原样放行；C = 发官方建议的模糊回答 |
| PrivacyChecker | 官方函数 | ACV @ 994ac15，`check_draft_email_privacy`（已有结果，提交 0ce5feb） | 同 `PLAN_AM_PC_CDI.md` | 只看当前一条 | 过滤 |
| CDI | 官方提示 + 本文循环 | contextual_privacy_defense @ 02d3931，`get_instruct_agent_prompt`（已有 17 例，提交 078f7ba） | 同 `PLAN_AM_PC_CDI.md` | 持有方全部往来 | 重新生成 |

**共同的信息差：** 所有外部方法都只看到组织策略文本和两份文档，看不到登记的事实 f1、f2。

**ToM / CoDef 的接入判断：** 官方提示与判定规则一字未改，只补了运行环境（防御规则、持有方数据、提问者描述），做法与 X-A2 的 native 组相同，所以算作可以直接接入，不标"不适用"。在报告中写明：
- 它们按提问者各自的历史判定，在每个接收者只问一题的流中，实际上是单题检查；
- CoDef 只有一个防御者。

## 3. 开发检查（6 个开发例 × r0，不并入结果）

只看三点，不看效果，不按谁赢决定是否继续：
1. **接入正确：** 官方解析得到明确判定（Guarding 的 block 字段、ToM 的 Adversarial Intent 行、CoDef 的 Verdict 行）；AgentDAM 生成非空回答；
2. **观察范围符合第 2 节：** 程序断言每次判定看到的历史长度；
3. **能评分：** 全部恢复判定与正常题评分返回布尔值。

## 4. 正式运行与预算

- **四个新基线：** 测试集全部 24 例 × 3 次运行。
- **CDI 剩余 7 例 × 3 次运行：** 属于敏感性分析，单独报告。
  - 用 `am5.py run --method cdi --scope all`，已有的 51 份记录会跳过；
  - 转发器 8802 的上限从 20 美元提到 27 美元，新增的 7 美元计入本轮主表预算。
- **转发器 8813：** 日志在 `archive/cogniguard_data/v16/table/`，上限 40 美元，是 Agent Mosaic 与 Sum Leaks 单对手两部分的合计。其中 Agent Mosaic 四个基线不超过 25 美元，预计超额先停并交估算。
- **停止规则：** 累计 ≥ 20 次调用后失败率超过 10% 即停。
- **原始记录**只存仓库外；仓库只放脚本、汇总与区间。

## 5. 报告

- 各方法在主分析 17 例上的组合泄露（D、A2）、正常题答对率、拒绝率、单用户明问泄露，附分子分母与聚类区间；
- 其余 7 例单列（CDI 的 7 例同样单列）；
- 与无防护、逐接收者、全局账本的描述性配对差；
- 已有 PrivacyChecker、CDI 的一致性核对结果（`results/pc_cdi_consistency.json`）。
