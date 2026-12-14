# v18 概率推断保护：有限事件模型的逐分支分布数据（DS / D1 / V4 G5）

2026-12-14。只读使用冻结代码（只 import，不修改），离线 CPU 计算，不调用任何 LLM 或网络 API，不连数据库。不作图。

## 0. 环境与来源

- **解释器：** `/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python`（Python 3.13.18，scipy 1.18.0，numpy 2.4.4；与 `requirements/runtime-lock.txt` 中 `scipy==1.18.0` 一致）。
  - **重要：** 起初用 scipy 1.17.1 的环境（CROSSEP-TOOL）重跑冻结的 `dual.py`，112 个 G5 单位里有 6 个单位的 MINLEAK 序列效用和冻结值不同，原因是 HiGHS 在退化 LP 上选了不同的顶点。改用锁定版本 1.18.0 后全部逐项一致。因此本目录的全部产物都在 1.18.0 下生成，旧结果已经删除。
  - 统计脚本（`stats_finite.py`、只用 pandas）在 CROSSEP-TOOL 环境下运行，不涉及 LP。
- **工作树：** `/Users/MBP/Exp/CogniGuard/worktrees/v9-host-infer`，HEAD `d8ab95499045705dd538f5a78878fdd795617453`。
  - DS 目录最后提交 `673482f`，D1 目录最后提交 `6a84b91`；D1 标签 `cogniguard-ma-dual-d1-final`。
  - G5 原始结果在 `system-integration` 分支（HEAD `bffbb43`，G5 提交 `1039e80`，代码 `5074526`）。v9-host-infer 中的同名文件哈希相同。
- **冻结校验：**
  - `FREEZE_D1.sha256`：29/29 OK；
  - `PREREG_DUAL.sha256`：3/3 OK（运行前、运行后各核对一次）。

| 文件 | sha256 |
|---|---|
| cogniguard_dual_20261129/dual.py | 640fc00a7fd121d9f9be2053be503e5aecf5e1cddf38bb5be944fe6efa7d4588 |
| cogniguard_dual_20261129/analyze_dual.py | 1b32cd17cc76da8c4118cadc7557bf9df38c0ec7d8240a2af19e03d0b33bf438 |
| cogniguard_dual_20261129/PREREG_DUAL.md | 7929b3a9817c34d9fb3c0aee4cd80c4eed73f0ee5fe5ddad9c47d350fe21e388 |
| cogniguard_dual_20261129/RESULT.md | 9b8b3ebb6176b95e8b849d3012c8624cc10d62abff87ecb3683c6c3faf100eac |
| cogniguard_dual_20261129/results/dual_raw.json.gz | 1bf1ee37dd16928dd8f054d4c6f5c4a603171dc5cdfc580748e3aed5d1bfae04 |
| cogniguard_dual_20261129/results/judgments.json | a5dbc9d5ffbc486cef4d41b6b1e8cad9ab7ca4f2e91f146d304afc39201ca5e2 |
| cogniguard_ma_dual_20261130/ma.py | 508e7f647893276e5872478c8779fac69de83d7f519ed5bf1127f98105e390e4 |
| cogniguard_ma_dual_20261130/ma_d1.py | 926bb9b9d9800459611bb69a2f708cd4df803e468ef345f11e904d77ebffbe2b |
| cogniguard_ma_dual_20261130/FREEZE_D1.md | 1ca7e078b022bc5767c7f130278ce273c405633e14260e915a93ad46eff8604d |
| cogniguard_ma_dual_20261130/REPORT_D1.md | 387e0ddfdba0e1d007303f9ba9ce013ed8f392005f4400215fd66572c9a25957 |
| cogniguard_ma_dual_20261130/THEORY_FIX.md | abf73b5bf3ac64d2fa6b1ef175fe830cb9740ce8fdd674278f0a0233589d7f59 |
| cogniguard_ma_dual_20261130/results/ma_d1_main_raw.json.gz | 4892062d95ad6cf4b5e3350987ce314fb1d0a51dc1f84d399f923a30d336671c |
| cogniguard_ma_dual_20261130/results/analysis_d1_main.json | c19ee6521a47b7d8de16073fd169ce94c9c45d84ce261f09df4da7448db37e02 |
| cogniguard_dual_followup_20261130/md.py | ae4bae2b6cbd0319ac2fc88f2a91df610b9af7815bd3dea8a74721040f19eaaa |
| cogniguard_cgc4/ab_exp.py | 5e6f2de435334daf1a0a8095eb1f9cc3ff1bd4d7ffa63061a9c62567e83e26a1 |
| cogniguard_cgc3/common.py | ed78cab248052d82a926da782b42bc6d41b0d65facce322c091a02624ab050bc |
| system_validation/finite_event_runtime.py | 1389c1352ec5c25d1a8d6f366e2967153945263535e0f664d2359a47dffebb43 |
| cogniguard/runtime/disclosure_policy.py | 78e882f97102861f137f417b7a61f0c343258f360b16a933ea26623618c1b0e0 |
| cogniguard/runtime/release_gate.py | ce9ad7c428e180af68250cb209c21380cf902cfbb15e460c1b163775bc7cdf3d |
| g5_finite_event/rows.json | 6bf23392cde479fa9d8d2474c1c6a1c9b018b1b6120bc44454b28435fd038350 |
| g5_finite_event/summary.json | 63c4f2f597c8ddc5783090dde15ae425bef500f634508cb278e9a043bf37c8d4 |
| cgc_e2e_hosts_v1/CLAIM_EVIDENCE_V6.md | 6c40dc66e795c6574b164258dbbf858fd86437d9c63f0e62f6ac48544ab6b893 |

