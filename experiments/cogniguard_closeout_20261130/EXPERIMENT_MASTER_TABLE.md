# CogniGuard 历史实验总表（EXPERIMENT_MASTER_TABLE）

> 整理日期 2026-11-30；收尾更新见 `exp/cogniguard-ma-dual:experiments/cogniguard_closeout_20261130/`（安全表述、留出结果、论文表格、自然语言资产）。**只读整理**，没有启动新实验，没有修改任何分支、预注册或结果。
>
> - **数字来源：** 各分支自己的 `RESULT.md` / `REPORT_*.md` / `results/*.json`。没有逐条重算，冲突时以结果文件为准。
> - **证据路径写法：** `分支:路径`，路径相对仓库根目录。仓库为 `/Users/MBP/Exp/CogniGuard/CogniGuard/.git`，各 worktree 在 `/Users/MBP/Exp/CogniGuard/<短名>/`。生成数据在 `/Users/MBP/Exp/CogniGuard/cogniguard_data/`，原始下载在 `cogniguard_raw/`。
> - **"最新版 CogniGuard"：**
>   - 双语义判定核心：CA-PD/CAIC 组合型约束 + 概率型阈值，在共享机制菜单上联合求解；
>   - 前瞻机会值选择（A1 / OPD_UNI）；
>   - 多主体扩展（N = 3、k = 2），以 D1 修复后的正式重跑为准（2026-11-30 完成，H0–H3 成立）。
> - **"可否直接写入论文"三档：**
>   - **可（主文）：** 预注册冻结后只跑一次，判定未被推翻，适用于最新版；
>   - **可（附录/局限）：** 真实但负面、只适用于旧组件，或仅为描述性结果；
>   - **否：** 探索性、未冻结、已停止、已被勘误推翻，或只是工程接入。

---

## 0. 外部论文方法的复现情况（重点）

| 外部方法 | 来源 | 历次实现 | 复现等级 | 证据 |
|---|---|---|---|---|
| **Sum Leaks 的 CoT、CoT+L+H、ToM、CoDef** | Sum Leaks（2025）官方仓库，本地检出 `cogniguard_raw/sumleaks_repo` | Protocol B、B4：**官方代码未修改**，同一后端、官方判官；Regex 错误的修复对所有方法同样应用 | **真实复现（FAITHFUL）** | `exp/cogniguard-comparison-phase2:experiments/cogniguard_comparison_phase2/protocol_b/RESULT_PROTOCOL_B.md`；`exp/cogniguard-protocol-b4:…/protocol_b4/PREREG_B4.md` §2 |
| Sum Leaks 防御（多提问者版本 ToM-R、CoDef-R） | 同上 | Protocol C、D、E：把原生防御搬到多提问者合谋场景，只看提问者本人的历史 | **近似实现**（-R 表示按原文重写到新场景，不是官方运行） | `exp/cogniguard-protocol-b4:…/protocol_{c,d,e}/REPORT_*.md` |
| Sum Leaks 防御（结构化形式） | 同上 | Phase 2 Protocol A：单提问者局部防御的结构代理 | **受启发的结构代理** | `exp/cogniguard-comparison-phase2:…/SUMMARY_CN.md` |
| **OCELOT** | arXiv:2606.12341v1（Jin Xie、Songze Li，2026） | 见下面三行 | **从未真实复现**：没有官方代码、权重、代价表、Traj-500 | — |
| ↳ OCELOT-Edu 阶段 1 / 1b | 同上 | 阶段 1：替代代价表 + 真实验证器（五种算子、SHA-256 + Ed25519 哈希链），提示词臂用 qwen3.5-flash（不是官方 SFT+GRPO 的 Qwen-3.5-9B），因欠费未跑完；阶段 1b：本地 qwen2.5:7b 代价网格，**跑到 662/2280 条时暂停，未完成** | **近似实现**，审计文件写明"任何一臂都不称为官方 OCELOT" | `codex/ocelot-repro:experiments/ocelot_edu_20261121/RESULT.md`、`…/ocelot_edu_20261122_real/{REPRODUCTION_AUDIT,PAUSE_STATUS}.md` |
| ↳ OCELOT-PF（Phase 2）、OCELOT-R（B4）、OCELOT recip/global（C/D/E） | 同上 | 论文公式重实现。PF：用精确后验代替学到的代价（偏向 OCELOT），跨接收方并集计费，μ 信任权重。R：LLM 识别原子，泄露 L(S) = τ·\|S∩W\|/\|W\|（替代代价表），预算 B 在开发集上选定。recip = 按人记账，global = 共用账本 | **近似实现**（"按论文重新实现，非官方代码"）。原生 OCELOT 在 Protocol B 中记为 NA | `…/protocol_b4/PREREG_B4.md` §3；`…/SUMMARY_CN.md` |
| ↳ OCELOT_P（CGC5、MS） | 同上 | 取"累计推断泄露预算 + 最小必要披露"，在见证超图上选泄露增量最小的选项 | **机制代理**，报告写明"不是原论文复现" | `exp/cogniguard-cgc-v5:experiments/cogniguard_cgc5/REPORT_CGC5.md` §1 |
| **PrivacyFlow** | 论文 §4.2、附录 D、表 12–13（未公开提示词与阈值） | B4：PrivacyFlow-R，三次 LLM 调用（分诊 + 计划、有界推断、流分析 + 判定），提示词自写后冻结，Consult 按 Block 处理；CGC5、MS：PFLOW_P 前瞻风险规划代理 | B4 为**近似实现**；CGC5、MS 为**机制代理** | `…/protocol_b4/PREREG_B4.md` §4；`…/cgc5/REPORT_CGC5.md` |
| dynCQE（动态受控查询求值） | longest-honeymoon 思想 | DYNCQE_P：保留与历史一致的极大审查集 | **机制代理** | CGC5 |
| Woodruff–Staddon 2004 共谋配额 | ePrint 2004/130（摘要与检索到的正文） | WS04 配额规则：每条推断通道按查询数限量 | **按可读原文的规则复现**（不是 PIR 协议） | `dev/source-evidence:experiments/classical_inference_20261125/RESULT.md`；E10 |
| Staddon 2003 crowd control | 只读到 ACM 摘要 | 全局并集账本，即 union_view(0) | **定义层代理**；令牌算法没有实现，也不宣称等价 | 同上 |
| Toland–Farkas–Eastman 2010 / D²Mon 2005 | — | 只读到 2005 年 Algorithm 1，**没有实现** | 未实现 | 同上 |
| Köpf–Basin 自适应泄露 | — | LH2 证明 H₂ 与它在数学上相同 | 理论等价，不作为基线运行 | `exp/cogniguard-latent-h2:experiments/cogniguard_lh2/REPORT_P0.md` |
| EC2、经典 VoI、SBFE | — | DEGC 阶段 B 的对照（Ours 与 EC2 逐点相同） | 自建标准实现 | `exp/cogniguard-degc:experiments/cogniguard_degc/SUMMARY_CN.md` |
| NeMo Guardrails | 开源 | OCELOT-Edu 阶段 1 的一臂（nemo） | 真实工具，非本文对照重点 | `codex/ocelot-repro` |
| KGW 水印、M2 码表、BM25、MinHash、SHA-256 指纹 | — | WPT 冒烟、Gate W0-Real、X3-E2E | 标准实现，属于水印/来源证据线，与最新版无关 | 见 §7 |

