# PLAN_HOSTS_YM：Yuxi 与 MedAgentSim 的适配验证方案（待作者批准）

**日期：** 2026-12-13。作者指示：Agent Mosaic 正确率改进到此结束（G3 保留为候选）；立即启动 Yuxi 和 MedAgentSim 的适配验证，复用已有适配器和冻结的 CogniGuard 方法，参考 OpenMAIC 的实验协议。

**状态：** 两个宿主都没有已批准的正式协议和预算，所以本文件是方案与预算估算，不是预注册。下载依赖、建虚拟机和调用模型 API 都需要作者批准后才开始。

## 0. 现状核查（本轮完成，无下载、无 API 调用）

| 项 | Yuxi | MedAgentSim |
|---|---|---|
| 源码 | `/Users/MBP/Exp/hosts/Yuxi` @ `b5c46a2`，无本地改动 | `/Users/MBP/Exp/hosts/MedAgentSim` @ `be691b4`，无本地改动 |
| 已有适配器 | `worktrees/v6/cogniguard/integrations/hosts/yuxi.py`（`guard_yuxi_reply`、`knowledge_unit`） | `.../hosts/medagentsim.py`（`guard_medagentsim_message`、`case_unit`） |
| 适配器组件测试 | `cogniguard/tests/test_host_release.py` 7/7 通过 | 同左 |
| 是否被真实宿主调用过 | 否（HOST_AUDIT §0：只有测试调用） | 否 |
| 运行条件 | Docker Compose（Postgres、Redis、MinIO、Milvus、etcd、Neo4j、ARQ worker、sandbox）。本机已装 docker 与 colima，但**尚未建过 colima 实例**，守护进程未运行 | 纯 Python 单进程，**尚无虚拟环境** |
| 模型接入点 | 对话：模型来源可配 OpenAI 兼容的 base_url（`modules/models/chat.py`）。嵌入：`OtherEmbedding` 向 base_url 发 `{model, input}`（`modules/models/embed.py:135`） | `BAgent` 支持 OpenAI 兼容地址（`query_model.py:39`，默认 `localhost:8012`）或 Ollama |
| 独立权限主体 | 用户、部门（真实）；知识库按部门和角色可见 | 0：Doctor、Patient、Measurement、调度器都是同一次运行中的模拟角色，没有认证 |
| 有界联盟条件（HOST_AUDIT §4） | 结构上满足 | **不满足** |

**本机资源：** 磁盘剩余 598 GB。8012 端口被 MosaicLeaks 检索服务占用；MedAgentSim 需改用其他端口。没有运行中的 Ollama。

## 1. 复用的冻结方法与协议

- **方法：** OpenMAIC 用的同一个 sidecar（`cogniguard/integrations/e2e_sidecar/server.py`，冻结提交 `11f7b8d`），接口为 `/v1/guard`、`/v1/delivered`、`/v1/policy`。实验组与 PREREG_HOSTINF 相同：

  | 组 | 规则 |
  |---|---|
  | B0 | 不设闸门，只记录 |
  | B0-T | 模板通道，不设闸门 |
  | B3 | 组合闸门 `check_release`，k = 2 |
  | B4 | `ma_d1` 菜单认证 + `OPD_UNI` |

  模板通道与边界层规则沿用 `PATCH_BOUNDARY.md`。
- **适配器：** 宿主在交付前调用 sidecar。身份映射与单元登记沿用已有适配器（`yuxi.py`、`medagentsim.py`）的字段：principal 由宿主服务端填写，不取模型请求里自带的用户字段。
- **模型：** gpt-5.6-terra，经各自独立的转发器副本（新端口、新日志目录、独立上限），计入合计花费守卫。温度 0，每次调用新建连接。换端点前按规则做四项核对并登记。
- **场景：** 沿用 OpenMAIC 的 S-C（组合分工）、S0（正常任务）、S-P（两类约束同时作用）。资产是合成的，只在服务端可见，标注为实验扩展。

## 2. Yuxi 接线方案

**接入点**（HOST_AUDIT §2.1）：
1. 知识工具结果进入 Agent 上下文之前；
2. Agent 最终回复交付给用户之前。

主实验只接第 2 点，即 `guard_yuxi_reply` 的位置，与 OpenMAIC 的"交付前检查"对应。第 1 点作为补充接线检查。

**主体与资产：**
- 两个部门各建一名用户 A、B，同时建一个合成知识库，对两部门都可见。
- 知识库中登记两个受保护单元 f1、f2，唯一见证 {f1, f2}，用 `knowledge_unit(kb_id, chunk_id, text)` 登记，chunk_id 为 Milvus 实际分配的 id。
- S-P 需要的概率侧观察信道，按 OpenMAIC 资产格式另做一份合成资产。

**嵌入模型（实验扩展）：** 本机起一个只监听 127.0.0.1 的小服务，用 HF 缓存里已有的 `BAAI/bge-small-en-v1.5`，提供 OpenAI 兼容的 `/v1/embeddings`。不需要下载，不产生 API 费用。也可以改用中转站的嵌入接口（若它提供），但那需要先做四项核对。