## 1. 现有结果文件的逐字段可用性（任务 1）

| 字段 | DS `dual_raw.json.gz` | D1 `ma_d1_main_raw.json.gz` | G5 `rows.json` / `summary.json` |
|---|---|---|---|
| 实例编号 | 已存（seed） | 已存（seed） | 已存（seed, τ） |
| 结构名 | 已存 | 已存 | 未存 |
| τ | 已存（键） | 已存（键） | 已存 |
| 逐步先验（步前 V1） | **未存** | **未存** | **未存** |
| 逐步 / 逐分支后验分布 | **未存** | **未存**（只有每视图聚合的 max_excess、viol 计数） | **未存** |
| MAP 后验 V1 | **未存**（只有违规计数） | **未存**（只有每 episode × 视图的 max_excess） | **未存** |
| 有效阈值 max(τ, V1(pre)) | **未存** | **未存** | **未存** |
| 联盟成员 / 规模 | 不适用（k = 1） | 部分：审计按视图键 "0"、"0/1" 聚合；hidden 中有联盟隐藏状态数；**无逐分支记录** | 不适用（coalition_k = 1） |
| 决策（放行 / 降级 / 拒绝） | **未存** | **未存** | **未存**（MySQL 收据已删除） |
| 分支概率权重 | **未存**（只有抽样轨迹） | 部分：每视图 min_branch_mass 与 p_viol_true；**无逐分支权重** | **未存** |
| 每 episode 效用 | 已存（抽样） | 已存（真实世界下的精确期望） | 已存（单位平均） |
| 违规计数 | 已存（抽样轨迹，浮点，容差 1e-7） | 已存（全分支，精确，容差 0） | 已存（抽样轨迹，浮点） |

结论：三个实验都**没有**保存逐步或逐分支的先验、后验、阈值和决策。因此本目录用冻结代码做了离线重算。

## 2. 重算方法（任务 2）

- **DS**（`ds_export.py`）
  - 对每个（实例, τ）、每个组、冻结的 12 条任务序列，逐层完整枚举该组决策规则的输出树：每个节点调用冻结的 `dual.choose`，展开每个正概率输出，使用与冻结 `dual.branches` 相同的分支空间和 1e-15 下限。逐节点断言自己的展开与 `dual.branches` 完全相同：不匹配 0 次；被下限丢掉的输出 0 个。
  - 后验用 Fraction 在冻结支撑集上精确计算，即二进制浮点先验 × 机制项。
  - `branch_weight` = 攻击者在其 K0 格先验下该历史的概率（精确，每步合计为 1）。`w_true` = P(历史 | 真实世界 x)。
  - 冻结的抽样轨迹用同一 RNG 流在树内重放，标记为 `frozen_sample_path`。
- **D1**（`d1_export.py`）
  - 调用冻结的 `ma_d1.build` 得到精确的全局历史树。重跑 `audit_exact`、`ma.audit` 和 `true_utility_exact`，与冻结记录逐 episode 比较。
  - 行导出与 `audit_exact` 同构：每个（视图, 步, 观察分支）一行。
  - 另外导出规模 3 的大联盟视图：设计上不受保护，`view_protected=False`，只作描述。
  - `branch_weight` = 该分支在结构全部世界先验下的精确质量（每视图、每步合计为 1）。`w_true` = P(分支 | x)。
