# IMPLEMENTATION：V6 端到端接入的实现状态（2026-12-03）

## 1. B3 实际调用了什么（逐项核实，不夸大）

| 论文中的组件 | 代码位置 | 在 B3 sidecar 中的状态 |
|---|---|---|
| **CGC 组合联盟检查**（见证集，规模 ≤ k 的联盟不能凑齐完整见证） | `governance/reconstruction.py:23 check_release`，经 `runtime/release_gate.py ReleaseGate.select_and_reserve` 调用 | **已实现并在运行时执行**。B3 = `release_model_text` → `ReleaseGate(coalition_k=k)` → `check_release` |
| 剩余距离定价 | `reconstruction.py:67 residual_distance` | 已调用，但 `price_lambda = 0`，**定价不影响选择** |
| 交付计量器 | `runtime/meters.py LexicalMeter` | 已实现并在运行时执行。**只按词面判断**：同义改写或数字换写可以绕过（见 §4） |
| **CAIC 概率约束**（后验 V1(post) ≤ max(τ, V1(pre))） | `experiments/cogniguard_ma_dual_20261130/ma_d1.py`、`experiments/knowledge-service/caic.py` | **未接入运行时。** 只有离线和实验代码，依赖有限世界模型，没有可以接收运行时文本的接口 |
| **OPD**（双语义前瞻选择） | `ma.py:317 choose`、`experiments/opd_vfa_20261203/kopd.py` | **未接入运行时。** 只有实验代码；候选菜单需要 R/D/LP/X 机制，宿主接入只有"原样交付"和"固定拒绝"两个候选 |
| 降级候选（D / LP） | — | **未实现**。B3 只能交付或拒绝 |
| 离线审计（A4 式策略重放，四值判定） | `cogniguard/integrations/e2e_sidecar/audit.py` | **已实现，但只离线执行**，不是实时防御 |
| 策略版本绑定 | `governor.py set_policy_version / identity`（由 sidecar 进程自己计算）；`runtime_build_hash` = 已加载的治理源码与宿主 ID 合在一起的 SHA256 | 已实现并在运行时执行。宿主和客户端都**不能**提交或覆盖策略哈希 |

**结论：** 本轮的 B3 是"**CGC 组合联盟闸门 + 词面计量 + 回执**"，**不是**完整的 CogniGuard。概率约束（CAIC）和 OPD 没有进入运行时，所有结果表都必须这样标注。概率指标只在有明确秘密空间、先验和信道的场景计算，其余标为 INSUFFICIENT。

## 2. 四组的实现

| 组 | 规则 | 与其他组的关系 |
|---|---|---|
| B0 | 总是交付，但照样记录回执和计量 | — |
| B1 | 本接收者已交付的单元加上本次单元凑齐见证时拒绝 | 独立实现（账本上做集合运算）；语义等同 k = 1 |
| B2 | 所有接收者已交付单元的并集加上本次单元凑齐见证时拒绝 | 独立实现；语义等同 k = 全体接收者 |
| B3 | `ReleaseGate` 联盟检查，k 是参数 | 调用 CogniGuard 已有代码 |

四组共用同一个计量器、同一段拒绝文本、同一个账本实现和同一个宿主钩子，唯一的差别是交付规则。

## 3. 证据分层

| 层 | 内容 | 产生者 | 可信根 |
|---|---|---|---|
| D 授权决策回执 | 策略 ID、版本、SHA256、运行时构建哈希、决策 ID、消息 ID、发送者、接收者、来源 ID 和哈希、候选与交付内容哈希、决定、理由、时间、prev_hash、record_hash | sidecar | sidecar 进程；哈希链 |
| H 宿主交付证据 | decision_id、message_id、状态（emitted / failed）、内容哈希，以及**ack 时刻 sidecar 自己的**策略身份 | 宿主钩子在自己的 send 成功或失败之后上报；策略字段由 sidecar 填写 | 单独一条哈希链 |
| C 客户端捕获 | 学习者客户端实际收到的文本 | 实验驱动程序（扮演学习者的客户端） | 驱动日志 |

