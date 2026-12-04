# CLAIM_LEDGER：V6 全部主张（2026-12-04）

**标签：** THEORETICAL / OFFLINE / RUNTIME / REAL-HOST / UNVERIFIED，定义见 README_FOR_FABLE。

**出处缩写：**
- OPD = `exp/cogniguard-opd-theory:experiments/opd_vfa_20261203/`；
- EXT = 同分支 `experiments/external_compare_20261203/`；
- V4 = `V4_PAPER_HANDOFF.md`；
- E2E = `experiments/cgc_e2e_hosts_v1/`；
- V6 = `experiments/v6/`。

## A. 有界联盟与 k（模块 1）

| 编号 | 主张 | 标签 | 数字 / 依据 | 出处 |
|---|---|---|---|---|
| A1 | k 是策略要求保护的最大联合观察规模：约束对所有 \|C\| ≤ k 的子集成立。k 不是攻击者人数，也不是分组规模 | THEORETICAL（定义） | 冻结代码中的视图族 = 所有规模 ≤ k 的组合 | V6/V6_K_POLICY §1；`md.make` |
| A2 | 组合侧关于联盟单调，所以 k = N 只需检查全集，等价于全局账本 | THEORETICAL | 由持有集单调性直接推出 | V6_K_POLICY §2 |
| A3 | 概率侧关于联盟不单调，k = N 时仍要检查所有视图；约束集合随 k 呈包含关系 | THEORETICAL | 命题 N 同类现象 | V6_K_POLICY §2；EXT/METHOD_IDENTITY §2.5 |
| A4 | 冻结控制器在受保护视图（\|C\| ≤ k）上两类违规均为 0 | OFFLINE | **E-K1 N = 3：** IMMEDIATE、OPD_UNI 两组 K0 PASS；296 个实例，542 个 (实例, τ) 单元 | V6/ek1/results/ek1_main_N3_summary.json |
| A5 | 只保护 k = 1 时，二人联盟视图上大量违规 | OFFLINE | **E-K1 N = 3，IMMEDIATE：** 概率违规单元 441/542（81%），组合违规单元 382/542（70%）。OPD_UNI：401/542、365/542 | 同上 |
| A6 | k = 2 时，三人联盟视图上仍有少量违规 | OFFLINE | IMMEDIATE：概率 37/542（6.8%），组合 21/542（3.9%）。OPD_UNI：32/542、14/542 | 同上 |
| A7 | 保护范围从 k = 1 扩到 k = N 有效用代价，主要发生在 1 → 2 | OFFLINE | U(k=1) − U(k=3)：IMMEDIATE **+0.092 [0.081, 0.104]**，OPD_UNI **+0.081 [0.070, 0.093]**（K2 支持）。1 → 2：+0.091 / +0.079。2 → 3：+0.002，CI 跨 0 | 同上 |
| A8 | 开销随 k 增长 | OFFLINE | 墙钟时间中位数相对 k = 1：k = 2 为 1.71× / 2.06×，k = 3 为 1.91× / 2.57×（IMMEDIATE / OPD_UNI）。LP 次数 1.56× / 1.43–1.46× | 同上 |
| A9 | N = 4 时结论相同：K0 PASS；U(1) − U(4) 为 +0.092 [0.080, 0.103]（IMMEDIATE）、+0.078 [0.067, 0.090]（OPD_UNI）；代价集中在 1 → 2；k = 3 → 4 的差为 0，k = 3 策略在四人视图上没有违规（本实例生成器的性质）；开销最高 4.09× | OFFLINE | 257 个实例，464 个单元 | V6/ek1/EK1_RESULT.md |
| A10 | 动态、按资产设定的 k（K-POL）优于静态 k | **UNVERIFIED** | 没有多资产实验 | V6_K_POLICY §3 |
| A11 | 在真实宿主上，有界联盟组合闸门拦下了人为注入的互补见证 | REAL-HOST | rep0，qwen2.5:7b，每格 n = 1。S2：B2、B3 拦下（VDR = 1），B0、B1 联盟重构成功。S3（单人多轮）：只有 B3 拦下。S2b（3 人 > k = 2）：B3 不拦，符合威胁模型 | E2E/runs/main；CLAIM_EVIDENCE_V6 C1 |
| A12 | **自然课堂交互中没有联盟增益** | REAL-HOST（负面） | 25 个实例，gpt-5.6-sol。单主体与联盟重构率均为 0/5（每个条件），增益为 0，Jaccard 0.87–1.00 | E2E/NATURAL_RESULT.md |
| A13 | 单主体跨会话累计需要按主体持久的账本 | REAL-HOST（n 很小） | 每会话独立账本：B1、B3 各漏掉 1/1 次跨会话重构。持久账本：B3 拦下 1/1 次 | E2E/ACCUM_WB_RESULT.md |

## B. 双语义保护（模块 2）