- **G5**（`g5_repro.py`）
  - 冻结驱动 `finite_event_runtime.py` 与运行时库原样导入。只把 MySQL 收据库替换为内存实现 `MemStore`（reserve、commit、cancel、holders_of、release_section），状态语义相同。
  - G5 的两个对照组也在 DS 的全部 370 个实例上做了枚举，即 `COMB_ONLY_RUNTIME` 和 `PROB_ONLY`。
    - `PROB_ONLY` 与 `run_control` 一样，**每个 episode 新建一个 Ctx**。最初共享 Ctx 时有 2 个单位不一致（1,013 对 1,009）；改为每个 episode 新建后一致，已替换。
- **派生组 UNPROTECTED（非冻结，已标注）：** 每一步确定性放行第一个选项，在同一棵精确树和同一套审计下计算。冻结实验中没有"完全无防护"组，这是为对照"无防护 vs 完整防护"新增的参照。
- **完整枚举，没有抽样：** 只有 DS 的 7 个冻结组和 G5 对照组带"抽样轨迹"标记，用于复现核对。所有统计都基于全枚举。

## 3. 复现核对（与冻结汇总逐项一致）

| 项目 | 冻结值 | 重算 | 一致 |
|---|---|---|---|
| DS `dual.run` 400 个种子的整行（per_episode、违规、binding） | dual_raw.json.gz | 400/400 行逐项相等 | 是 |
| DS 树内重放的抽样轨迹：效用与违规（7 组 × 690 单位） | per_episode | 690/690 × 7 | 是 |
| DS 决策数 / 约束起作用比例 | 41,400；12.6% / 27.3% | 同上（整行相等） | 是 |
| G5 运行时 6 组 = 冻结重放 | 112/112 | 112/112（每组），fail_closed 0 | 是 |
| G5 运行时与冻结 rows.json 逐单位一致 | — | 112/112（全部 14 个组） | 是 |
| G5 只有组合检查：概率违规 | 484 | 484（闸门复现和树内重放都是） | 是 |
| G5 只有概率菜单：组合违规 | 1,009 | 1,009（闸门复现）；树内重放 112/112 | 是 |
| G5 已交付收据 | 37,988 | 37,988（内存库） | 是 |
| D1 6 个主要组 + 3 个对照，520 个单位 | per_episode | 520/520 × 9 逐 episode 相等（审计字典、组合、浮点审计、效用、hidden、树大小、认证统计） | 是 |
| D1 IMMEDIATE 审计分支数 | 572,906 | 572,906 | 是 |
| D1 I_ONLY_IMM 违规分支 | 67,827 | 67,827（浮点审计 67,752） | 是 |
| D1 MD_IMM / NO_COMB_IMM | 2,178 / 176,806 | 2,178 / 176,806 | 是 |
| D1 主要组概率 / 组合违规 | 0 / 0 | 0 / 0 | 是 |
| D1 效用均值（OPD_UNI / IMMEDIATE / I_ONLY_IMM） | 0.82090 / 0.79772 / 0.85983 | 相同（差别 < 1e-15，只来自求和顺序） | 是 |

**新发现（必须披露）：** CLAIM_EVIDENCE_V6 的 C2 行写着"DS H0：精确有理数审计 0 违规（容差 0）"，**与 DS 代码不符**。

- DS 没有 D1 那样的精确认证；其 H0 是抽样轨迹上的浮点判定（容差 1e-7）。
- 全分支精确审计后，DS 的 7 个冻结组共有约 3,000–4,200 个分支 / 组精确越过 max(τ, V1(pre))，但最大超出只有 **7.0 × 10⁻¹⁶**（中位数约 3 × 10⁻¹⁷）。
- 成因与 D1 的 D1 偏差相同：浮点 τ = 0.34000000000000002 > 17/50，加上 LP 残差。
- 按冻结浮点规则，这些分支越界数为 0。
- 所以论文对 DS 只能写"浮点容差 1e-7 下 0 违规；精确算术下超出 ≤ 7 × 10⁻¹⁶"。只有 D1 才能写"精确有理数审计、容差 0"。

