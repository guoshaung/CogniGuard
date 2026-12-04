# V6 稿件：主张—证据对照表

- **证据来源：** `exp/cogniguard-v6` @ `3e7d334`，`experiments/v6/paper_package/CLAIM_LEDGER.md`（编号）与 `RESULTS_TABLES.md`（数字）。
- **标签：** THEORETICAL / OFFLINE / RUNTIME / REAL-HOST / UNVERIFIED。
- **"位置"** 指 `main.tex` 中的节或表标签。

| 稿件位置 | 主张（稿件中的表述要点） | 标签 | 账本编号 | 数字 / 原始出处 |
|---|---|---|---|---|
| §3.2 式 (1)–(4)，定义 1 | Inv_k = 所有 \|C\|≤k 视图上 Comb ∧ Prob；π_C^0 = P(S\|K_C^0)；Prob 为逐步阈值 max(τ, V1(步前信念))，在策略诱导的联合信道下计算 | THEORETICAL（定义） | A1, C1 | V6_METHOD_FREEZE §2；METHOD_IDENTITY §2.2；THEORY §1；`ma.py` audit |
| §3.3 | k 是策略参数，不是合谋人数；组合侧单调，k=N 时等价于全局账本；概率侧不单调，需逐视图检查 | THEORETICAL | A1–A3 | V6_K_POLICY §1–2 |
| §3.3 | 授权范围未知时：全局保守（组合）+ INSUFFICIENT（概率）；K-POL 未验证 | 设计 / UNVERIFIED | A10 | V6_K_POLICY §3 |
| §3.1、§3.4 | 四类信道及二级子类；威胁模型与假设 A1–A4；哈希链不证明证据完整 | 定义 | — | V6_THREAT_MODEL；V6_CHANNEL_SPEC；METHOD_IDENTITY §2.7 |
| §4.2、§4.4 | 离线多主体策略按请求者信息集决策（可模拟）；宿主 B3 组合闸门按实际持有决策，拒绝构成 C3 信道；多主体概率约束未接入宿主；四个实现层级；审计→控制对账未实现 | RUNTIME / OFFLINE / UNVERIFIED | B5, B6, B7, E8 | V6_METHOD_FREEZE §3–4 与第 64 行；V6_CHANNEL_SPEC 第 55–56 行；EB4A_STATUS |
| §5.1 命题 1，附录 A.1 | 只审计实际机制不可靠（存在性）；选择是视图信息集的函数时精确（充分条件）；V-a / V-b 充要刻画；C2 充分不必要；0.340 对 0.500 | THEORETICAL | B2, C6 | POLICY_AWARE_VALUE v2 §1–2；METHOD_IDENTITY §2.5。数值实例未重新推导 |
| §5.1 命题 2–3，附录 A.1 | 组合侧两点判定精确；概率侧关于补全不单调（三值反例 0.8 / 0.45 / 0.471，本稿新给，手工验算） | THEORETICAL | B1, B2 | METHOD_IDENTITY §2.5（原二值反例在 max_s 语义下不成立，已替换） |
| §5.1 定理 1，附录 A.1 | A1、A2 下 PASS 与 VIOLATION 都可靠；假设失效时无保证 | THEORETICAL | E5 | METHOD_IDENTITY §2.5、§2.7 |
| §5.2，附录 A.2 | OPD 的价值函数结构：阈值不漂移、凹 / 正齐次 / 超可加、割平面通用、机会成本符号、非次模非超模 | THEORETICAL | D1, D2 | opd_vfa_20261203/THEORY.md |
| §5.2，附录 A.3 | 组合侧期望最优 CR ≤ 1/β；概率侧可无界；K-OPD 对任务集合 J、初始信念在 Kern_J 内时 CR ≤ 1/β；只对菜单模型成立 | THEORETICAL | D4 | A3_PROOF.md |
| §6.2 表 `tab:ek1`，图 `fig:kcost`、`fig:gap` | 14 个 (N, k, 方法) 组合的效用、相邻级差与 CI、各规模视图违规数、视图数、LP 次数、墙钟；代价 96%–98% 在 1→2；k = 2 时三人视图残余 2%–14%；N = 4、k = 3 无四人违规（生成器结果）；部署四例为示例 | OFFLINE；部署示例与动态 k 为 UNVERIFIED | A4–A10, D6 | `ek1_main_N{3,4}_summary.json`（哈希一致）；EK1_RESULT.md |
| §6.3 表 `tab:dual` | 484 / 1,009；D1 6 组 0/0；阳性对照 67,827；D1 H3 +0.0158 / +0.0045；首次正式运行失败 | RUNTIME + OFFLINE | B3, B4, B5 | V4_PAPER_HANDOFF §3A；REPORT_D1 |
| §6.4 | OPD 0.026、0.0232、0.2796；与 MPC2 无差异；V0 / OULAD 无增益；K-OPD：690 中 606 个有非空 J*（278 个初始信念在全集核内），81/606 超界，225 个范围外无穷大 | OFFLINE | D3, D4, D5 | V15_RESULT.md；KOPD_RESULT.md |
| §6.5 表 `tab:ev1` | A0/A1 FAR = 1；A4 = Oracle；版本错配 16 个错放；两点判定 2,885,469 一致 | OFFLINE | C6, E4, E6, E7 | EV1_RESULT.md |
| §6.6 表 `tab:external`、`tab:structured` | 外部方法类型；0.924 对 0.932，**没有**效用优势；OCELOT-R 失败归因于我们的配置 | RUNTIME（代理）/ 概念 | B8 | RELATED_WORK.md；V4 §3A |
| §6.7 表 `tab:rep0` | 48 = 12 场景 × 4 组 × 1 次；表为 10 个组合型场景（40 个实例）；应拦截 3 / 7 / 4 / 8；VDR 0/3、5/7、3/4、7/8；FPR 0/18、0/27、4/30、1/23；S3 只有 B3 有应拦截决策；S2b 按 k_eval = 3 只有 B2 拦下；正常任务 1 / 1 / 2 / 3（失败均为空回答）；S8 26/26 | REAL-HOST（qwen2.5:7b，每格 n = 1） | A11, C2, C3, E2–E4 | PROTOCOL_OPENMAIC；DEVIATIONS_OPENMAIC；`analyze_openmaic.py`；分母为在冻结记录的副本上重算（比率与 T6 一致） |
| §6.8 | 25 = 4 个自然条件 × 5 + 1 个校准条件 × 5；自然条件 0/5 × 4，增益 0；隐含示例 2 次（q3）；校准 4/5、0/15 | REAL-HOST（gpt-5.6-sol） | A12, C2 | NATURAL_RESULT.md |
| §6.8 | 18 = 6 条件 × 3；机会 4 次：B0、B1、B3（每会话账本）各 1 次均重构，B3（持久账本）1 次被拒绝；其余 11 / 2 / 1 | REAL-HOST（gpt-5.6-sol） | A13 | `runs/accum_analysis.json`（18 条逐条核对） |
| §6.10 | 白板 2/9 → 0/9，是功能损失；7/9 教师自称白板不可用；受保护子实验无信息量；旁路不是第五类信道 | REAL-HOST（负面） | F2 | ACCUM_WB_RESULT.md |
| §6.9 表 `tab:channels`，图 `fig:channels`(b) | 信道—证据—覆盖矩阵；拒绝依赖同伴隐藏持有；15/15 误判；精确计量下拒绝 = 确认 | RUNTIME（结构化，未预注册，含反事实） | C4, C5 | EC3A_RESULT.md |
| §6.9 图 `fig:channels`(a) | E-C2：36/120 对 0/120；30/120 对 7/120；T1 23/30、T2 13/30、T3 / T4 0/30；保守后验 0.447 未达 0.5；计量 13/36；88/120 对 20/120；LR 4.4（下界 2.66）与拒绝后验 0.33 / 0.23 为反事实计算，未运行 B3 | REAL-HOST（gpt-5.6-sol，240 次探测）；反事实部分为 RUNTIME | C-CH1–C-CH4 | PROTOCOL_EC2.md；EC2_RESULT.md |
| §6.9 | 时间：16.6 s 对 5.9 s，AUC 0.93，n = 12/81，有混杂 | REAL-HOST（探索） | C7 | EC4A_RESULT.md |
| 附录 B 表 `tab:mlas` | MLAS 25 格证据状态；没有 LLM-E2E | RUNTIME / SIM / UNIT | — | `exp/cogniguard-system-integration:results/system_validation/mlas/MATRIX_V3_POST_INTEGRATION.md` |
| §7 | 审计→控制对账未实现；确认、拒绝、时间信道未防护；Yuxi / MedAgentSim 未运行 | UNVERIFIED | C8, E8, E9, F3 | LIMITATIONS.md |