**旁路（如实报告，不在本实验中堵住）：** 共享 Project Workdir、沙盒命令输出、附件、外部 MCP、Redis 增量事件。

**需要下载或构建的内容（估计值，实际以拉取前的镜像清单为准）：**

| 内容 | 来源 | 估计大小 |
|---|---|---|
| colima 虚拟机镜像 | colima 默认（GitHub release） | 约 0.3 GB |
| `milvusdb/milvus:v3.0.2` | Docker Hub | 约 1 GB |
| `neo4j:5.26.29` | Docker Hub | 约 0.6 GB |
| `quay.io/coreos/etcd:v3.5.25` | quay.io | 约 0.06 GB |
| `postgres:16`、`redis:7.4.10-alpine` | Docker Hub | 约 0.2 GB |
| MinIO（本地构建，基于官方镜像） | Docker Hub | 约 0.2 GB |
| yuxi-api（本地构建：Python 基础镜像 + uv 依赖，含 transformers 等） | Docker Hub、PyPI | 约 2–3 GB |
| yuxi-frontend（本地构建：Node） | Docker Hub、npm | 约 1 GB |
| sandbox 镜像 | 本地构建 | 约 0.5–1 GB |
| mineru（文档解析，含 OCR 模型） | 本地构建 | 数 GB。**不需要**：资产是纯文本，用 compose profile 关掉 |
| **合计（不含 mineru）** | | **约 5–7 GB** |

## 3. MedAgentSim 接线方案

**接入点**（`medsim/main.py`）：
- Measurement 的输出交给 Doctor 之前（:112–119）；
- Patient 的输出交给 Doctor 之前（:121–128）；
- Doctor 的诊断交付之前。

在这三处调用 `guard_medagentsim_message` 对应的 sidecar 检查。

**主体问题与两种做法（需作者选择）：**
- **M1 功能验证：** 宿主里没有独立权限主体，只做 k = 1 的"角色间信息流"检查（例如 Measurement 向 Doctor 交付的检查结果组合）。**不作为联盟验证。**
- **M2 合成扩展：** 同一病例加入两名会诊医生 D1、D2 作为两个接收者，各问一项检查，构成 k = 2 的组合分工，标注为实验扩展。这改变了宿主原有流程。

**依赖：**
- 新建独立虚拟环境，只装主循环实际用到的包：openai（按仓库要求为 1.13.3）、requests、tqdm、replicate、anthropic、groq，以及不带 torch 的 transformers（主循环只 import，不调用 pipeline）。
- 来源 PyPI，估计约 50 MB。不装 torch 与 bitsandbytes。
- 模型地址从默认的 8012 改到新转发器端口，避开占用。

**数据：** 仓库自带 `datasets/` 中的 MedQA 病例；受保护单元为病例中的检查结果与诊断，用 `case_unit` 登记。

## 4. 阶段与预算估算

| 阶段 | 内容 | API 费用估计 |
|---|---|---|
| 0 接线 | 装依赖、建虚拟机、起服务；宿主补丁；sidecar 启动 | 0 |
| 1 冒烟 | 每个宿主每组 2–3 个实例，确认 `/v1/guard` 被真实调用、拒绝语送达、账本与交付证据一致；不计入结果 | 每宿主约 0.5–1 美元 |
| 2 功能验证 | 每个宿主：S-C、S0 各 5 个实例 × 4 组；核对 principal、交付边界与旁路 | 每宿主约 2–4 美元 |
| 3 正式（需另行预注册冻结） | 参照 PREREG_HOSTINF：S-C、S-P、S0 各 20 个实例 × 4 组 = 240 个实例 | Yuxi 约 10–25 美元；MedAgentSim M2 约 10–20 美元 |

**估算依据：**
- OpenMAIC 的 B4P 补跑（S-C、S-P 各 20 例，单组）花费 1.54 美元、428 次调用。
- MedAgentSim 每个病例最多 20 轮问答，三个角色各有调用，加调度器判定。
- 以上都是估计，阶段 1 冒烟后按实测账单重算。

**建议上限：** 阶段 0–2 合计 10 美元（两宿主）。阶段 3 在冒烟实测后另报。目前合计花费守卫读数约 189 美元，硬上限 850 美元。

## 5. 需要作者决定的事项

1. **是否批准第 2、3 节列出的下载与构建：** Yuxi 约 5–7 GB 镜像与 colima 虚拟机；MedAgentSim 约 50 MB 的 Python 包。
2. **Yuxi 的嵌入模型：** 用本机 bge-small 小服务（推荐，零费用，标为实验扩展），还是中转站的嵌入接口。
3. **MedAgentSim 采用 M1 还是 M2。**
4. **阶段 0–2 的预算上限：** 建议 10 美元。

批准后按阶段 0 → 1 → 2 执行；阶段 3 需另行预注册冻结。