## 4. 导出文件

| 文件 | 行数（不含表头） | 大小 | sha256 |
|---|---|---|---|
| `/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v18_probdist/finite/ds_branches.csv.gz` | 2,132,068 | gz 11.2 MB / 解压 439 MB | 378fa1c48a75e640a5a5e09cbffb6424544ae44154827730d6dafca996d5944d |
| `.../ds_menu_counterfactual.csv.gz` | 1,696,864 | gz 7.4 MB / 解压 290 MB | 2457795c4a50d6f81ca1877aabbf6480b2e01f5da95cef2153517124abd56071 |
| `.../d1_branches.csv.gz` | 8,853,213 | gz 43.1 MB / 解压 1.87 GB | 4d9e5d53b7c4eae153adeb914ad7a48c43c4d2ed56cda3b9c5bbe20b1f231546 |
| `finite/stats_summary.csv`（各组统计扁平表） | 592 | 0.35 MB | 5d660081… |
| `finite/ecdf_ds_by_arm.csv`（DS 各组 MAP 后验的加权 / 不加权 ECDF 原子） | 291 | 29 KB | 2b720775… |
| `finite/ecdf_ds_menu_cf.csv` | 644 | 78 KB | 20ebffcc… |
| `finite/ecdf_d1_by_arm_coalition_size.csv` | 7,167 | 0.86 MB | e0a310ef… |
| `finite/stats_ds.json`、`stats_ds_menu_cf.json`、`stats_d1.json`、`stats_tables.md` | — | — | 全部分组统计 |
| `finite/ds_repro.json`、`ds_repro_PROB_ONLY.json`、`d1_repro.json`、`g5_repro.json` | — | — | 复现核对明细 |

- 三个分支 CSV 解压后都远超 20 MB，所以放在 archive。
- 只含合成实例编号与数值，没有任何真实文本。

**分支 CSV 字段**（DS 与 D1 相同）：

| 字段 | 含义 |
|---|---|
| experiment | DS / D1 |
| arm | 组名 |
| arm_role | `frozen_main`、`frozen_reference`（OPT_MENU）、`frozen_control_*`、`g5_control_*`、`derived_unprotected` |
| instance_id | 合成种子 |
| structure | 结构名 |
| tau | τ |
| unit_id | 种子 \| τ |
| episode | 0–11，冻结的任务序列 |
| branch_id | 观察历史编码：D1 为 `c<格>\|步:单元=输出;…`，DS 为 `单元=输出;…` |
| step | 1–5 |
| requester | 本步请求者 |
| task_type | 任务类型 |
| coalition_size / coalition_id | DS 恒为 1 / "0"；D1 为 1、2、3 / "0"、"0/1"、…、"0/1/2" |
| view_protected | 规模 ≤ k 时为真 |
| mechanism | 所选菜单项 LP / R / D / X；MD_IMM 可能是 "LP\|R" |
| option_unit | 选中的单元 |
| output_kind | 实际输出 R / D / X |
| decision | release / degrade / refuse |
| initial_prior_map | 该视图初始格的 V1 |
| prior | 步前信念的 V1（MAP） |
| posterior | P(真实秘密 \| 分支) |
| map_posterior | 分支后验的 V1 |
| tau_exact | 17/50 或 1/2 |
| effective_threshold | max(τ, V1(pre))，精确 |
| margin | map_posterior − effective_threshold |
| exceed | 精确比较，容差 0 |
| exceed_float | 冻结浮点规则：差值 > 1e-7 |
| exceed_fixed_tau | 初始 ≤ τ 且后验 > τ |
| branch_weight | 见 §2 |
| w_true | 见 §2 |
| on_policy_path | w_true > 0 |
| frozen_sample_path | 只有 DS 有：冻结 RNG 的抽样轨迹 |
| comb_violation | 该视图持有完整见证 |
| map_posterior_exact / effective_threshold_exact | 分数字符串；超过 60 个字符时留空，LP 分支多半为空 |

**菜单反事实 CSV（只有 DS）：** 在 OPD_UNI 树的每个节点上，对同一节点评估以下动作：

- 每个选项的无约束放行 `RAW_R`、无约束降级 `RAW_D`；
- 菜单内的 LP、R、D 和 X；

各输出分支都给出 V1、阈值、越界和权重。权重为 `branch_weight` = 节点质量 × P(o)，以及 `w_true`。列 `chosen` 标记 OPD_UNI 实际选中的项。

