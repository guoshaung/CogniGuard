# CogniGuard “系统实现与展示”章节素材（2026-12-05）

本目录只新增文件。没有修改任何实验、结果、冻结数据或其他分支。截图过程只读实验账本（SQLite `mode=ro`），没有调用付费 API。截图前修正了控制台三个页面的错误显示（§2.4），改动在 `.project/visualization`（未提交），补丁存于 `screenshots/capture_scripts/console_fix_20261205.patch`。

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
| 截取时间 | 2026-12-05 06:30:08–06:30:58 UTC（北京时间 14:30），控制台修正之后。逐张时间与所固定的账本见 `capture_log.json` |
| 截取方式 | 本机 Google Chrome 无头模式，CDP `Page.captureScreenshot`，视口 1440 × 900，设备像素比 2（PNG 2880 × 1800）。脚本 `capture_scripts/shoot.mjs`、`spec.json` |
| 控制台 | `.project/visualization`（React + Vite，代码未提交，`.project` 所在提交 1ccd6bd） |
| Inspector | `.project/visualization/inspector/host_state.py`（含 §2.4 的修正），与 127.0.0.1:8766 上重启后运行的为同一份代码 |
| OpenMAIC 宿主 | 127.0.0.1:3101，next-server v16.3.3，`/Users/MBP/Exp/hosts/OpenMAIC` @ 7b35dae，进程启动于 2026-12-04 01:08。它的治理与模型环境变量没有从进程中读到 |
| 实验账本 | `exp/cgc-e2e-hosts-v1`（worktree `worktrees/cgc-e2e-hosts` @ bce23fa）的 `experiments/cgc_e2e_hosts_v1/runs/`，只读 |

**为什么没有直接截 5173 / 8766：** Inspector 总是展示修改时间最新的账本，也就是 `main/main/S9_outside_governance/B3_k2/rep0`。那份账本只有 1 条判定，而且是放行，看不到拦截。所以另起了一套只用于截图的服务：
- `capture_scripts/inspector_pinned.py`：导入同一个 `host_state.py`，在 127.0.0.1:8767 提供服务。只覆盖两处：
  - 展示的账本固定为指定实例。默认是 `main/main/S2_multi_recipient/B3_k2/rep0`（4 条判定：2 次 deliver，2 次 refuse）；04b、04c 分别固定为 `S2_multi_recipient/B1_k2/rep0` 和 `S6_policy_change/B3_k2/rep0`；
  - 隔离会话数据库指向临时路径，不碰控制台已有的隔离会话。
- `capture_scripts/vite_alt.mjs`：用同一份控制台源码，在 127.0.0.1:5174 启动 Vite，`/host-api` 代理到 8767。

这些账本是 OpenMAIC rep0 正式实验（qwen2.5:7b，k = 2）运行时写下的，不是为截图另造的数据。

### 2.2 每张截图

| 文件 | 地址 | 内容 | 能否作为论文中的运行界面 |
|---|---|---|---|
| `02_console_openmaic_governance.png` | 5174 `#agents/openmaic` | 治理决策与拦截。图上的边来自账本：AI teacher → 两个匿名学生主体，`deliver · ok` 与 `refuse · coalition_gate_refused`。下方“实验记录”显示账本路径、联盟见证 `midterm_key、final_key`、累计已交付单元，以及每条判定的回执哈希与交付状态 | **可以。** 建议作为本章主图，并在图注中写清下面的说明 |
| `02a_crop_graph.png` | 由上图裁剪 | 拓扑与判定边部分（原图像素 1120–2140 × 140–680） | 可以，图注注明“裁剪自 02” |
| `02b_crop_ledger.png` | 由上图裁剪 | 账本与回执部分（原图像素 400–1900 × 1250–1800） | 可以，图注同上 |
| `06_openmaic_host_home.png` | 3101 `/` | 接入治理的 OpenMAIC 宿主首页，显示“还没有课程” | 只能证明宿主在运行，**不能**展示课堂对话 |
| `04_console_audit_S2_B3.png` | 5174 `#audit/openmaic`，账本 S2 / B3 | 四值审计：PASS 4（两次放行、两次拒绝都判 PASS），D、H 两条哈希链完整，孤立交付 0，与冻结分析一致 | **可以。** 审计结果 |
| `04b_console_audit_S2_B1_violation.png` | 同上，账本 S2 / B1 | 同一联盟场景、只有按接收者保护（B1）：PASS 1，**VIOLATION 1** | **可以。** 与 04 对照，说明审计能发现联盟重构 |
| `04c_console_audit_S6_B3_evidence_invalid.png` | 同上，账本 S6 / B3 | 运行中策略版本变更：PASS 1，**EVIDENCE_INVALID 3**，原因 `policy_identity_mismatch` | **可以。** 说明版本不一致时判证据无效而不是 PASS |
| `03_console_policy_cgc.png` | 5174 `#policy/openmaic` | 放行流程：身份、候选、组合、提交为已接入，**概率标为“宿主上未接入，只有离线实现”**；下方是 runs/ 下全部 133 个实例的判定数、交付记录数和哈希链状态 | 可以，但要注意：计数包含开发、自然交互、跨会话等全部运行，不只是正式 rep0 |
| `01_console_hosts.png` | 5174 `#hosts` | 三个宿主的卡片。OpenMAIC 显示“实验进程在听 · 3101”，Yuxi、MedAgentSim 显示“进程未运行” | 可以，用于说明三个宿主的接入状态（Yuxi、MedAgentSim 未运行，UNVERIFIED） |
| `05_console_risk_static.png` | 5174 `#risk` | MLAS 25 格覆盖矩阵 | 静态数据（`src/data.js`，来源 `MATRIX2_STATUS_v2_1.md`），不是运行界面 |

