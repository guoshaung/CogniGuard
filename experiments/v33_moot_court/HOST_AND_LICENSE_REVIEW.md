# HOST_AND_LICENSE_REVIEW：开源宿主与许可核查

2026-12-21。由只读子代理浅克隆到会话临时目录后静态阅读。**没有执行任何仓库代码**，没有下载模型权重或大型数据。

本文中“未核实”的项在正式采用前必须再查。“无 LICENSE”一律按默认著作权处理：不得复制、修改后再分发。

## 1. 作者点名的三个项目

### 1.1 AI-Assisted Moot Courts（Princeton POLARIS）

| 项 | 核查结果 |
|---|---|
| 论文 | Zhang, Nadeem, Zheng, Stammbach, Henderson，CSLAW '26（ACM），arXiv 2603.04718（2026-03-05），论文本身 CC BY 4.0 |
| 任务 | 给美国最高法院口头辩论生成“特定大法官的下一句提问”。测试集为 2024 年上半年的 62 个案件、168 个辩论段落 |
| 代码 | https://github.com/princeton-polaris-lab/ai-assisted-moot-courts ，约 1,300 行，8 个 Hydra 脚本 |
| 多智能体 | **否**。每次单次调用，输入为静态真实庭审记录，输出下一句；没有对话循环，没有学生或辩护人交互。论文中的 agentic 模拟器代码**不在仓库**（配置引用了 `*_AGENT` 结果，但没有实现） |
| 法官建模 | 9 位大法官，每人一段静态文字档案，放进 system prompt（`utils/prompt_utils.py`、`models/base.py`） |
| 提示策略 | `prompts/question_generation.py`：SCOTUS_DEFAULT / PROFILE / 1L_PROF / MOOT_COURT / JOB_INTERVIEW |
| 数据 | HF `ai-law-society-lab/oral-args-data-and-results`，数据卡为 CC BY 4.0。来源是 Oyez API 与第三方抓取，共 2,488 份庭审记录。单个 .db 文件 174–253 MB（未下载）。上游 Oyez 条款未核实 |
| 评价 | 两层：真实性（对抗测试中的顺从、人工两两偏好）与教学有用性（议题召回、问题类型分布、谬误、语气）。多数指标由 LLM 裁判，经 144 条人工标注校准，选用 Qwen3-32B |
| 模型接口 | vllm、sglang、Portkey（写死 gpt-5）、gemini；没有 base_url，Ollama 不支持。改成 OpenAI 兼容网关约 10 行。本地需 vLLM 与 GPU，配置默认提交 SLURM |
| 许可 | **代码无 LICENSE**（`licenseInfo = null`） |
| 维护 | 5 个 commit，最后一次 2026-06-12；2 星，0 issue |
| 成本 | 每段 9 位大法官 × 每策略 1 次调用；评价每条生成 × 每指标 1 次裁判调用。论文没有给出美元成本 |
| 作为宿主 | 不合适：单次调用，没有交互，没有私人反馈角色，无许可 |
| 可合法复用 | 数据（CC BY 4.0，需署名）、论文中的评价维度思路（议题召回、问题类型）与“大法官档案”这一角色设计思路（不复制提示文本） |

### 1.2 AgentCourt（arXiv 2408.08089）

| 项 | 核查结果 |
|---|---|
| 论文 | Chen 等 11 人；arXiv v1 2024-08，v2 2025-06；正式发表处未核实 |
| 任务 | 中国民事案件庭审模拟，律师智能体对抗式自我进化（AdvEvol） |
| 代码 | https://github.com/relic-yuexi/AgentCourt ，1,301 行 |
| 流程 | `main.py` 的 `CourtSimulation.run_simulation`：书记员宣读法庭纪律（固定文本）→ 核对身份与权利义务（写死台词）→ 起诉与答辩（直接贴数据集文本）→ 法官归纳争议焦点 → 3–5 轮辩论 → 判决 → 律师反思 → 存日志。只跑前 62 个案件（写死） |
| 智能体 | 法官与两名律师共 3 个 `Agent`，共用一个 LLM 实例；书记员不是智能体 |
| 机制 | Plan（决定是否检索经验库、案例库、法条库）→ Do（发言）→ Reflect；每个智能体一个 ChromaDB（bge-m3 嵌入），跨案件持久，即“进化” |
| 消息 | 公开发言只经 `add_to_history` 进入共享 `global_history`；plan、检索 query 与检索结果是私有的 |
| 模型接口 | `requests` 直连，URL 写死为 api.openai.com，没有 base_url，改约 2 行；另有文心、智谱客户端与 transformers 本地离线类 |
| 外部依赖 | `deli_client.search_law` 的 URL 为空，是私有接口，必须写桩；requirements 缺 sentence-transformers |
| 数据 | HF `youzi517/AgentCourt` 只有 550 例（论文写 1,000），没有许可字段；CourtBench 未公开 |
| 许可 | **代码无 LICENSE** |
| 维护 | 69 个 commit；实质更新停在 2024-09，2026-11 有一个外部 PR；99 星 |
| 成本 | 约 22–62 次调用/案件，输入约 15 万–40 万 token/案件（估算，未核实） |
| 作为宿主 | 结构最清楚（单一公开出口 `add_to_history`，公私分离明确），但**无许可**：只能阅读，不能把修改后的代码放进我们的仓库 |