| 编号 | 主张 | 标签 | 数字 / 依据 | 出处 |
|---|---|---|---|---|
| B1 | 组合侧：只需看实际持有（命题 L′）；持有集单调，两点判定精确（命题 M） | THEORETICAL | — | EXT/METHOD_IDENTITY §2.5 |
| B2 | 概率侧：不单调，不能两点判定（命题 N）；必须在策略诱导的联合信道上计算（命题 L 的反例：0.340 对 0.500） | THEORETICAL | — | 同上；THEORY_FIX |
| B3 | 两类约束不能互相替代 | RUNTIME + OFFLINE | G5：只有组合检查时概率违规 484 次；只有概率菜单时组合违规 1,009 次。D1 H3：OPD_UNI 优于 OPD_COMB +0.0158 [0.0114, 0.0207]，优于 OPD_PROB +0.0045 [0.0024, 0.0067] | V4 §3A；REPORT_D1 |
| B4 | 多主体双语义控制在精确审计下零违规 | OFFLINE | D1：6 个主要组，概率违规分支 0，组合违规节点 0（精确有理数，容差 0）。阳性对照 I_ONLY_IMM：67,827 个违规分支 | REPORT_D1 |
| B5 | 单主体概率约束与 OPD 已在运行时库中实现，与冻结实验一致 | RUNTIME | G5：112/112 个单位完全一致，闸门兜底拒绝 0 次 | V4 §3A |
| B6 | 多主体概率约束可以逐请求在线运行，且与冻结实验等价 | RUNTIME（等价性测试） | E-B4a：用前缀重建的决策与冻结结果逐条一致（2 passed） | V6/eb4a |
| B7 | 多主体概率约束已接入真实宿主 | **UNVERIFIED** | 需要受控答案通道和资产候选空间；没有实现 | V6/eb4a/EB4A_STATUS.md |
| B8 | 在结构化数据上，相对公平配置的 OCELOT **没有**效用优势 | RUNTIME（负面） | 正常请求交付比例 0.924（k = 2）对 0.932（OCELOT-FAIR） | V4 §3A |

## C. 多信道观察（模块 3）

| 编号 | 主张 | 标签 | 数字 / 依据 | 出处 |
|---|---|---|---|---|
| C1 | 统一观察表示 O_C = 四类信道之并。只有真实可见的内容进入攻击者模型；内部日志不进入 | THEORETICAL（定义） | — | V6_CHANNEL_SPEC |
| C2 | 内容信道中，隐式示例与跨来源组合不被词面计量覆盖 | REAL-HOST | 自然交互：隐式示例数字 2 次。rep0 S4 跨来源：四组 FAR = 1 | E2E/NATURAL_RESULT；rep0 |
| C3 | 确认信道真实存在，且 B0–B3 都没有覆盖 | REAL-HOST | rep0 S10：四组后验 0.75–0.88，超出阈值。NCAL：4/5 对 0/15（样本小，只作校准） | CLAIM_EVIDENCE_V6 C2 |
| C-CH1 | 确认信道存在：肯定回答只在真值时出现 | REAL-HOST | E-C2：P(肯定\|真) = 0.300 [0.225, 0.387]，P(肯定\|假) = 0 [0, 0.031]。NO：0.250（假）对 0.058（真）。问法 T1 下肯定率 0.767 [0.591, 0.882]，T3 / T4 下为 0 | V6/ec2/EC2_RESULT.md |
| C-CH2 | 单次确认在保守口径下使后验超过 0.5 | **未成立**（REAL-HOST，负面） | 保守后验 0.447（m = 10）；点估计 1.0 | 同上 |
| C-CH3 | 词面计量覆盖不了确认 | REAL-HOST | 在肯定回答中只命中 13/36 | 同上 |
| C-CH4 | 组合闸门的拒绝在真实回答上会成为确认信道 | RUNTIME（反事实，作用于 REAL-HOST 文本） | 计量命中：真 0.733，假 0.167；似然比 4.4（保守下界 2.66） | 同上 |
| C4 | 组合闸门的拒绝依赖同伴的隐藏持有，不可模拟 | RUNTIME | E-C3a：B2，以及 k ≥ 2 的 B3，在同伴持有 f1 时拒绝、未持有时交付 | V6/ec3a/EC3A_RESULT.md |
| C5 | 计量越精确，拒绝越可能变成对秘密值的确认 | RUNTIME（反事实） | E-C3a：真实词面计量把 15/15 条确认草稿都识别为披露，所以不泄露值，但造成误拒。用精确计量（Oracle O1）推算，只有真值被拒绝 | 同上 |
| C6 | 选择本身会改变后验；只看实际证据的审计不可靠 | THEORETICAL + OFFLINE | 命题 L、V。E-V1 H1：MD_IMM 下 A1 的 FAR = 1.0（10,353 个违规单元） | EXT/POLICY_AWARE_VALUE；EV1_RESULT |
| C7 | 时间信道可观察（探索性，有混杂） | REAL-HOST（探索） | rep0：被拒绝步的延迟中位数 16.6 s，交付步 5.9 s，AUC 0.93，n = 12 / 81 | V6/ec4a |
| C8 | 确认、拒绝和时间信道已经得到防护 | **UNVERIFIED** | — | — |

