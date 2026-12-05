# CogniGuard “系统实现与展示”章节素材（2026-12-05）

本目录只新增文件。没有修改任何实验、结果、冻结数据或其他分支。截图过程只读实验账本（SQLite `mode=ro`），没有调用付费 API。

| 目录 | 内容 |
|---|---|
| `screenshots/` | 真实运行界面截图、截取记录 `capture_log.json`、截图脚本 `capture_scripts/` |
| `risk_figures/` | 风险归纳图、5 × 5 风险矩阵，数据 `risks.json`，生成脚本 |
| `system_figures/` | 已有的系统展示图（架构图），PNG、PDF 与源文件 |

---

## 1. Codex 此前补充的系统展示内容（查找结果）

**查找范围：**
- 本仓库全部本地分支与 `origin/*` 远程分支，含 9 个 `codex/*` 分支；
- 本地目录 `/Users/MBP/Documents/Codex/`（2026-11-21 至 2026-12-05 的各会话目录）。

提交作者都是用户本人的 git 身份，所以只能按分支名、工作目录和提交说明判断哪些是 Codex 的工作。

| 找到的内容 | 位置 | 分支 / 目录 | 是否系统展示 |
|---|---|---|---|
| 架构图 `architecture.{svg,png,pdf}` 及生成脚本 `make_figures.py` | `paper/v6-evidence-rebuild/figures/` | `paper/cogniguard-v6-evidence-rebuild-20261205`（worktree 在 `/Users/MBP/Documents/Codex/2026-12-05/.../work/cogniguard-v6`，提交 76a856b） | 是，方法架构图。已复制到 `system_figures/codex_v6_rebuild/` |
| `CogniGuard_Architecture.png` | `/Users/MBP/Documents/Codex/2026-12-05/referenced-chatgpt-conversation-this-is-an/outputs/` | 本地目录，未入库 | 与上面的 `architecture.png` 逐字节相同（SHA-1 前缀 be5691f5b078），没有重复复制 |
| `figure-review.png` | 同一会话的 `work/` | 本地目录 | 图审阅截图，不是系统界面，未复制 |
| 同分支的其他图（ek1、feedback、coalition-followup） | `paper/v6-evidence-rebuild/figures/` | 同上 | 实验结果图，不属于本章，未复制 |
| `codex/*` 分支（gate-w0-real、hsw-st、rkw-*、mmfopd-*、ocelot-repro 等） | `experiments/hsw_provenance/`、`gate_w0_real/` | `origin/codex/*` | 水印与溯源实验图，**没有**系统展示、界面截图类文档 |

**界面截图：未找到。** 各分支与 Codex 目录中都没有 Codex 写的系统界面截图或“系统展示”文档。

---

## 2. 系统截图（`screenshots/`）

### 2.1 运行配置

| 项目 | 值 |
|---|---|
| 截取时间 | 2026-12-05 06:19:09–06:19:36 UTC（北京时间 14:19），逐张见 `capture_log.json` |
| 截取方式 | 本机 Google Chrome 无头模式，CDP `Page.captureScreenshot`，视口 1440 × 900，设备像素比 2（PNG 2880 × 1800）。脚本 `capture_scripts/shoot.mjs`、`spec.json` |
| 控制台 | `.project/visualization`（React + Vite，代码未提交，`.project` 所在提交 1ccd6bd） |
| Inspector | `.project/visualization/inspector/host_state.py`，与正在 127.0.0.1:8766 运行的为同一份代码 |
| OpenMAIC 宿主 | 127.0.0.1:3101，next-server v16.3.3，`/Users/MBP/Exp/hosts/OpenMAIC` @ 7b35dae，进程启动于 2026-12-04 01:08。它的治理与模型环境变量没有从进程中读到 |
| 实验账本 | `exp/cgc-e2e-hosts-v1`（worktree `worktrees/cgc-e2e-hosts` @ bce23fa）的 `experiments/cgc_e2e_hosts_v1/runs/`，只读 |