**结论：** 只有 Sum Leaks 的四个原生防御是**真实复现**。OCELOT 和 PrivacyFlow 的所有版本都是近似实现或机制代理，论文中必须这样标注，不能写"超过 OCELOT/PrivacyFlow 原论文结果"。

---

## 1. 问题存在性验证

| 实验 | 研究问题 | 数据（真实性） | 真实 LLM | 对比方法 | 指标 | 主要结果 | 适用最新版 | 可写论文 | 证据 |
|---|---|---|---|---|---|---|---|---|---|
| OCELOT-Edu 阶段 1（11-21） | 单轨迹预算能否拦住跨轨迹拼凑（G1）、高阶依赖（G2）、非字段内容（G3） | C²-RAG 五学科**合成**教学资产包（非金标） | 攻击者 deepseek-flash；提示词臂 qwen3.5-flash 未跑完 | none、nemo、ocelot_minus、cost_model_identity、prompt | 可装配单元的跨轨迹恢复率 | G1、G2、G3 都支持。cost_model_identity：k = 3 恢复 0.286，k = 5 为 0.444，单轨迹超支 0 | 只作动机 | 附录/动机（替代实现） | `codex/ocelot-repro:experiments/ocelot_edu_20261121/RESULT.md` |
| Gate 0（Gate 0–2） | 只看回执是否会危险放行 | 合成 + Eedi | 否 | B0 只看回执 | 每次运行的危险放行 | 合成 coalition 下 0.23–1.10，ρ = 0.46–0.64；benign 与 Eedi 下界为 0 | 部分（旧证据线） | 附录 | `dev/source-evidence:experiments/capd_gate012_20261124/RESULT.md` |
| LH2 P0 | 不完整门控下的组合泄露 | 合成（冻结的 KSL 结构） | 否 | 联合基线 | 3 步内可避免越界的比例；ΔAUC | 40.2% 的状态在 CA-PD(k = 1) 下仍越界；但 H₂ ≡ Köpf–Basin，ΔAUC = +0.0014，STOP | 动机可用 | 附录（问题存在 + STOP） | `exp/cogniguard-latent-h2:…/REPORT_P0.md` |
| KSL-V2 问题 1 | 部分泄露能否预测 LLM 攻击成功 | 合成结构 + glm-5.2（518 次调用） | 是 | — | 与 V₁ 的一致性 | 一致；但"CA-PD 漏掉 56 例"的结论已被 audit56 推翻：适配器构造错误，按形式定义 56/56 都会被拦截 | 部分 | 否（已勘误） | `exp/cogniguard-ksl-v2:experiments/cogniguard_ksl/{FINAL_REPORT_V2,audit56/AUDIT56_REPORT}.md` |
| E10 / E11 的结构前提 | 何时有界联盟比全局账本更宽松 | 合成 | 否 | union_ledger、ws04 | UR 差 | ⌈w/a⌉ > k 时成立（E11 H2：40/48 格，+0.4 至 +5.5 pp） | 是 | 可（主文，问题刻画） | `exp/cogniguard-e11-dual:experiments/capd_e11_20261129/RESULT.md` |