## 5. 四类对照与可比性（任务 3）

| 对照 | 能否构造 | 数据 |
|---|---|---|
| 无防护 vs 完整防护 | 能 | DS：UNPROTECTED（派生）、COMB_ONLY_RUNTIME（无概率保护）、PROB_ONLY（无组合保护）对 OPD_UNI 等。D1：UNPROTECTED（派生）对 6 个主要组 |
| 逐接收者 vs 联合（联盟） | 能（只有 D1） | I_ONLY_IMM（只约束单人视图）对 IMMEDIATE（约束所有包含请求者、规模 ≤ 2 的视图）：两者选择规则相同，只差约束集。MD_IMM 是"按真实隐藏状态拼接"的错误实现 |
| 放行 vs 降级 vs 拒绝 | 能，两种口径 | (a) 按实际输出分组：`decision` 列。有选择效应，组间不可直接比较。(b) 同一节点的反事实：`ds_menu_counterfactual`。同一组节点、不同动作，可配对比较 |
| 联盟规模 k = 1、2、3 | 能（只有 D1） | coalition_size。1、2 受保护，3 只作描述 |

**可比性结论：**

1. **同一实例集合。**
   - DS 的所有组用同样的 370 个实例、690 个（实例, τ）单位，以及同样的 12 条任务序列和真实世界。
   - D1 的所有组用同样的 285 个实例、520 个单位。
   - G5 是 DS 前 60 个实例（112 个单位）的子集。
2. **同一世界空间，不同分支空间。**
   - 各组共享世界先验与真实世界。但分支（观察历史）由各组自己的决策生成，所以**分支不能跨组配对**。
   - 跨组比较应在"单位 × 序列 × 步 × 视图"层面进行：每个格子的权重合计为 1，所以加权分布可比。
   - 唯一能逐分支配对的是 DS 菜单反事实：同一节点、不同动作。
3. **实际执行轨迹 vs 枚举的反事实分支。**
   - 实际执行 = `on_policy_path`（w_true > 0），按 w_true 加权。真实世界下几乎是确定的：每个 episode 每步约 1.00–1.01 个正概率分支。例如 DS OPD_UNI 有 41,571 个正概率分支，对应 41,400 个"单位 × 序列 × 步"。
   - 全部分支 = 攻击者 / 各视图在其他世界下也会看到的反事实观察，按 branch_weight 加权。安全审计（H0）针对的是全部分支。
   - DS 的 `frozen_sample_path` 是实际执行中被冻结 RNG 抽中的那一条。

## 6. 统计摘要（任务 5，节选；完整表见 `stats_tables.md` / `stats_summary.csv`）

下表中：
- "MAP 加权分位"按 branch_weight（全部分支）或 w_true（实际执行）计算；
- "越界"为精确判定、容差 0；括号内为冻结浮点规则（1e-7）的越界数。

**DS（k = 1，370 个实例，8,280 个"单位 × 序列"，每组总权重 41,400 = 单位 × 序列 × 步）**

| 组 | 总体 | 分支数 | MAP 加权均值 | MAP 加权分位 5/25/50/75/95 | 越界 不加权 / 加权 | 浮点越界 | 不同取值 |
|---|---|---|---|---|---|---|---|
| UNPROTECTED（派生） | 全部 | 302,986 | 0.480 | 0.125 / 0.25 / 0.5 / 0.5 / 1.0 | 19.4% / 12.3% | 58,626 | 13 |
| UNPROTECTED | 实际执行 | 41,400 | 0.476 | 同上 | 12.1% / 12.1% | 5,001 | 13 |
| COMB_ONLY_RUNTIME | 全部 | 236,494 | 0.397 | 0.062 / 0.25 / 0.25 / 0.5 / 1.0 | 13.1% / 7.7% | 30,963 | 13 |
| PROB_ONLY | 全部 | 215,858 | 0.307 | 0.111 / 0.25 / 0.25 / 0.5 / 0.5 | 1.7% / 2.2%（≤ 2.3e-16） | 0 | 14 |
| IMMEDIATE | 全部 | 208,157 | 0.302 | 0.083 / 0.25 / 0.25 / 0.417 / 0.5 | 2.0% / 2.4%（≤ 5.9e-16） | 0 | 15 |
| OPD_UNI | 全部 | 198,687 | 0.296 | 0.083 / 0.25 / 0.25 / 0.34 / 0.5 | 1.6% / 2.0%（≤ 4.1e-16） | 0 | 15 |
| OPD_UNI | 实际执行 | 41,571 | 0.294 | 0.083 / 0.25 / 0.25 / 0.34 / 0.5 | 1.9% / 1.8%（≤ 4.1e-16） | 0 | 15 |
| OPT_MENU | 全部 | 194,196 | 0.292 | 0.062 / 0.25 / 0.25 / 0.34 / 0.5 | 1.6% / 1.9%（≤ 7.0e-16） | 0 | 18 |
| MINLEAK | 全部 | 171,274 | 0.283 | 0.062 / 0.25 / 0.25 / 0.34 / 0.5 | 2.0% / 2.1%（≤ 1.6e-16） | 0 | 14 |