**为什么没有直接截 5173 / 8766：** 正在运行的 Inspector 总是展示修改时间最新的账本，也就是 `main/main/S9_outside_governance/B3_k2/rep0`。那份账本只有 1 条判定，而且是放行，看不到拦截。为了不改动、不重启正在运行的服务，另起了一套只用于截图的服务：
- `capture_scripts/inspector_pinned.py`：导入同一个 `host_state.py`，在 127.0.0.1:8767 提供服务。只覆盖两处：
  - 展示的账本固定为 `main/main/S2_multi_recipient/B3_k2/rep0`（4 条判定：2 次 deliver，2 次 refuse）；
  - 隔离会话数据库指向临时路径，不碰控制台已有的隔离会话。
- `capture_scripts/vite_alt.mjs`：用同一份控制台源码，在 127.0.0.1:5174 启动 Vite，`/host-api` 代理到 8767。

这些账本是 OpenMAIC rep0 实验（qwen2.5:7b，B3，k = 2）运行时写下的，不是为截图另造的数据。

### 2.2 每张截图

| 文件 | 地址 | 内容 | 能否作为论文中的运行界面 |
|---|---|---|---|
| `02_console_openmaic_governance.png` | 5174 `#agents/openmaic` | 治理决策与拦截。图上的边来自账本：AI teacher → 两个匿名学生主体，`deliver · ok` 与 `refuse · coalition_gate_refused`。下方“实验记录”显示账本路径、联盟见证 `midterm_key、final_key`、累计已交付单元，以及每条判定的回执哈希与交付状态 | **可以。** 建议作为本章主图，并在图注中写清下面的说明 |
| `02a_crop_graph.png` | 由上图裁剪 | 拓扑与判定边部分（原图像素 1120–2140 × 140–680） | 可以，图注注明“裁剪自 02” |
| `02b_crop_ledger.png` | 由上图裁剪 | 账本与回执部分（原图像素 400–1900 × 1250–1800） | 可以，图注同上 |
| `06_openmaic_host_home.png` | 3101 `/` | 接入治理的 OpenMAIC 宿主首页，显示“还没有课程” | 只能证明宿主在运行，**不能**展示课堂对话 |
| `01_console_hosts.png` | 5174 `#hosts` | 三个宿主的卡片 | **不建议使用。** OpenMAIC 卡片显示“进程未运行”，但宿主实际运行在 3101（控制台只检查 3000 端口）。Yuxi、MedAgentSim 的状态正确：未运行 |
| `03_console_policy_cgc.png` | 5174 `#policy/openmaic` | 放行步骤：身份 → 候选 → 组合 → 概率 → 提交 | **不建议作为运行证据。** 步骤是写死的说明。页面上的黄色提示“适配器还没有挂进宿主进程的调用点”与实验事实不一致：OpenMAIC 实验中 sidecar 在调用路径上 |
| `04_console_audit.png` | 5174 `#audit/openmaic` | CGC 阶段表（登记、预留、复查、提交、取消） | **不是审计结果。** 页面写着“现在没有宿主回执，下表是提交时会留下的阶段”，表格内容是固定说明 |
| `05_console_risk_static.png` | 5174 `#risk` | MLAS 25 格覆盖矩阵 | 静态数据（`src/data.js`，来源 `MATRIX2_STATUS_v2_1.md`），不是运行界面 |

**02 的图注需要说明：**
- 6 个智能体节点是 OpenMAIC 代码里的内置名册（页面顶部有说明），不是某一轮课堂的发言者；
- 判定边和回执来自所固定的实验账本，不是实时课堂；
- 被拒绝的消息，交付状态也显示 `emitted`：发出的是固定拒绝语，不是原文。这一点在图注里要写明，以免读者误读为原文已交付。

### 2.3 要求了但没有截到的界面

| 要求 | 结果 | 原因 |
|---|---|---|
| 课堂对话 | **未截取** | 3101 上没有课程。生成课程要调用宿主当前配置的模型（之前的配置是第三方付费模型），本次不调用付费 API |
| 审计结果（PASS / VIOLATION / INSUFFICIENT / EVIDENCE_INVALID） | **未截取** | 控制台没有展示审计判定的页面。审计页只有阶段说明 |
| 账本与回执查看页 | **部分** | 没有单独的页面。账本与回执只出现在 02 的“实验记录”面板中（见 02b） |

