# V6 稿件：主张—证据对照表

- **证据来源：** `exp/cogniguard-v6` @ `3e7d334`，`experiments/v6/paper_package/CLAIM_LEDGER.md`（编号）与 `RESULTS_TABLES.md`（数字）。
- **标签：** THEORETICAL / OFFLINE / RUNTIME / REAL-HOST / UNVERIFIED。
- **"位置"** 指 `main.tex` 中的节或表标签。

| 稿件位置 | 主张（稿件中的表述要点） | 标签 | 账本编号 | 数字 / 原始出处 |
|---|---|---|---|---|
| §3.2 Def. 1 | Inv_k = 所有 \|C\|≤k 视图上 Comb ∧ Prob，在策略诱导的联合信道下计算 | THEORETICAL（定义） | A1, C1 | V6_METHOD_FREEZE §2；`md.make` |
| §3.3 | k 是策略参数，不是合谋人数；组合侧单调，k=N 时等价于全局账本；概率侧不单调，需逐视图检查 | THEORETICAL | A1–A3 | V6_K_POLICY §1–2 |
| §3.3 | 授权范围未知时：全局保守（组合）+ INSUFFICIENT（概率）；K-POL 未验证 | 设计 / UNVERIFIED | A10 | V6_K_POLICY §3 |
| §3.4 | 威胁模型与假设 A1–A4 | 定义 | — | V6_THREAT_MODEL |
| §4.5 | 四个实现层级：运行时 / 离线 + 在线等价 / 宿主中只有 B3 / 无闭环 | RUNTIME / OFFLINE / UNVERIFIED | B5, B6, B7, E8 | V6_METHOD_FREEZE §3–4；EB4A_STATUS |
| §5.1 Prop. 1 | 只审计实际机制不可靠；0.340 对 0.500；C2 条件 | THEORETICAL | B2, C6 | METHOD_IDENTITY §2.5；POLICY_AWARE_VALUE §2 |
| §5.1 Prop. 2–3 | 组合侧两点判定精确；概率侧不能（0.2 / 0.5 / 0.8 反例） | THEORETICAL | B1, B2 | METHOD_IDENTITY §2.5 |
| §5.1 Thm. 1 | A1、A2 下不会错判 PASS | THEORETICAL | E5 | METHOD_IDENTITY §2.5 |
| §5.2 | OPD 的价值函数结构（引理 1–3，命题 4–7） | THEORETICAL | D1, D2 | opd_vfa_20261203/THEORY.md |
| §5.2 | 组合侧期望最优 CR ≤ 1/β；概率侧可无界；K-OPD 在 J* 内 ≤ 1/β | THEORETICAL | D4 | A3_PROOF.md |
| §6.2 表 `tab:ek1`，图 `fig:kcost`、`fig:gap` | 受保护视图 0 违规；k=1 时二人视图 441/382 等；代价集中在 1→2；N=4 k=3 无四人视图违规（生成器性质）；开销最高 4.09× | OFFLINE | A4–A9, D6 | ek1/EK1_RESULT.md；`ek1_main_N{3,4}_summary.json`（哈希一致） |
| §6.3 表 `tab:dual` | 484 / 1,009；D1 6 组 0/0；阳性对照 67,827；D1 H3 +0.0158 / +0.0045；首次正式运行失败 | RUNTIME + OFFLINE | B3, B4, B5 | V4_PAPER_HANDOFF §3A；REPORT_D1 |
| §6.4 | OPD +0.026、+0.0232、+0.2796；与 MPC2 无差异；V0/OULAD 无增益；V15 / KOPD 数字 | OFFLINE | D3, D4, D5 | V15_RESULT.md；KOPD_RESULT.md |
| §6.5 表 `tab:ev1` | A0/A1 FAR = 1；A4 = Oracle；版本错配 16 个错放；两点判定 2,885,469 一致 | OFFLINE | C6, E4, E6, E7 | EV1_RESULT.md |
| §6.6 表 `tab:external`、`tab:structured` | 外部方法类型；0.924 对 0.932，**没有**效用优势；OCELOT-R 失败归因于我们的配置 | RUNTIME（代理）/ 概念 | B8 | RELATED_WORK.md；V4 §3A |
| §6.7 表 `tab:rep0` | rep0 四组数字；S2 / S3 / S2b；S4 FAR = 1；S10 后验 0.75–0.88；S8 26/26 | REAL-HOST（qwen2.5:7b，每格 n = 1） | A11, C2, C3, E2–E4 | RESULTS_TABLES T6 |
| §6.8 | 自然交互 0/5 × 5，增益 0；隐式示例 2 次 | REAL-HOST（gpt-5.6-sol，n = 25） | A12, C2 | NATURAL_RESULT.md |
| §6.8 | 跨会话：每会话账本漏 1/1，持久账本拦 1/1 | REAL-HOST（gpt-5.6-sol，R = 3） | A13 | ACCUM_WB_RESULT.md |
| §6.8 | 白板 2/9 → 0/9，是功能损失；受保护子实验无信息量 | REAL-HOST（负面） | F2 | ACCUM_WB_RESULT.md |
| §6.9 图 `fig:channels`(b) | 拒绝依赖同伴隐藏持有；15/15 误判；精确计量下拒绝 = 确认 | RUNTIME（结构化，含反事实） | C4, C5 | EC3A_RESULT.md |
| §6.9 图 `fig:channels`(a) | E-C2：30.0% 对 0%；25.0% 对 5.8%；T1 76.7%；保守后验 0.447 未达 0.5；13/36；73.3% / 16.7%；LR ≈ 4.4（下界 2.66，反事实） | REAL-HOST（gpt-5.6-sol，240 次探测） | C-CH1–C-CH4 | EC2_RESULT.md；T10 |
| §6.9 | 时间：16.6 s 对 5.9 s，AUC 0.93，n = 12/81，有混杂 | REAL-HOST（探索） | C7 | EC4A_RESULT.md |
| §6.10 表 `tab:mlas` | MLAS 25 格证据状态：14 INT / 1 DES / 7 NS / 3 N/A；没有 LLM-E2E | RUNTIME / SIM / UNIT | — | `exp/cogniguard-system-integration:results/system_validation/mlas/MATRIX_V3_POST_INTEGRATION.md` |
| §7 | 无闭环；确认、拒绝、时间信道未防护；Yuxi / MedAgentSim 未运行 | UNVERIFIED | C8, E8, E9, F3 | LIMITATIONS.md |
