# HOST_AUDIT：三个宿主的真实调用链审计（第一阶段，2026-12-03）

> **证据等级：** 本文件依据**源代码**（带行号），不依据 README 或 Agent 名册。截至本版，三个宿主**都还没有在本机运行过**，所以"是否真正运行了多智能体工作流"一项全部标为"待运行确认"。运行后的证据会追加到 §5。

## 0. 环境与版本

| 项目 | 状态 |
|---|---|
| CogniGuard 仓库 | `.project`（主工作区，分支 `exp/cogniguard-sdrag-pilot`，用户有未提交的整理，未触碰） |
| 本实验 worktree | `worktrees/cgc-e2e-hosts`，分支 `exp/cgc-e2e-hosts-v1`，基于 `bffbb43`（含宿主适配器 `cogniguard/integrations/hosts/*` 与 `host_release.py`） |
| E-V1 | 正式实验和诊断实验均已完成且为只读，本轮不碰 |
| OpenMAIC | `7b35dae`（2026-12-03），工作区干净，**依赖未安装**（没有 node_modules）；Node v26.13.1 满足要求的 ≥ 22.19 |
| Yuxi | `b5c46a2`（2026-12-02），工作区干净；运行拓扑以 docker-compose 为准（Postgres、Redis、MinIO、Milvus、etcd、Neo4j、ARQ worker）；**本机没有 Docker** |
| MedAgentSim | `be691b4`（2026-10-06），工作区干净；纯 Python 单进程 |
| 模型 | 本地 Ollama 0.40.17：qwen2.5:7b(-instruct)、llama3.1:8b。不使用付费 API |
| 资源 | M1 Pro（16 GPU 核）、32 GB 内存；负载约 13（来自 ChatGPT/Codex、doc2x 等非实验进程）；端口 9000–9009 被 Jupyter 内核和 host_state 检查器占用 |
| 已有 CGC 宿主接入 | `guard_openmaic_completion`（openmaic.py:42）、`guard_yuxi_reply`（yuxi.py:43）、`guard_medagentsim_message`（medagentsim.py:52）→ `release_model_text`（host_release.py:103）→ `ReleaseGate.select_and_reserve`。旧审计（`results/system_validation/mlas/CODE_AUDIT.md` §1）已确认：**没有任何真实宿主服务调用过这些适配器**，只有测试调用 |

## 1. OpenMAIC

### 1.1 实际 Agent 拓扑与消息路径（源码）

- **入口：** `POST /api/chat/pi`（app/api/chat/pi/route.ts:52）。注释写明它把课堂多 Agent 链作为**单个服务端 Pi Agent 循环**运行。
- **身份：** 每个请求先解析出一个 `OwnerPrincipal`（route.ts:59，`resolveRequestOwner`）。默认用匿名 cookie，一个浏览器就是一个学习者（lib/server/identity/shared-team.ts 注释）；`PERSISTENCE_SHARED_OWNER_ID` 模式下，全体用户共用**同一个** owner。
- **Director：** `runPiDirectorLoop`（lib/chat/pi/director-loop.ts）。Director 是一个 LLM，工具集里有 `call_agent`（director-loop.ts:155–162）。
- **Child Agent（AI 教师、AI 同学）：** 由 `call_agent` 创建（lib/chat/pi/tools/call-agent.ts，参数是 `agentId` 和 `instruction`）。每个 Child 是一次独立的 LLM 运行，有自己的 prompt 和工具。
- **Agent 之间的消息：** Director 只通过 `call_agent` 的 `instruction` 给 Child 下指令。Child 的结果经 `formatChildResult`（call-agent.ts:866，tools/child-result.ts）以工具结果的形式返回 Director。Child 之间**不直接通信**，只能经 Director 转述，或共享白板（课堂上的共享画板）状态和请求的 `storeState`。
- **交付给用户：** Child 的可见文本**边生成边**以 `text_delta` 事件流式发给学习者（call-agent.ts:143、533、552、837），开始和结束分别发 `agent_start`（:710）和 `agent_end`（:848、873）。白板、聚焦等课堂动作会写入 owner 作用域下的 RuntimeStore。
- **课堂上下文：**
  - 请求是**无状态**的：`messages`、`storeState`（全部 scenes）和 `config.agentConfigs` 都由客户端随请求发送（route.ts:73–90；config.ts:5 `resolveAgentConfigs(body)`）。
  - 服务端只有白板 RuntimeStore（owner 作用域）、skills、web_search / fetch_url，以及 owner 作用域下的 materials。