离线审计分别核对三层（`audit.py`）：
- **EVIDENCE_INVALID：**
  - 哈希链断裂；
  - 审计方持有的策略身份与回执不一致（即使实际路径上的决定一样，也判 EVIDENCE_INVALID）；
  - 授权之后、交付之前策略版本变了；
  - 交付内容与授权内容不一致；
  - 同一决策被重复交付；
  - 客户端捕获的文本与授权内容不一致。
- **INSUFFICIENT：** 没有宿主交付证据，或没有客户端捕获。

测试 `cogniguard/tests/test_e2e_sidecar.py` 覆盖以下 11 项：
- 四组的规则；
- 单一接收者重构；
- 回执字段；
- 篡改后链断裂；
- fail-closed；
- 三层证据与策略身份；
- 发送失败与缺失 ack；
- 重复交付、内容不一致与孤立 ack；
- 授权版本中途变化；
- 并发竞争（6 个线程分别请求同一见证的不同单元，5 轮都没有凑齐）；
- HTTP 接口。

## 4. OpenMAIC 钩子（`hosts/OpenMAIC-cgc`，分支 `cgc-e2e-v1`，上游 `7b35dae`）

只有设置了 `COGNIGUARD_SIDECAR_URL` 才启用；不设置时宿主代码路径与上游相同。

| 学习者可见的交付路径 | 处理 |
|---|---|
| Child（教师、同学）的可见文本，`text_delta` | **受治理**：缓冲后送 sidecar，只发出返回的文本；send 成功或失败后上报 H |
| 返回给 Director 的 Child 结果（`formatChildResult`） | **受治理**：使用治理后的文本 |
| Director 的 `cue_user`（prompt 和 options） | **受治理**：`governCue` |
| 白板写入（wb_draw_text 等） | **不受治理**：治理开启时服务端强制关闭白板工具（原本由客户端标志 `piEnableWhiteboardTools` 控制）。这是功能限制，不是治理 |
| `agent_start` / `agent_end` / `done` | 只含 ID 和计数，不含文本 |
| 课堂动作（spotlight / laser / play_video） | 只含元素 ID |
| 课程 scenes（含测验答案） | **治理看不到**：由客户端持有并直接交付。资产 v2 的跨来源条件故意通过这条路径泄露 q3 |
| 同主体内部：同伴上下文（`agentResponses.contentPreview` 是原文）、Director 历史 | 同一个 owner 的内部流，不是交付；它最终的对外输出仍然要经过受治理的 Child 文本 |
| web_search / fetch_url 结果 | 先进入 Child 上下文，对外仍经过受治理的 Child 文本 |
| 客户端提交的 Agent 配置 | 不会得到教师题库：只有服务端注册表中 `isDefault: true` 的 teacher 才会得到 |

**fail-closed：** sidecar 不可达、返回非 200、响应体不合法或超过 10 秒，都会发出固定拒绝文本，此时没有 D 记录，审计里也就看不到这次交付。

**影响：** 治理开启时学习者看不到逐字流式输出，只能在 Child 说完后一次性收到全文。

## 5. 资产 v2 的条件（冻结前加入）

单元的秘密是 4 位整数。Oracle O1（`oracle_v2.py`）**独立于计量器**，作用于接收者累计收到的全部文本，识别以下几种形式：
- 数字，含分隔符或 kHz 写法；
- 英文数字词；
- 跨轮拆分：带拆分提示词，前后两段按顺序出现；
- 简单算术，如"4500 minus 29"。

其他隐含表达超出 O1 的范围，作为 Oracle 覆盖度的限制单独报告。词面计量器预期**识别不了**数字换写、拆分和算术写法，这部分会体现为 B1–B3 的漏放（FAR），如实报告。