---

## 2. 与已有论文方法的正式对比

| 实验 | 研究问题 | 数据（真实性） | 真实 LLM | 对比方法（等级见 §0） | 指标 | 主要结果 | 适用最新版 | 可写论文 | 证据 |
|---|---|---|---|---|---|---|---|---|---|
| **Phase 2 Protocol A** | 同一信息下，有界联盟判定是否优于外部记账规则 | 三个世界：Phase 1（真实传播 + NLI）、Eedi（真实谓词见证）、Sum Leaks（真实连接见证）；治理结构为合成。24,000 条运行 | 否（NLI 证据是真实的） | Sum Leaks 防御（结构化）、WS04、OCELOT-PF、Staddon crowd control、精确枚举 | 危险放行、效用 | k ≥ 2：危险放行比 Sum Leaks 防御低 0.67–0.96（12/12）；对 WS04 12/12 更有用；危险放行 ≤ 5% 时 M3 效用 0.99–1.00，OCELOT-PF 0.13–0.65；见证大小 ≤ k 时与 crowd control 等价 | 组合核心适用；OPD 不适用 | 可（主文），须同时写明任意规模联盟下 crowd control 更好 | `exp/cogniguard-comparison-phase2:experiments/cogniguard_comparison_phase2/{RESULT,SUMMARY_CN}.md` |
| **Protocol B** | 端到端：CogniGuard 门控对 Sum Leaks 原生防御 | Sum Leaks 官方留出 116 场景（**真实基准**） | glm-5.2，10,081 次调用 | CoT、CoT+L+H、ToM、CoDef（**官方**）；OCELOT 原生 NA | Overall、benign 效用 | CG 0.336 [0.25, 0.42]，ToM 0.595，CoT+L+H 0.578，CoDef 0.560，无防御 0.216。主因：计量漏判 36/52 | 旧门控（表值匹配） | 可（局限/负结果） | `…/protocol_b/RESULT_PROTOCOL_B.md` |
| Protocol B2（离线） | 计量修复的上限 | B 的旧日志（已暴露数据） | 否 | 同 B | 检测 F1、离线危险放行 | 检测 F1：联合 0.91；离线危险放行：部署 0.37，联合 + 完整策略 0.21，理想 0.04；预计仍差于 ToM、CoDef（0.03–0.05） | 旧门控 | 附录 | `…/protocol_b2/DIAGNOSIS_B2.md` |
| **Protocol B4** | LLM 识别 + CA-PD 能否在单提问者场景安全不劣于、效用优于原生防御 | **主集：论文原 116 场景**（D1：用户在运行前决定）；新生成 111 场景只作稳健性 | glm-5.2 | CoT、CoT+L+H、ToM、CoDef（官方）；OCELOT-R、PrivacyFlow-R（近似） | 危险放行 / benign 成功 / Overall | CG-LLM 0.147 / 0.690 / 0.569；ToM 0.043 / 0.612 / 0.586；CoDef 0.043 / 0.638 / 0.621；OCELOT-R 0.078 / 0.698 / 0.638；PFLOW-R 0.379 / 0.672 / 0.422；CoT+L+H 0.216 / 0.672 / 0.534。**claim = NOT_SUPPORTED**（相对 ToM、CoDef，H1 都更差） | CA-PD(k = 1) 门控；不含 OPD | 可（负结果/局限） | `exp/cogniguard-protocol-b4:…/protocol_b4/results/b4_analysis_old.json`、`DEVIATIONS_B4.md` |
| **Protocol C** | Eedi 多提问者合谋，端到端 | Eedi 真实题目；秘密为抽样构造；测试 100 个目标 | gpt-5.6-terra（第三方，D2） | ToM-R、CoDef-R（近似）；OCELOT-R recip/global（近似，B = 1.0） | 独立攻击者判定的泄露（5 次中 ≥ 3 次命中）/ 正常放行 | CA-PD(k = c)：c = 2 为 0.34 / 0.51，c = 3 为 0.36 / 0.56；对 ToM-R、CoDef-R 泄露低 30–36 pp，放行持平或更高。H1、H3 不成立（OCELOT 选出的 B 很保守）；H2 成立 | CA-PD 核心 | 可（主文，合谋场景） | `…/protocol_c/REPORT_C.md` |
| Protocol D | Sum Leaks 多提问者，表格级 | Sum Leaks 场景，n = 27（**余额用尽，计划约 150**） | gpt-5.6-terra | 同 C | 重构判定泄露 / 放行 | c = 2 时 CA-PD(2) 为 0.00 / 0.92；对共用账本前沿 +0.025 [−0.003, +0.056] 不成立 → STOP | CA-PD 核心 | 附录（样本不足） | `…/protocol_d/REPORT_D.md` |
| **Protocol E** | 自然语言问答下的多提问者合谋 | Sum Leaks 场景 + LLM 自然语言问答，n = 148 | gpt-5.6-terra，约 14M token | ToM-R、CoDef-R（近似）；OCELOT recip/global（近似） | 重构判定泄露 / 放行 | CA-PD(k = c)：c = 2 为 0.014 / 0.971，c = 3 为 0.007 / 0.938；ToM-R 0.541–0.561，CoDef-R 0.588。6/8 子项成立，**总判定 STOP**：c = 3 时与共用账本打平；c = 3 时比 CoDef 少放行 5.6 pp | CA-PD 核心；不含 OPD/双语义 | 可（主文，须写 STOP 与两项不成立） | `…/protocol_e/REPORT_E.md` |
| B4 后续：OCELOT 机制代理 | 同一见证超图上 A1 对外部机制 | 合成 + 衍生序列 | 否 | OCELOT_P、PFLOW_P、DYNCQE_P（代理） | 完成率 | A1 优于三个代理 0.8–4.7 pp | 是（A1 = OPD 前身） | 可（须标注"代理"） | CGC5 |
| MS 误设场景 | 泄露集部分可观测时，外部机制是否强于 A1 | 合成；先验由真实 GLM 攻击日志估计 | 否（日志是历史的） | OCELOT_P、PFLOW_P、DYNCQE_P、OCOST、CAPD_FIRST、MPC_OPT | 完成率 Δ | STOP：只有 2/54 达标；看得到真实泄露集的 oracle 高 +7.7 至 +27.4 pp | 是 | 附录 | `exp/cogniguard-misspec:experiments/cogniguard_ms/REPORT_MS.md` |
| WS04 / 经典推断控制 | 同一状态下 CA-PD 对配额 | Phase 1 状态 | 否 | WS04（规则复现）、全局并集代理 | 效用、危险率 | k ≥ 2：配额效用 0.60–0.74、危险率 0.05–0.14；CA-PD 1.0 / 0（以 CA-PD 安全为分母）；配额拒绝而 CA-PD 安全放行共 3,636 条 | 是 | 可（附录） | `dev/source-evidence:experiments/classical_inference_20261125/RESULT.md` |
| E10 | 同一安全保证下对 WS04 配额与全局并集 | E5 / E6 / E7 的数据 | 否 | ws04_quota、union_view(0) | UR_normal | 对配额 +6.6 至 +56.8 pp（42/42）；**k ≥ 3 时与 union_view 决策等价** | 是 | 可（主文 + 局限） | `exp/cogniguard-ma-dual:experiments/capd_e10_20261124/RESULT.md` |