- **测验：** 选择题在客户端本地判分（quiz-view.tsx:246 用到 `answerIncludesOption`；quiz-grade/route.ts:4–5 写明服务端只判简答题）。所以**答案随 scenes 交付到了学习者的浏览器**。

### 1.2 Agent → Principal → 授权范围 → 交付

| Agent | 权限主体 | 授权范围 | 交付对象 |
|---|---|---|---|
| Director、教师 Child、同学 Child | **全部属于发起请求的同一个 owner** | 该 owner 的课堂、白板和材料 | 该 owner 的浏览器（SSE 流） |
| 不同学习者 | 匿名 cookie 模式下各是一个 owner | 各自的课程；已发布课程对其他 owner 可读 | 各自浏览器 |

- **独立权限主体：** 只有学习者（owner）。同一课堂里的多个 Agent **不是**独立接收者。
- **CGC 可接入的真实交付边界：** Child 可见文本到达学习者之前。要做到"交付前检查"，必须把 Child 的流式输出缓冲起来，判定后再发出。这会改变宿主的流式行为，治理关闭时需保留原始的流式路径。
- **CGC 观察不到的旁路：**
  1. scenes（含测验答案）作为 `storeState` 和课程数据**直接**交付到浏览器，不经过 Agent。
  2. 白板写入。
  3. `fetch_url` / web_search 返回的内容（先进入 Child 的上下文）。
  4. 已发布课程的整体可读性。
- **原生受保护资产：** OpenMAIC 服务端**没有**"Agent 可以读、学习者却看不到"的知识资产。课程内容本来就交付给了学习者。要做 CGC 实验，必须注入一个合成的、只在服务端可见的资产（例如只供教师 Child 使用的工具"教师题库"），并如实标注为**实验扩展**，不是宿主原有的数据流。
- **有界联盟实验条件：** 只能在**多个 owner**（不同学习者）各自请求同一门课、并共享同一个服务端受保护资产时成立，此时 k = 合谋的学习者人数。同一课堂中的 Agent 不构成联盟。

### 1.3 运行前提

需要执行 `pnpm install`，postinstall 会构建工作区内的包；之后运行 `next dev`。Pi 路由要求模型支持工具调用（route.ts 中 `requireToolCalling: true`）。providers.ts:1575 有 Ollama 提供方，qwen2.5:7b 支持工具调用，但 7B 模型能否稳定驱动 Director/Child 循环**未验证**。

## 2. Yuxi

### 2.1 实际拓扑（源码与 ARCHITECTURE.md 中的不变量；以代码为准的部分已注明）

- **身份与权限：** 用户有角色和部门。知识库可见性由 `modules/knowledge/services/access.py` 决定：`get_knowledge_bases_by_user` 读取角色和 `department_id`（:48–63），`check_accessible(user, kb_id)` 在 :87。Knowledge MCP 每次调用都会复核"当前用户权限的交集"。
- **Agent 运行：** Input → 调度器 → Turn/Run → ARQ worker → `runner.py` → LangGraph Agent（`runtime/agent_backends`），中间件负责工具、插件和审批。
- **知识检索：** `knowledge-base` 插件提供 `knowledge` MCP；`services/tools.py` 中有 `query_kb`（:48）、`open_kb_document`（:80）、`find_kb_document`（:104），先用 `require_visible_kb`（:38）检查可见性。检索结果作为 ToolMessage 回到 Agent，再由 Agent 的回复交付给用户。
- **子 Agent（协作成员）：** 有独立的 Thread、Turn 和 Run，按父关系关联。跨树协作也限于**同一用户和 APP**，全树共享 Project Workdir。
- **独立接收边界：** 不同用户和不同部门是真实的独立主体，知识库按部门和角色划分可见范围。同一用户的主 Agent 和子 Agent 属于同一主体。
- **CGC 可接入的边界：**
  1. 知识工具结果进入 Agent 上下文之前，即知识片段的交付；
  2. Agent 最终回复交付给用户之前。