### 1.3 AgentsCourt（EMNLP 2024 Findings）

| 项 | 核查结果 |
|---|---|
| 论文 | He 等，Findings of EMNLP 2024，pp. 9399–9416 |
| 代码 | https://github.com/Zhitao-He/AgentsCourt （README 自称官方；论文 PDF 中没有代码链接） |
| 结构 | 辩论部分基于 CAMEL 的两方 `RolePlaying`（原告对被告）；法官部分是离线批处理脚本；检索用 pyserini 加 BGE，索引未公开 |
| 可运行性 | **跑不起来**：缺 `Self_Feedback` 模块，路径写死，新旧 openai SDK 混用，没有 requirements；对模型输出执行 `eval()` |
| 数据 | SimuCourt 共 419 条（论文写 420）；附录称已匿名化，但样本中可见完整姓名（是否为真实当事人未核实） |
| 许可 | **代码无 LICENSE**；CAMEL 衍生部分没有保留 Apache-2.0 声明 |
| 维护 | 17 个 commit，最后一次 2024-12 |
| 结论 | 不比 AgentCourt 更适合；不推荐 |

## 2. 追加检索到的候选（有明确许可）

| 项目 | 许可 | 最近 push | 结构 | 适配度 |
|---|---|---|---|---|
| **SimCourt**（Miracle-2001/SimCourt；arXiv 2508.17322，作者标注 ACL 2026 Findings） | **MIT**（已用 gh api 复核） | 2026-09-30 | 中国刑事庭审 5 阶段（庭审准备、法庭调查、举证质证、法庭辩论、被告人陈述）；法官、检方、被告、辩护人等智能体；`main.py` 的 `CourtSimulation`，有 gradio 前端；`api_pool/` 支持本地 vLLM 部署 | **法庭类首选**。注意：它的 `LLM/` 子模块（apillm、deli_client、wenxin_client 等）与 AgentCourt **同名同构**，像是同源代码。MIT 声明能否覆盖这些文件需要向作者确认（未核实）。仓库里有 `api_pool/.env`（据提交信息已删去凭据），我们不读取 |
| **OpenMAIC**（THU-MAIC/OpenMAIC） | **MIT**（本地检出已核对 LICENSE） | 本地检出为 2026-12-03 | 通用多智能体课堂（Next.js），可配置教师、助教等角色 | **项目内已有完整 sidecar 接入**（v9 hostinf B4，D/H/C 证据链，中转计费，客户端捕获）。不是法庭模拟器，法庭角色只能作为课堂角色配置 |
| StefanCHEN2026/moot-court-simulator | MIT | 2026-09-29 | TypeScript；法官 AI、对手 AI 加用户本人，有状态机 | 最接近“教学加交互”，但是个人项目，未细查 |
| baobaodawang-creater/moot-court-ai | MIT | 2026-07-18 | 书记员、双方、法官；双方证据工作区隔离 | 演示级，依赖 OpenClaw |
| ImmersiveLearning26/The_Floor_Is_Yours | 无 LICENSE | 2026-11 | 三位 AI 评委按评分标准给反馈 | 有反馈环节，但无许可，绑定 Lovable/Supabase |

开源项目中，没有一个同时具备“法官提问、给学生的私人反馈、能力评价”并且有明确许可。

## 3. 建议

1. **作者点名的三个项目都不能作为代码宿主再分发**，因为都没有 LICENSE。
   - Princeton 项目可以合法复用它的 CC BY 4.0 数据与评价维度思路（需署名）。
   - AgentCourt 与 AgentsCourt 只能在论文中引用描述。
2. **两个可行的宿主路线**（都是 MIT）：
   - **路线 S：SimCourt。** 真正的多智能体法庭流程，可以先复现它的基础运行（用它自带的数据跑通 5 个阶段），再在庭后增加“合议庭点评、指导教师私人辅导、独立评价”环节，并在这个环节的输出接口接入 CogniGuard。
     - 代价：Python 宿主需要新写 sidecar 适配（可复用 v9 的 ledger、audit、server）；任务是中国刑事庭审，不是国际法模拟法庭；需先向作者确认许可来源。
   - **路线 O：OpenMAIC。** sidecar、证据链、中转、捕获都已存在，工程量最小，也能与 v31 合并。
     - 代价：OpenMAIC 不是法庭模拟器。如果只是把法庭角色配置成课堂角色，**不能**声称复现了任何已有的法庭多智能体系统，只能说“在一个真实的开源多智能体教学宿主中构建了模拟法庭教学会话”。
3. **运行任何第三方代码之前**（包括复现 SimCourt 的基础流程），需要作者批准，并先做代码审查：它会调用外部接口、读取 `.env`，并会执行模型输出。本轮按要求没有执行。