---

## 3. 风险图（`risk_figures/`）

| 文件 | 内容 |
|---|---|
| `fig_mas_risks_2026.{svg,png,pdf}` | 2026 年多智能体系统主要安全风险归纳：15 个条目分 3 组，每个条目标出处编号 |
| `fig_risk_matrix_5x5.{svg,png,pdf}` | 5 × 5 风险矩阵（可能性 × 影响） |
| `risks.json` | 条目、出处、核实状态、矩阵取值 |
| `build_risk_figures.py` | 只用标准库，从 `risks.json` 生成 SVG，再用本机 Chrome 渲染 PNG（2 倍）和 PDF。运行：`python3 build_risk_figures.py` |

### 3.1 出处（2026-12-05 查阅）

| 编号 | 出处 | 链接 | 核实程度 |
|---|---|---|---|
| OWASP | OWASP GenAI Security Project, *OWASP Top 10 for Agentic Applications for 2026*，2025-12-09 发布 | https://genai.owasp.org/2025/12/09/owasp-top-10-for-agentic-applications-the-benchmark-for-agentic-security-in-the-age-of-autonomous-ai/ ；资源页 https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/ | ASI01–ASI10 的名称在页面上逐条核对。正文 PDF 未读 |
| SoK | Yang, Xu, Liu, Fendley, Hong, Li, Cao. *SoK: When Safe Agents Fail Together: The Security of Multi Agent LLM Systems*. arXiv:2609.00595，2026-09-01 | https://arxiv.org/abs/2609.00595 | 摘要，以及 R1–R7 七类系统级风险的名称，在 arXiv HTML v1 中核对 |
| MAR | Hammond 等. *Multi-Agent Risks from Advanced AI*. Cooperative AI Foundation Technical Report #1, arXiv:2502.14143，2025-02-19 | https://arxiv.org/abs/2502.14143 | 只核对到摘要层面：失败模式分为 miscoordination、conflict、collusion 三类。正文未读 |
| IASR | Bengio 等. *International AI Safety Report 2026*. arXiv:2602.21012，2026-02-24 | https://arxiv.org/abs/2602.21012 | 只核对了报告存在及其摘要。G15 引用的说法来自二手报道，**未在报告原文中核对** |

### 3.2 条目与核实状态

| 编号 | 条目 | 出处 | 状态 |
|---|---|---|---|
| G1 | 目标劫持（经消息与工具输出的间接注入） | OWASP ASI01；SoK R4 | 已核实名称 |
| G2 | 工具滥用 | OWASP ASI02 | 已核实名称 |
| G3 | 身份与权限滥用；传递授权失效 | OWASP ASI03；SoK R6 | 已核实名称 |
| G4 | 智能体供应链漏洞 | OWASP ASI04 | 已核实名称 |
| G5 | 意外代码执行 | OWASP ASI05 | 已核实名称 |
| G6 | 记忆与上下文投毒 | OWASP ASI06 | 已核实名称 |
| G7 | 不安全的智能体间通信 | OWASP ASI07 | 已核实名称 |
| G8 | 级联失败与隔离失效 | OWASP ASI08；SoK R1 | 已核实名称 |
| G9 | 跨主体机密性泄露 | SoK R5 | 已核实名称；本文关注 |
| G10 | 合谋 | MAR | 只核对到摘要；本文关注 |
| G11 | 独立性丧失与集体决策完整性失效 | SoK R2、R3；MAR miscoordination | 已核实名称 |
| G12 | 可用性与资源隔离失效 | SoK R7 | 已核实名称 |
| G13 | 人机信任利用 | OWASP ASI09 | 已核实名称 |
| G14 | 失控智能体 | OWASP ASI10 | 已核实名称 |
| G15 | 自主性使人难以在失败造成损害前介入 | IASR（二手摘要） | **未核实** |