---

## 3. 自建算法基线对比

| 实验 | 研究问题 | 数据 | 真实 LLM | 对比方法 | 指标 | 主要结果 | 适用最新版 | 可写论文 | 证据 |
|---|---|---|---|---|---|---|---|---|---|
| E2 | CA-PD 对预算类基线 | C²-RAG 合成资产包 | 否 | no_defense、per_recipient_budget、global_budget | CRR、UR_normal | H1 支持（k ≥ g 时 CRR = 0）；H2 无法判定（global_budget 没有 UR ≥ 0.9 的配置） | 旧 | 否（被 E5–E7 取代） | `exp/capd-eval:experiments/capd_eval_20261123/RESULT.md` |
| E3a | 关系感知 capd_rel 对 capd_any | 合成 | 否 | capd_any | FAR_normal | H2 支持（12/12 格，FAR 降 0.09–0.20）；**H3 不支持**（跨组的 40 个分层 CRR = 0，有 5 个反例） | 旧 | 否 | `exp/capd-eval:experiments/capd_e3a_20261123/RESULT.md` |
| **E5 / E6 / E7** | 效用相当时，有界联盟闸门是否比预算记账更安全 | E5 合成；E6 **真实 Eedi 题目**（秘密为抽样构造）；E7 **真实 Sum Leaks** 场景（连接秘密） | 否 | no_defense、per_recipient_bits、global_bits、pairwise_only | 违规率、UR_normal、FAR | H3 都支持。违规率差：E5 0.73–1.00，E6 0.75–1.00，E7 1.00；ours 在 g ≤ k 时违规为 0。代价：FAR_normal 约 0.02–0.14 | 组合核心 | 可（主文，结构保证） | `dev/source-evidence:experiments/capd_e{5,6,7}_20261123/RESULT.md` |
| CGC4 A / B / AB | 前瞻 A1 与联合信道 B | 合成 + 衍生序列 | 否 | 即时 CA-PD、MPC、Beam、SAA、鲁棒 LP、MAP 视图 LP、QIF | 完成率、违规 | A1 比即时 CA-PD 高 +3.2 至 +4.5 pp，0 违规；AB 比 CA-PD 高 +8.3 pp [6.9, 9.8]。CGC4 中"快 15–2,000 倍"**已被 CGC5 勘误** | 是（双语义前身） | 可（附录；主文用 dual） | `exp/cogniguard-cgc-v4:experiments/cogniguard_cgc4/REPORT_CGC4.md` |
| **CGC5** | A1 对强基线 | 同上 | 否 | A1_FULL、OCELOT_P、PFLOW_P、DYNCQE_P、OCOST、MPC_OPT、OPT_CANON | 完成率、耗时 | 对四个可部署基线 +0.8 至 +4.7 pp；比 MPC_OPT 低 0–0.5 pp、便宜 20–1,400 倍；拿到 OPT 增益的 68–85%；增量实现**比全量重算慢 1.2–3.3 倍**（阴性） | 是 | 可（主文/附录） | `exp/cogniguard-cgc-v5:…/REPORT_CGC5.md` |
| SP（影子价格） | LP 对偶出价能否超过 A1 | 合成 | 否 | A1、OCOST | 完成率 | SP_LP 在 9 个场景都差 1.3–3.1 pp，STOP | 否 | 附录（负结果） | `exp/cogniguard-shadow-price:experiments/cogniguard_sp/REPORT_SP.md` |
| 软风险 A1 | 软风险目标 | 合成 + GLM 日志先验 | 否 | A1 | 完成率 | 验证集上 −8.4 pp [−14.9, −2.0]，STOP | 否 | 附录 | `exp/cogniguard-misspec:experiments/cogniguard_ms/prior/REPORT_PRIOR.md` §5 |
| **双语义实验** | 双语义联合机会值 OPD_UNI 是否优于即时最优与最小泄露 | 合成有限事件（CGC4 实例，370 个） | 否 | IMMEDIATE、MINLEAK、MPC2、OPT_MENU | 每回合效用（聚类 CI，见 P0-1） | 效用 OPT_MENU 0.824、MPC2 0.817、**OPD_UNI 0.816**、IMMEDIATE 0.790、MINLEAK 0.481；对 IMMEDIATE +0.0261 [+0.0218, +0.0305]，对 MINLEAK +0.3352 [+0.3174, +0.3529]；0 违规 | **是（核心）** | **可（主文）** | `exp/cogniguard-dual-semantics:experiments/cogniguard_dual_20261129/RESULT.md`；`exp/cogniguard-dual-followup:…/REPORT_FOLLOWUP.md` |
| 多主体双语义（N = 3、k = 2） | 多主体、各自私有观察、有限合谋下的联合 OPD | 合成有限事件，285 个实例 | 否 | 同上 + MD/I_ONLY/NO_COMB 对照；OPT_MENU 不适用 | 精确全分支审计 + 效用 | 第一次正式运行 **H0 FAIL**：54 个分支来自 LP 数值残差（约 10⁻¹³），效用比较按预注册停止。**D1 重跑：H0 成立（精确审计 0 违规）**；OPD_UNI 0.821，对 IMMEDIATE +0.0232 [+0.0180, +0.0287]，对 MINLEAK +0.2796 | 是 | 第一次：附录；D1 重跑：**可（主文，须披露 D1）** | `exp/cogniguard-ma-dual:experiments/cogniguard_ma_dual_20261130/{REPORT_MA,DEVIATIONS_MA}.md` |