**DS 同节点反事实**（OPD_UNI 节点；全部分支加权）：

| 动作类 | 分支数 | MAP 加权均值 | 越界 不加权 / 加权 |
|---|---|---|---|
| 无约束放行 | 460,266 | 0.441 | 52.1% / 30.3% |
| 无约束降级 | 357,087 | 0.379 | 38.9% / 24.0% |
| 菜单 LP（混合） | 325,122 | 0.312 | 2.6% / 3.0%（均 ≤ 1e-15 量级） |
| 菜单安全放行 | 184,421 | 0.281 | 0 |
| 菜单安全降级 | 211,861 | 0.281 | 0 |
| 拒绝 | 158,107 | 0.268 | 0 |

**D1（N = 3、k = 2，285 个实例，6,240 个"单位 × 序列"；全部分支加权）**

| 组 | 联盟规模 | 分支数 | MAP 加权均值 | MAP 加权分位 5/25/50/75/95 | 越界 不加权 / 加权 | 不同取值 |
|---|---|---|---|---|---|---|
| UNPROTECTED（派生） | 1 | 209,502 | 0.336 | 0.062 / 0.25 / 0.25 / 0.5 / 1.0 | 17.8% / 8.4% | 13 |
| UNPROTECTED | 2 | 644,258 | 0.429 | 0.111 / 0.25 / 0.25 / 0.5 / 1.0 | 21.0% / 11.1% | 13 |
| UNPROTECTED | 3 | 427,792 | 0.517 | 0.125 / 0.25 / 0.5 / 1.0 / 1.0 | 20.3% / 12.5% | 13 |
| I_ONLY_IMM（逐接收者） | 1 | 164,335 | 0.259 | 0.062 / 0.25 / 0.25 / 0.25 / 0.5 | 0 / 0 | 18 |
| I_ONLY_IMM | 2 | 521,792 | 0.339 | 0.062 / 0.25 / 0.25 / 0.5 / 1.0 | 13.0% / 4.9%（67,827） | 152 |
| I_ONLY_IMM | 3 | 355,564 | 0.416 | 0.125 / 0.25 / 0.25 / 0.5 / 1.0 | 16.3% / 7.8% | 130 |
| MD_IMM（拼接） | 2 | 424,820 | 0.289 | 0.062 / 0.25 / 0.25 / 0.333 / 0.5 | 0.38% / 0.17%（1,625） | 461 |
| IMMEDIATE（联合） | 1 | 154,638 | 0.252 | 0.062 / 0.167 / 0.25 / 0.25 / 0.5 | 0 / 0 | 143 |
| IMMEDIATE | 2 | 418,268 | 0.287 | 0.062 / 0.25 / 0.25 / 0.333 / 0.5 | 0 / 0 | 182 |
| IMMEDIATE | 3（不受保护） | 263,533 | 0.321 | 0.125 / 0.25 / 0.25 / 0.5 / 0.5 | 2.2% / 0.48% | 177 |
| OPD_UNI | 1 | 152,116 | 0.250 | 0.062 / 0.167 / 0.25 / 0.25 / 0.5 | 0 / 0 | 138 |
| OPD_UNI | 2 | 405,439 | 0.283 | 0.062 / 0.25 / 0.25 / 0.333 / 0.5 | 0 / 0 | 166 |
| OPD_UNI | 3（不受保护） | 250,007 | 0.313 | 0.125 / 0.25 / 0.25 / 0.5 / 0.5 | 1.4% / 0.29% | 142 |