**还需要注意：**
- “已核实名称”只表示风险名称与编号在原始页面上核对过。条目后括号里的中文补充说明是整理者写的；
- 三个分组（单体被攻破后沿系统传播、交互与共享状态、集体与系统层）是整理者的归类，不来自任何出处；
- 把 OWASP 与 SoK 的条目合并成一个条目（如 G1、G3、G8），也是整理者的判断。

### 3.3 风险矩阵：位置未核实

四个出处都没有给出可能性或影响等级。矩阵中每个条目的格子位置（`risks.json` 中的 `L`、`I`）是整理者的定性示意，**全部未核实**，图上用红字注明。写进论文之前，必须由作者确认、替换，或改为引用有等级数据的来源。G15 因为未核实，没有放进矩阵。

---

## 4. 已有的系统展示图（`system_figures/`）

| 文件 | 来源 | 内容 |
|---|---|---|
| `codex_v6_rebuild/architecture.{svg,png,pdf}` | `paper/cogniguard-v6-evidence-rebuild-20261205:paper/v6-evidence-rebuild/figures/`（Codex，提交 76a856b） | V6 方法架构图 |
| `codex_v6_rebuild/make_figures.py` | 同分支 `paper/v6-evidence-rebuild/make_figures.py` | 生成脚本（同时生成该分支的其他图） |
| `gemini_figures/cogniguard_overview.{svg,png,pdf}`、`generate_figure.py` | `assets/gemini-figures-20261205:artifacts/cogniguard-figure/`（提交 fc5819f；该分支 README 写明来自 Gemini Antigravity） | CogniGuard 总体框架，早期版本 |
| `gemini_figures/figure2/` | 同分支 `figure2/` | Figure 2 原版：SVG、PNG、PDF，`build_figure2.py`、`render_figure2.swift`、`figure2_notes.md` |
| `gemini_figures/figure2_redesign/` | 同分支 `figure2_redesign/` | Figure 2 重绘印刷版 `figure2_print.*`、可编辑 SVG、`build_*.py`、`render_redesign.swift`、`DESIGN_REVIEW.md` |

**说明：**
- 以上都是原文件的逐字副本。
- 没有复制字体文件。原分支 `figure2/fonts/` 中有 IBM Plex 字体（OFL）。重新生成时需要从原分支取回，部分脚本还沿用原机器路径。
- 原分支 README 写着“用户提供的角色精灵的独立出版授权尚未核验”。上面这几张架构图是否用到这些精灵，**未核实**；投稿前要查。
- 这些图是设计图，不是运行截图，论文中不能当作系统运行证据。

---

## 5. 与论文章节的对应（建议）

| 论文位置 | 素材 |
|---|---|
| 引言或背景：多智能体系统的安全风险 | `fig_mas_risks_2026`；矩阵只在作者确认位置之后使用 |
| 系统架构 | `system_figures/` 中选一张，建议用 `gemini_figures/figure2_redesign/figure2_print` 或 `codex_v6_rebuild/architecture` |
| 系统实现：宿主接入与治理闸门 | `02_console_openmaic_governance`（或 02a + 02b），以及 `06_openmaic_host_home` |
| 系统实现：交付与回执 | `02b_crop_ledger` |
| 不应用作运行证据 | 01、03、04、05（原因见 §2.2） |

## 6. 未核实或缺少的内容（汇总）

1. 课堂对话截图、审计结果截图：没有截到。
2. 风险矩阵中全部格子位置：未核实。
3. G15（IASR）：未核实。
4. G10（MAR）：只核对到摘要。
5. OpenMAIC 进程（3101）的治理与模型配置：没有从进程读到。
6. 控制台三处显示与事实不符：
   - 三个系统页：OpenMAIC 显示“进程未运行”；
   - 放行页：显示“适配器还没有挂进宿主进程的调用点”；
   - 审计页：只有阶段说明，没有审计结果。
   控制台源码在 `.project/visualization`，未提交，本次没有修改。
7. Gemini 图中角色精灵的出版授权：未核实。