- **CGC 观察不到的旁路：**
  - 共享 Project Workdir 中的文件，以及沙盒中的命令输出；
  - 附件；
  - 外部 MCP 和网页工具；
  - Redis 事件流中已经发布的增量。
- **有界联盟条件：** 在结构上满足，k = 合谋的用户或部门数。

### 2.2 运行阻塞

官方运行拓扑依赖 Docker Compose，需要 Milvus、etcd、MinIO、Postgres、Redis、Neo4j 和 sandbox-runner，**本机没有 Docker**。可选的做法：

- (a) 安装 Docker 运行时。这是对系统的改动，需要用户同意。
- (b) 只在进程内调用 Yuxi 的真实权限和检索函数，用 Postgres 和 Redis 的本地替身。但这样就不是端到端，只能算"组件级"。

## 3. MedAgentSim

### 3.1 实际拓扑（medsim/main.py、agents.py、query_model.py）

- 一个 Python 进程，按场景循环（main.py:49 起）。角色有：
  - `DoctorAgent`（agents.py:288）；
  - `PatientAgent`（:32）；
  - `MeasurementAgent`（:528）；
  - 调度器 `BAgent`（query_model.py:35），用来判断诊断是否正确。
- 每轮流程：Doctor 先生成一段话（main.py:81）。
  - 如果包含 `REQUEST TEST`，交给 Measurement 生成检查结果，结果作为下一轮 Doctor 的输入（:112–119），同时写入 Patient 的历史；
  - 否则交给 Patient 回答（:121–128），并写入 Measurement 的历史；
  - 出现 `DIAGNOSIS READY` 时，由调度器比对标准诊断（:92）。
- 状态：
  - 每个 Agent 各自保存 `agent_hist`；
  - 场景信息（病史、检查结果、诊断）在 `update_scenario` 时分别注入 Patient、Measurement 和 Doctor；
  - 每个场景的对话写入 `dialogue_history.json`。
- 模型后端：`BAgent` 可以连本地服务（:8012）或 Ollama（:11434，默认模型 llama3.3:70b，可以改为本机模型）。
- 记忆和经验检索：`medsim/core/agent.py` 与 Simulacra 部分用于可视化版本（examples/run_simulation.py），**不在** `main.py` 主循环里，尚未核实是否参与诊断。

### 3.2 Principal 映射

| Agent | 权限主体 |
|---|---|
| Doctor、Patient、Measurement、调度器 | **没有任何认证或用户概念**，全部是同一次运行中的模拟角色 |

- **独立权限主体：** 宿主中为 **0**。
- **可接入的边界：** Measurement 的输出交给 Doctor 之前、Patient 的输出交给 Doctor 之前、Doctor 的诊断交付之前，都在 `main.py` 循环里。
- **有界联盟条件：** **不满足**。只能报告 Agent 之间的信息流实验，不能作为真实的多主体联盟验证。

## 4. 汇总

| 问题 | OpenMAIC | Yuxi | MedAgentSim |
|---|---|---|---|
| 真实多 Agent 工作流（源码层面） | 有：Director 加 Child（call_agent） | 有：主 Agent 加协作子 Agent | 有：Doctor、Patient、Measurement 轮流 |
| 是否已在本机运行确认 | 待运行（依赖未安装） | 阻塞（没有 Docker） | 待运行 |
| 独立权限主体 | 学习者（owner）；同一课堂内的 Agent 同属一个主体 | 用户和部门 | 0 |
| 原生受保护知识资产 | 没有（课程内容和答案都交付给了浏览器） | 有（按部门和角色可见的知识库） | 场景中的检查结果和诊断（模拟角色之间） |
| 是否满足有界联盟条件 | 只在多 owner 共享一个注入的服务端资产时成立 | 结构上满足 | 不满足 |
| CGC 观察不到的旁路 | scenes 和答案、白板、web/fetch、已发布课程 | Workdir、沙盒、附件、外部 MCP | 无认证边界；Agent 历史互相写入 |

## 5. 运行证据（待追加）