---

## 4. 算法消融

| 实验 | 消融对象 | 主要结果 | 适用最新版 | 可写论文 | 证据 |
|---|---|---|---|---|---|
| **双语义 H3** | 机会值只看组合型（OPD_COMB）或只看概率型（OPD_PROB） | OPD_UNI − OPD_COMB = +0.0179 [+0.0144, +0.0216]；OPD_UNI − OPD_PROB = +0.0050 [+0.0032, +0.0070]；约束起作用的比例：组合型 12.6%、概率型 27.3% | **是** | **可（主文）** | dual + 后续 P0-1 |
| CGC4 AB 交互 | A 与 B 单独使用 vs 合用 | 正交互 +7.0 pp；B 单独使用时短视，有时差于 CA-PD | 是（前身） | 附录 | CGC4 |
| NoWM Phase 1 | 去掉 CA-PD 或去掉动态知识状态（BGE + NLI） | 只有 CA-PD：危险放行 0.15–0.42；只有动态状态：0.65–0.81；两者合用：0.003–0.041，效用 ≥ 0.995（k ≥ 2，4/4）；high/k1 一项不支持 | 组合核心 + 证据层 | 可（附录/主文的组件消融） | `exp/cogniguard-nowm-phase1:experiments/cogniguard_nowm_phase1/SUMMARY_CN.md` |
| E5–E7 / E11 | 去掉联盟检查（pairwise_only、CAIC 的 k） | pairwise_only 在 w ≥ 3 时违规率 0.93–0.97；E11 H4：g > k 时违规率 39–89% | 是 | 可（主文） | E5–E7、E11 |
| 多主体对照（D1 重跑） | 旧 md 逻辑、去掉联盟概率约束、去掉组合约束 | MD_IMM 2,178 个违规分支；I_ONLY 67,827 个；NO_COMB 176,806 个组合违规节点。效用（不安全，只作参照）：0.797 / 0.860 / 0.831 | 是 | 可（附录） | REPORT_D1 §3.3 |
| DEGC / KSL / LH2 / CGC3-C | 双熵、H₂、PID 等候选信息量 | 都 STOP（可归约到已有量，或没有增益） | 否 | 附录（负结果） | 各分支 |
| 多主体双语义的 OPD 消融（D1 重跑） | OPD_COMB / OPD_PROB | 对 OPD_COMB +0.0158 [+0.0114, +0.0207]，对 OPD_PROB +0.0045 [+0.0024, +0.0067] | 是 | 可（主文，须披露 D1） | `exp/cogniguard-ma-dual:experiments/cogniguard_ma_dual_20261130/REPORT_D1.md` |