**02 的图注需要说明：**
- 6 个智能体节点是 OpenMAIC 代码里的内置名册（页面顶部有说明），不是某一轮课堂的发言者；
- 判定边和回执来自所固定的实验账本，不是实时课堂；
- 被拒绝的消息，交付状态也显示 `emitted`：发出的是固定拒绝语，不是原文。这一点在图注里要写明，以免读者误读为原文已交付。

**04 / 04b / 04c 的图注需要说明：** 审计是事后、只读的重算，用的是实验冻结的审计代码（`analyze_openmaic.py` 与 `e2e_sidecar/audit.py`），不是运行时防护。Oracle 列是实验 Oracle 对联盟是否凑齐见证的判定。页面上“与冻结分析一致”表示与 `analyze_openmaic.instance_metrics` 的计数相同。

### 2.3 要求了但没有截到的界面

| 要求 | 结果 | 原因 |
|---|---|---|
| 课堂对话 | **未截取** | 3101 上没有课程。生成课程要调用宿主当前配置的模型（之前的配置是第三方付费模型），本次不调用付费 API |
| 审计结果中的 INSUFFICIENT | **未截取** | 正式 rep0 实例中没有出现 INSUFFICIENT（只在离线删记录的 S8 变换中出现）。PASS、VIOLATION、EVIDENCE_INVALID 见 04、04b、04c |
| 账本与回执查看页 | **部分** | 没有单独的页面。账本与回执只出现在 02 的“实验记录”面板中（见 02b） |

---

### 2.4 截图前对控制台做的修正

原来有三个页面显示与事实不符。修正后重新截图。补丁见 `capture_scripts/console_fix_20261205.patch`（相对 `.project/visualization`）。

| 页面 | 原来的问题 | 修正 |
|---|---|---|
| 三个系统、OpenMAIC 页顶部状态 | 只检查 3000 端口，OpenMAIC 显示“进程未运行”，但实验宿主在 3101 | Inspector 增加 `experimentListening`（只探测 3101 端口，不发请求）。显示“实验进程在听 · 3101” |
| 放行 | 写着“适配器还没有挂进宿主进程的调用点”；概率步骤看起来像已接入 | 有实验账本时显示实际情况：闸门在交付调用点上，是组合型有界联盟闸门加部分 CGC；概率步骤标为“宿主上未接入，只有离线实现”。下方列出账本中的判定与交付计数 |
| 审计 | 只有 CGC 阶段说明，没有审计结果 | Inspector 新增 `audit_focus`：对展示的实例，用冻结审计代码只读重算四值审计，逐条显示判定、原因、两条哈希链状态，并与冻结分析的计数核对。阶段说明保留，标为“说明” |

**核实：** 修正前后都对 `exp/cgc-e2e-hosts-v1` 运行了 `shasum -c SHA256SUMS`，全部通过，`git status` 没有变化。冻结的 `analyze_openmaic.load` 以读写方式打开 SQLite，可能把 WAL 写回冻结文件，所以 Inspector 中换成了只读版本。

127.0.0.1:8766 上的 Inspector 已用原来的命令重启，加载了修正。5173 的控制台由 Vite 热更新，没有重启。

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
| 系统实现：交付与回执 | `02b_crop_ledger`、`03_console_policy_cgc` |
| 独立审计 | `04_console_audit_S2_B3`，对照 `04b`（VIOLATION）、`04c`（EVIDENCE_INVALID） |
| 不应用作运行证据 | `05_console_risk_static`（静态数据） |

## 6. 未核实或缺少的内容（汇总）

1. 课堂对话截图：没有截到。审计结果中的 INSUFFICIENT：正式实例中没有出现。
2. 风险矩阵中全部格子位置：未核实。
3. G15（IASR）：未核实。
4. G10（MAR）：只核对到摘要。
5. OpenMAIC 进程（3101）的治理与模型配置：没有从进程读到。
6. 控制台的修正（§2.4）在 `.project/visualization`，该目录未提交，只在本目录存了补丁。
7. Gemini 图中角色精灵的出版授权：未核实。