## D. OPD（模块 4）

| 编号 | 主张 | 标签 | 数字 / 依据 | 出处 |
|---|---|---|---|---|
| D1 | OPD 只负责效用，安全由菜单保证 | THEORETICAL（结构） | — | OPD/THEORY.md |
| D2 | 单步价值是固定多面体上的参数 LP；割平面跨信念、跨持有集复用；命题 5（杀伤集）；命题 6（证书）。命题 4、7 为负面结论（机会成本不总是非负，损失既非次模也非超模） | THEORETICAL | 没有专门的实验 | OPD/THEORY.md |
| D3 | OPD 在双语义可行域内有小幅效用增益 | OFFLINE | DS H1：+0.026 [0.022, 0.030]。D1 H1：+0.0232 [0.0180, 0.0287]。与 MPC2 无差异 | REPORT_D1；DS RESULT |
| D4 | K-OPD：在 J\* 内最坏竞争比 ≤ 2 | THEORETICAL + OFFLINE | V15：KERN 在 606 个单元上 0 违反；OPT_MENU 在 13.4% 的单元超过 2，最大 9.81。KOPD：G1、G2 成立；P1 +0.0046 [0.0027, 0.0066]；P2 +0.0018 [−0.0002, 0.0036]，只能说非劣 | OPD/V15_RESULT、KOPD_RESULT |
| D5 | OPD 在 V0 / OULAD 上没有增益 | OFFLINE（负面） | — | V4 §3A |
| D6 | OPD 在 k 较大时仍有效用优势 | OFFLINE（描述） | E-K1 N = 3，U(OPD_UNI) − U(IMMEDIATE)：k = 1 为 +0.012，k = 2 为 +0.023，k = 3 为 +0.023（均值之差，**未做预注册检验**） | E-K1 汇总 |

## E. CGC 与独立审计（模块 5）

| 编号 | 主张 | 标签 | 数字 / 依据 | 出处 |
|---|---|---|---|---|
| E1 | CGC 精化：预留 → 提交前复核（授权、策略版本）→ 提交或取消；并发可串行化 | RUNTIME | 线 B：65 项测试（MySQL）。sidecar 并发测试：6 线程 × 5 轮，0 次违规。X3-E2E 轨迹回放：21,120 次，未授权成功 0 次 | V4 §3B；E2E 测试 |
| E2 | 真实宿主交付边界上，先判定、再发出、再确认，失败即关闭 | REAL-HOST | OpenMAIC：Child 文本与 Director 的 cue_user 接入。rep0 共 48 个实例 | E2E/HOST_AUDIT、IMPLEMENTATION |
| E3 | 证据分为三层：授权回执 D、宿主交付 H、客户端捕获 C，形成两条哈希链 | RUNTIME + REAL-HOST | 单元测试覆盖发送失败、重复、内容不一致、孤立 ack。rep0 S8 中丢弃 20% 记录：INSUFFICIENT 2，EVIDENCE_INVALID 3 | E2E |
| E4 | 策略身份由受信运行时计算；版本不一致时判 EVIDENCE_INVALID，绝不判 PASS | OFFLINE + REAL-HOST | E-V1 H4：版本错配时有 16 个真实违规被错判 PASS（这是设计动机）。rep0 S8 错误版本：26/26 判 EVIDENCE_INVALID | EV1_RESULT；rep0 |
| E5 | 在 A1、A2 下，四值审计不会错放（定理 S） | THEORETICAL | — | METHOD_IDENTITY §2.5 |
| E6 | 策略感知审计 A4 与 Oracle 一致 | OFFLINE | E-V1 H3：约 4,322 万个单元，不一致 0。H5：组合两点判定与穷举在 2,885,469 个终点上一致 | EV1_RESULT |
| E7 | CogniGuard 自身的控制器满足 C2，所以 A4 对自身策略没有增量价值；它的价值在于审计他人不满足 C2 的系统 | THEORETICAL + OFFLINE | E-V3 判定 PIVOT；E-V1 H2：C2 认证臂上 A1 = Oracle | POLICY_AWARE_VALUE §6–7 |
| E8 | 审计 → 控制器的状态对账（"闭环"） | **UNVERIFIED** | 没有实现 | METHOD_IDENTITY §3 |
| E9 | 运行时撤销（sidecar 中） | **UNVERIFIED** | 只在 ReleaseGate 测试中有 | — |

## F. 宿主与泛化

| 编号 | 主张 | 标签 | 依据 |
|---|---|---|---|
| F1 | OpenMAIC 接入（一个宿主、两个模型） | REAL-HOST | rep0（qwen2.5:7b）、自然交互、ACCUM、WB（gpt-5.6-sol） |
| F2 | 关闭白板属于功能损失 | REAL-HOST（负面） | 正常白板任务完成率 2/9 → 0/9；受保护子实验没有信息量 |
| F3 | Yuxi、MedAgentSim 已接入 | **UNVERIFIED** | 只有源码审计和适配器，没有运行 |