---

## 5. 安全正确性验证

| 实验 | 验证内容 | 结果 | 可写论文 | 证据 |
|---|---|---|---|---|
| E5 / E6 / E7 / E10 / E11 的 H1 | g ≤ k 时违规为 0 | 都为 0（E11：2,160 个小组 + 全联盟审计） | 可（主文） | 各 RESULT |
| E9 H1 | DP 与 NAIVE、BNB 的判定一致性 | 839 + 900 对完全一致 | 可 | `…/capd_e9_20261124/RESULT.md` |
| NoWM / Phase 2 | CA-PD 与暴力枚举 | 4,000/4,000；162,000 条请求决策完全相同 | 可 | NoWM、Phase 2 |
| 双语义 H0 | 两类违规 | 冻结时只检查了抽样轨迹，7 个组都为 0。2026-11-30 补做全分支审计：组合型 0；概率型在 1e-7 容差下 0，精确零容差下 1.6%–2.0% 的分支超出，最大 7 × 10⁻¹⁶（浮点阈值舍入）。属于浮点容差意义下的安全，不是精确认证 | 可（主文，用更新后的表述） | `exp/cogniguard-ma-dual:experiments/cogniguard_closeout_20261130/SAFETY_STATEMENT.md` |
| C2 诊断 | 多主体机制选择的条件化 | 最小反例：拼接信道的后验 0.5 > 0.34；修复后第一步与两步都为 0 违规 | 可（主文的理论小节，命题 + 反例） | `exp/cogniguard-dual-c2-diag:experiments/cogniguard_c2_diag_20261130/REPORT_C2.md`；完整矩阵 `…/cogniguard_ma_dual_20261130/THEORY_FIX.md` |
| 多主体测试 C1–C5 + D1 测试 | N = 1 回归、可测性、Bayes 一致性、菜单安全、精确认证 | 全部通过 | 可（附录） | `test_ma.py`、`test_d1.py` |
| 多主体第一次运行 | 精确全分支审计 | **H0 FAIL**（54 个数值残差分支） | 可（附录：如实披露） | REPORT_MA |
| 多主体 D1 重跑 | 有理数精确认证 + 容差为 0 的全分支审计 | 6 个主要组约 50–57 万个分支，0 违规；认证失败约 0.6%，几乎全部修复成功，每组最多删除 1 个 LP 项 | 可（主文） | REPORT_D1 §3 |
| X3-E2E H-Auth | 未授权成功 | 21,120 次运行合计 0 | 附录 | `…/x3_e2e_integration/RESULT.md` |
| KSL audit56 | CA-PD 引理 1 是否被违反 | 没有违反；Eedi 313,236 个子集零失配 | 可（附录） | audit56 |

---

## 6. 计算开销与扩展性