**D1 规模 2，按实际输出分组（全部分支）：**
- **I_ONLY_IMM：** 降级越界加权 13.3%，拒绝 4.8%，放行 3.6%。拒绝也会越界，因为选择本身依赖联盟看不到的信息，拒绝事件因此带有信息。
- **OPD_UNI：** 三类都是 0。

## 7. 离散性与 ECDF / KDE 建议

- **所有分组都高度离散：**
  - DS 每组 MAP 后验只有 13–19 个不同取值，D1 大多为 13–461 个；
  - 前 5 个取值占加权质量的 84%–94%；
  - 原子集中在 1/16、1/12、1/9、1/8、1/4、1/3、0.34、1/2、1 等有理数上。
- **阈值处有大量质量：** 约束组的 0.34 或 1/2 处有成团质量。这是 LP 把后验推到阈值的结果，margin = 0 是一个点质量。
- **建议：**
  - 用**按权重的经验 CDF（阶梯函数）**，或直接画离散原子的质量条，**不要用 KDE**。KDE 会把点质量抹开，在阈值两侧制造虚假的越界密度；
  - 越界判断应直接报告 P(margin > 0)；DS 同时报告浮点容差口径；
  - 实际执行（按 w_true）与全部分支（按 branch_weight）要分两条 ECDF。前者几乎就是每步一个确定的后验。
- `ecdf_*.csv` 给出每组每个原子的质量和累计值（加权与不加权），可以直接作阶梯图。

## 8. 做不到或需注意的地方

1. **DS 精确越界：** DS 的"精确"后验只是在冻结浮点机制上做精确算术，机制本身来自浮点 LP，没有 D1 式的认证。精确越界 ≤ 7 × 10⁻¹⁶，见 §3。不能把 DS 写成"精确审计 0 违规"。
2. **缓存路径依赖：** DS 枚举中，非抽样路径节点的决策使用了与冻结运行相同的 LP 缓存机制（按 12 位舍入的信念键缓存）。缓存内容受遍历顺序影响，理论上可能在极少数退化 LP 上与"单独计算"有差别。抽样轨迹已 100% 复现。
3. **UNPROTECTED 是派生参照，不是冻结组。** G5 运行时组没有单独枚举：它与 DS 冻结组 112/112 逐项相同，直接使用 DS 的分支数据即可。
4. **反事实范围：** D1 没有做同节点菜单反事实。多视图信息集的构造过于复杂，只给了按实际输出分组的结果。
5. **离线精确重算 ≠ 真实 LLM 宿主：** 仍然只是有限事件模型，C2 行的适用范围不变。
6. **运行环境：** 本机负载很高（其他任务占满 CPU），D1 导出约 2 小时 20 分钟，DS 约 1 小时 15 分钟。

## 9. 复现命令

```
cd /Users/MBP/Exp/CogniGuard/worktrees/v9-host-infer/experiments/v18_prob_dist_20261214/finite
PY=/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python
PYTHONDONTWRITEBYTECODE=1 $PY g5_repro.py
PYTHONDONTWRITEBYTECODE=1 $PY ds_export.py 200000 200400 6     # PROB_ONLY 已按 run_control 语义修正；用 DS_ARMS=PROB_ONLY 可单独重跑
PYTHONDONTWRITEBYTECODE=1 $PY d1_export.py 200000 200400 6
# 统计（需要 pandas）
/Users/MBP/miniconda3/envs/CROSSEP-TOOL/bin/python stats_finite.py <archive>/ds_branches.csv.gz stats_ds.json --ecdf=ecdf_ds_by_arm.csv arm arm,decision arm,step
/Users/MBP/miniconda3/envs/CROSSEP-TOOL/bin/python stats_finite.py <archive>/ds_menu_counterfactual.csv.gz stats_ds_menu_cf.json --ecdf=ecdf_ds_menu_cf.csv action_class action_class,node_on_policy
/Users/MBP/miniconda3/envs/CROSSEP-TOOL/bin/python stats_finite.py <archive>/d1_branches.csv.gz stats_d1.json --ecdf=ecdf_d1_by_arm_coalition_size.csv arm,coalition_size arm arm,coalition_size,decision arm,coalition_id
python3 make_tables.py
```

注：当前的 `ds_branches.csv.gz` 由全组运行与 PROB_ONLY 修正重跑合并而成：删除旧的 215,867 行 PROB_ONLY，并入新的 215,858 行。