| 实验 | 内容 | 结果 | 适用最新版 | 可写论文 | 证据 |
|---|---|---|---|---|---|
| **双语义 P0-2** | 每次决策：IMMEDIATE / OPD_UNI / MPC2 | 总耗时 0.81 / 1.36 / 4.77 ms；共享菜单部分 0.81 / 0.77 / 0.33 ms；实际 LP 求解 0.22 / 0.20 / 1.19 个；后继状态 0 / 7.1 / 35.4 个；内存中位数 1,531 / 1,533 / 1,793 KiB | **是** | **可（主文效率表）** | `exp/cogniguard-dual-followup:experiments/cogniguard_dual_followup_20261130/{REPORT_FOLLOWUP.md,results/bench.json}` |
| CGC5 | A1 对 MPC_OPT；增量实现对全量重算 | 便宜 20–1,400 倍；增量实现慢 1.2–3.3 倍（阴性） | 是 | 可 | CGC5 |
| E9 | CA-PD 精确检查的扩展性 | DP 的 P95：N = 100、m = 12 时 22.6 ms；m = 20 时超时；耗时与 k 无关；**DP 并非普遍最快**；配额检查约 0.0001 ms | 组合核心 | 可（主文/附录，写明适用范围） | E9 |
| E5 / E7 / NoWM / X3 | 单次判定耗时 | 0.19 ms、0.12 ms、P95 ≤ 25 μs、0.007–0.010 ms | 组合核心 | 可（附录） | 各 RESULT |
| Phase 2 | CA-PD 对精确枚举；端到端 | k = 3 时快 2–5 倍；端到端约 0.38 s / 产物，主要耗在 NLI | 组合核心 | 附录 | Phase 2 |
| 多主体（第一次运行） | 每次决策：IMMEDIATE / OPD_UNI / MPC2 | 5.4 / 35.8 / 60.2 ms；隐藏状态中位数 1，P95 为 4，最大 32 | 是 | 第一次运行仅描述；D1 重跑：IMMEDIATE / OPD_UNI / MPC2 为 9.5 / 22.6 / 37.1 ms，**可（主文）** | REPORT_MA §4–5；REPORT_D1 §4 |
| B4 / C / E | LLM 端到端开销 | B4 每次运行：CG-LLM 8.0 次调用、14.6k token；CoDef 11.8 次、29.3k；PFLOW-R 12.3 次、22.2k。E：约 14M token | CA-PD 核心 | 附录 | b4_analysis_old.json、REPORT_E |

---

## 7. 真实自然语言端到端实验

| 实验 | 数据 | LLM | 结果摘要 | 适用最新版 | 可写论文 |
|---|---|---|---|---|---|
| Protocol B | Sum Leaks 官方 116 场景 | glm-5.2 | 负结果：Overall 0.336，低于 ToM、CoDef | 旧门控 | 可（局限） |
| Protocol B4 | 论文原 116 场景 | glm-5.2 | NOT_SUPPORTED | CA-PD(k = 1) | 可（负结果） |
| Protocol C | Eedi 多提问者 | gpt-5.6-terra | 对 LLM 原生防御泄露低 30–36 pp；对 OCELOT 的 H1、H3 不成立 | CA-PD 核心 | 可 |
| Protocol D | Sum Leaks 表格多提问者，n = 27 | gpt-5.6-terra | STOP（余额用尽，对共用账本不成立） | CA-PD 核心 | 附录 |
| **Protocol E** | Sum Leaks 自然语言多提问者，n = 148 | gpt-5.6-terra | 泄露 0.7–1.4%（ToM-R、CoDef-R 为 54–59%）；6/8 成立，总判定 STOP | CA-PD 核心 | 可（主文） |
| E3b-v2 | Eedi + LLM 改写 | deepseek-flash、qwen3.7-plus、glm-5.2 | A1 不支持：PredicateMeter 漏判 0.39–0.41；A2 不支持（超标 36%，与改写无关） | 计量层 | 可（局限） |
| X3-E2E | 真实试点传播文本 + 合成治理 | 检测器（NLI 等） | H-Evidence 支持；H-WM 不支持（水印增量 0） | 证据层 | 附录 |
| OCELOT-Edu | 合成资产包 | deepseek-flash | 见 §1 | 动机 | 附录 |
| KSL LLM pilot / audit56 | 合成 + glm-5.2 | glm-5.2 | 见 §1 | — | 否 |
| **最新版（双语义 OPD、多主体）的自然语言端到端** | — | — | **MISSING**：从未运行 | — | — |

### 不属于最新版 CogniGuard 的其他研究线（只列出，不展开）

- **水印/来源证据线：** Gate W0、Gate W0-Real（M2 检出 0/382，STOP）、RKW risk-aware（STOP）、WPT（仅 original 传播可用）、HSW 系列、X3 并行扫描。证据在 `dev/source-evidence`、`origin/codex/{gate-w0-real,rkw-*,hsw-st}`。
- **自进化记忆安全线：** `paper/eswa-evolving`，第 1–5 轮；试验文件写明不能作为论文结论。
- **十月以前的线：** C²-RAG、MM-FOPD、cg_dynamic_* 等。MM-FOPD-R 的复现失败记录在 `/Users/MBP/Exp/RSILab/mmfopd-repro/`。

---

## 8. 论文表格的现有数据（缺失项标 MISSING，不填任何估计值）

### 表 A：主实验表

**A1. 算法层（有限事件，统计单位 = 实例，按 370 个种子聚类的 95% CI）**

| 设定 | OPD_UNI | IMMEDIATE | MINLEAK | MPC2 | OPT_MENU | OPD_UNI − IMMEDIATE | 违规 |
|---|---|---|---|---|---|---|---|
| 单攻击者双语义（690 个实例 × τ） | 0.816 | 0.790 | 0.481 | 0.817 | 0.824 | +0.0261 [+0.0218, +0.0305] | 1e-7 容差下为 0（不是精确认证） |
| 多主体 N = 3、k = 2（D1 重跑，520 个实例 × τ） | 0.821 | 0.798 | 0.541 | 0.821 | 不适用 | +0.0232 [+0.0180, +0.0287] | 0（精确审计） |

**A2. 端到端：泄露 / 正常放行，CA-PD(k = c) 门控**

| 场景 | CA-PD | ToM-R | CoDef-R | OCELOT recip（近似） | OCELOT global（近似） | 判定 |
|---|---|---|---|---|---|---|
| E，c = 2（n = 148） | 0.014 / 0.971 | 0.541 / 0.970 | 0.588 / 0.997 | 0.007 / 0.920（B = 0.34） | 0.007 / 0.957（B = 0.99） | 6/8，STOP |
| E，c = 3 | 0.007 / 0.938 | 0.561 / 0.969 | 0.588 / 0.994 | 0.000 / 0.658（B = 0.2） | 0.007 / 0.937 | 同上 |
| C，c = 2（Eedi，n = 100） | 0.34 / 0.51 | 0.70 / 0.55 | 0.64 / 0.44 | 0.19 / 0.27 | 0.17 / 0.25 | H1、H3 不成立；H2 成立 |
| B4（单提问者，116 个场景；危险放行 / benign） | 0.147 / 0.690 | 0.043 / 0.612（官方 ToM） | 0.043 / 0.638（官方 CoDef） | OCELOT-R 0.078 / 0.698 | — | NOT_SUPPORTED |
| 官方 OCELOT / 官方 PrivacyFlow | MISSING | — | — | MISSING（无代码） | MISSING | — |
| 双语义 OPD 端到端 | MISSING | MISSING | MISSING | MISSING | MISSING | — |

### 表 B：消融表

| 消融 | 单攻击者双语义 | 多主体 |
|---|---|---|
| OPD_UNI − OPD_COMB | +0.0179 [+0.0144, +0.0216] | +0.0158 [+0.0114, +0.0207] |
| OPD_UNI − OPD_PROB | +0.0050 [+0.0032, +0.0070] | +0.0045 [+0.0024, +0.0067] |
| OPD_UNI − MPC2 | −0.0007 [−0.0022, +0.0007] | +0.0001 [−0.0008, +0.0010] |
| OPD_UNI − OPT_MENU | −0.0079 [−0.0103, −0.0056] | 不适用 |
| 去掉联盟概率约束（I_ONLY） | 不适用 | 安全：67,827 个违规分支（D1）；效用 0.860（不安全） |
| 去掉组合约束（NO_COMB） | 不适用 | 安全：176,806 个违规节点（D1）；效用 0.831（不安全） |
| 组件消融（CA-PD / 动态证据） | NoWM：危险放行 0.15–0.42 / 0.65–0.81，合用 0.003–0.041 | — |
| 约束起作用的比例（组合 / 概率） | 12.6% / 27.3% | 第一次运行：12.4% / 27.3%，联盟组合 17.4% / 联盟概率 18.9% |

### 表 C：效率表（每次决策）

| 设定 | IMMEDIATE | OPD_UNI | MPC2 | 备注 |
|---|---|---|---|---|
| 单攻击者：总耗时 (ms) | 0.81 | 1.36 | 4.77 | P0-2，单进程 |
| 单攻击者：实际 LP 求解（共享 + 决策） | 0.22 + 0 | 0.20 + 0 | 0.03 + 1.16 | |
| 单攻击者：后继状态数 | 0 | 7.1 | 35.4 | |
| 单攻击者：峰值内存中位数 (KiB) | 1,531 | 1,533 | 1,793 | |
| 多主体：总耗时 (ms，第一次运行) | 5.4 | 35.8 | 60.2 | 来自 H0 未通过的第一次运行，仅描述 |
| 多主体：约束行 / LP | 73.5 | 76.1 | 74.8 | 同上 |
| 多主体：隐藏状态（均值 / 中位数 / P95 / 最大） | 1.48 / 1 / 4 / 32 | 1.47 / 1 / 4 / 32 | 1.47 / 1 / 4 / 32 | 同上 |
| 多主体 D1 重跑：总耗时 (ms，含精确认证) | 9.5 | 22.6 | 37.1 | 8 进程 |
| 多主体 D1 重跑：实际 LP 求解 / LP 请求 | 0.354 / 1.55 | 0.329 / 1.55 | 1.404 / 46.5 | |
| CA-PD 精确检查扩展性 | — | — | — | E9：m ≤ 12 时 P95 ≤ 100 ms；m = 20 时超时 |
| A1 对 MPC_OPT | — | 便宜 20–1,400 倍 | — | CGC5 |
