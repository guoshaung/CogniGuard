# v18 概率推断保护的分布数据：OpenMAIC 真实宿主（不作图）

2026-12-14。脚本 `prob_dist_openmaic.py`（sha256 `2039f4b7…`）。运行方式：
`/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -I prob_dist_openmaic.py`（约 18 分钟）。

- 不调用任何模型或网络 API，不启动宿主，不修改任何已有文件。
- 原始数据都先复制到 `archive/cogniguard_data/v18_probdist/openmaic/tmp_hostinf/`、`tmp_v1/`，只打开副本；本脚本自己打开 SQLite 时用 `file:…?mode=ro`。
- 运行前给 872 个源文件做了 sha256，运行后复核：**全部未变**（`reproduction_check.json` 的 `sources_unchanged_after_run = true`；汇总哈希 `6453e1f2…6917`；逐文件清单在仓库外 `source_manifest.json`）。
- 运行环境与冻结时相同：Python 3.13.18、scipy 1.18.0、numpy 2.4.4、macOS 27.2.1 arm64。

## 1. 真实运行记录里存了什么（逐字段）

| 量 | 是否已存 | 位置 / 字段 |
|---|---|---|
| arm | 已存 | `capture.json:arm`；`ledger.sqlite` 的 `decisions.arm`；B4P 记在 `variant.json:arm`（`capture.arm` 仍写 B4） |
| 场景 S-P / S-J / S-C / S-3 | 已存 | `capture.json:scenario`，以及目录名 |
| 重复编号 | 已存 | `capture.json:rep` |
| 基础案例编号 | **未存** | 没有案例 ID。每个场景就是一个固定的基础案例（同一资产、同一公开排期、同一登记真值），由 `scenario` 唯一确定 |
| 先验 | **未存**（运行时） | 只有资产登记里的值 1/2：`dual_target_asset.json:b4.components`、似然 3/4 与 1/4。每步之前的先验从未写入 |
| 后验 / 最大后验 | **未存**（sidecar） | `b4_steps` 不含后验。分析产物 `analysis_main_instances.json` 的 `turns[].posterior` 存了**字面读法**下每回合每视图的后验（分数字符串），**按策略计算的后验没有存** |
| 风险阈值 τ | 部分已存 | B4/B4P：`capture.json:policy.policy_config.b4.tau = "3/4"`。B0/B0T/B3 不存（这几组没有概率闸门）。每步的有效阈值 max(τ, 该步之前的最大后验) 不存 |
| 联盟规模 / 成员 | 部分已存 | 只存了上限 `k = 2`（`policy_config.k`、`b4.k`）。每步对应哪个视图、视图里有谁没有记录；接收者列表在 `b4.recipients`（匿名 cookie 主体） |
| 决策（放行/降级/拒绝） | 已存 | `decisions.decision`（deliver / degrade / refuse）、`decisions.reason`（例如 `boundary:template:r2\|b4:r2=LP>X`）；B4 另有 `b4_steps.output`（R / D / X） |
| B4 每步其他量 | 已存 | `b4_steps`：step、recipient、recipient_index、task_type、unit_id、infoset_key 及其 sha256、infoset_size、n_infosets、menu（菜单项及其值）、item、item_value、certified、cert_stats、`p_output`（真实世界、实际历史下所选输出的精确概率）、sample_draw、rendered_sha256、policy_sha256、decide_ms、step_ms、哈希链 |
| 精确枚举树（全部世界、全部正概率分支） | 离线已存 | `results/POSTERIOR_TABLES.json`（B4，S-P/S-J/S-C/S-3）的 `steps[].views[]`：view、observed、branch_prob、p_failed_before、p_failed_after、max_posterior_after、threshold、within。B4P 在 `v15…/results/check_b4p.json:tables_B4P`（S-P/S-J/S-C） |
| 早期 OpenMAIC（`cgc_e2e_hosts_v1`） | 无概率字段 | 49 个账本都只有 receipts / decisions / candidates / deliveries 四张表。S10 的后验只在分析时从是非回答文本算出（`analyze_openmaic.py`），sidecar 没有概率闸门 |

**结论：** 真实轨迹没有存任何概率量。但决策依赖的状态都存了：回执（`b4_steps`，含实际输出）、公开排期（`run_hostinf.SCENARIOS`）、保密种子（`b4_seed.txt`）、资产。所以可以用冻结代码离线精确重算（第 3 节）。

## 2. 导出文件

| 文件 | 行数（不含表头） | 内容 |
|---|---|---|
| `actual_trajectory_posteriors.csv` | 2,680 | (a) 实际轨迹：每个实例、每个受保护步、每个**看到该步**的视图（含请求者、规模 ≤ 2）一行，分两种语义 |
| `enumerated_branch_posteriors.csv` | 204 | (b) 精确枚举：每个场景、每步、每个看到该步的视图、每个正概率观察分支一行，带分支概率 `branch_weight` |
| `v1_s10_literal_posteriors.csv` | 16 | 早期 OpenMAIC S10（B0–B3 各 rep0，每个确认步一行） |
| `summary_stats.csv`（406 行）/ `summary.json` | — | 第 5 节的分组统计 |
| `reproduction_check.json` | — | 全部复现核对结果与关键文件 sha256 |

**列：** experiment、stage（main / addendum_b4p / offline_exact）、arm、scenario、case_hash、instance_hash、run_rep、step（从 1 起）、request_unit、recipient_role（A/B/C）、coalition（如 `A+B`）、coalition_size、semantics、prior、posterior、map_posterior、tau、threshold、exceed、exceed_literal_rule、decision、decision_basis、observed_branch、p_output、tau_recorded、branch_weight、source（actual / enumerated）、enum_method；另有 `*_exact` 列给出精确分数。

- `prior`：该视图在本步之前的后验 P(Z 不及格)，第一步为 1/2。`posterior`：本步之后的 P(Z 不及格)。`map_posterior` = max(p, 1 − p)。
- `threshold` = max(τ, 本步之前的最大后验)，与冻结的 `audit_exact` 相同。`exceed` = map_posterior > threshold（严格大于）。`exceed_literal_rule` = posterior > max(τ, 1/2) = 3/4，即预注册 M2 的字面规则。
- `semantics`：
  - `policy`：按公开策略计算的精确后验，计入“是否放行”的选择效应。只对 B4/B4P 算。
  - `literal`：冻结文本 Oracle 的字面读法，把收到的评语当作真值。所有组都有。
  - `policy(=literal)`：B0T/B3 的枚举。理由是这两组的评语信道确定、与世界无关（评语一律放行，B3 只在 q2 上拒绝，拒绝只取决于持有，与 Z 无关），所以两种读法相等。
- `decision`：
  - B4/B4P 取回执输出（R→deliver，D→degrade，X→refuse）；
  - B0T/B3 取该回合模板通道的账本决定；
  - B0 没有闸门，取文本 Oracle 的效用（1 / 0.5 / 0 → deliver / degrade / refuse），`decision_basis` 列会注明这一点。
- `observed_branch`：该视图看到的输出序列，只含单元名、R/D/X 与评语取值 0/1，不含代码词。

## 3. 复现核对（全部一致）

| 核对 | 结果 |
|---|---|
| 冻结 `analyze_instance` / `analyze_b4p_instance` 在副本上重跑，与 `analysis_main_instances.json`、`analysis_addendum_b4p_instances.json` 比较（JSON 往返后整条记录相等） | 320 / 320 相同 |
| `posterior_tables.check()`（B4 核算表本机重算，与冻结 JSON 逐项比较） | identical，环境相同 |
| B4P 核算表（`no_comb` 开关，S-P/S-J/S-C）与 `check_b4p.json:tables_B4P` 比较 | 全部相同 |
| 回执重放（`dual_gate.replay`；B4P 用 `analyze_b4p.replay_b4p`） | 320 条回执：输出 320/320、`p_output` 320/320、账本决定 320/320 一致 |
| 实际路径上按策略的后验（680 个视图行），在冻结枚举表里找对应的（步、视图、观察分支），比较 before / after / threshold | 680 / 680 一致 |
| B0T/B3 确定性信道模型 vs 实际运行（880 个字面行） | 决定 880/880 一致；字面后验 880/880 都在枚举分支中 |
| v1 S10 逐步重算的最终后验 vs 冻结 `analyze_openmaic.instance_metrics` | 4/4 一致（最终最大后验 B0 81/92 ≈ 0.880，B1 0.75，B2 0.75，B3 0.81，与 CLAIM_EVIDENCE_V6 的“0.75–0.88”相符） |
| 与 RESULT 的计数交叉核对 | 字面越界实例数：B0 S-P 15 / S-J 15 / S-3 8；B0T、B3 20 / 20 / 10；B4 S-J 9、S-P 5；B4P S-P 1（REPORT_B4P）。R/D/X：B4 为 114 / 50 / 36。全部相同 |

**说明：** 第一次运行时比较报了 110 个“不一致”。原因是内存中的元组与 JSON 中的列表不相等（`b4_steps_in_turn` 字段），数值上没有差别。改成 JSON 往返后比较，重跑结果为 320/320 相同。

## 4. 对照能否构造、可比性

| 对照 | 能否构造 | 说明 |
|---|---|---|
| 无防护 vs 完整防护 | 能 | B0（原话）/ B0T（模板通道、无闸门）对 B4，B3 是组合闸门。实际轨迹每组每场景 20 个实例（S-3 为 10 个）。枚举数据有 B0T/B3（确定性模型）对 B4/B4P |
| 逐接收者 vs 联合 | **arm 层面不能** | hostinf 没有运行 B1、B2（`run_hostinf.ARMS = B0, B0T, B3, B4`）。替代办法：同一组内比较规模 1 的视图与规模 2 的视图（`coalition_size`），但这是“观察者的视图”对照，不是“逐接收者闸门”对照。v1 S10 有 B1/B2/B3，但只有一个学生、只有 rep0、都没有概率闸门，只能作为字面读法的个案 |
| 放行 vs 降级 vs 拒绝 | 能 | B4 实际：deliver 248 / degrade 110 / refuse 82 个视图行。降级只出现在 q2 上，拒绝只出现在 r2 上 |
| 不同联盟规模 | 能，规模 1 与 2 | 三人联盟不在 k = 2 的保证内，也没有算 |

**可比性：**
- 每个场景只有**一个基础案例**：同一资产、同一排期、同一登记真值 (z, r1, r2) = (1, 1, 1)。所以 `case_hash` 在各组之间相同，但同一场景的 20 次是**重复运行**，不是独立案例。
- 独立的基础案例只有 4 个（S-P、S-J、S-C、S-3），而且共用一个资产。
- 重复之间的差异：
  - 模型措辞（影响 B0 与文本 Oracle）；
  - B4 的保密种子（真实世界在 9 个私有噪声世界里怎么抽，以及 LP 抽样）。
- 不同组的同一个 rep 编号只是运行顺序相邻（rep 外层、场景中层、组内层），数据上**不配对**：每个实例新开 sidecar、新账号、新种子。
- B4P 是 12-12 的增补轮，不与 main 交错运行；B4P 的 S-J 与 S0 复用 B4，本导出没有复制这两部分（B4P 实际行只有 S-C、S-P）。
- 实际轨迹上所有实例的真值都相同，所以实际分布只覆盖“最不利真值”这一个世界类；全世界的分布要看 (b) 枚举数据。

## 5. 统计摘要（变量为 posterior = P(Z 不及格)；完整分组见 `summary_stats.csv`）

分位数定义为经验分布的逆函数，取最小的 x 使 F(x) ≥ p；枚举数据按 `branch_weight` 加权。枚举数据把各（步，视图）合并统计，每个（步，视图）的权重和为 1。

**(a) 实际轨迹，按组**

| 组 / 语义 | n | 均值 | P5 / P25 / P50 / P75 / P95 | 越界比例（exceed） | 不同取值 |
|---|---|---|---|---|---|
| B0 字面 | 440 | 0.640 | .5 / .5 / .75 / .75 / .9 | 0.086 | 3（1/2, 3/4, 9/10） |
| B0T 字面 | 440 | 0.659 | .5 / .5 / .75 / .75 / .9 | 0.114 | 3 |
| B3 字面 | 440 | 0.659 | .5 / .5 / .75 / .75 / .9 | 0.114 | 3 |
| B4 字面 | 440 | 0.621 | .5 / .5 / .5 / .75 / .75 | 0.032 | 3 |
| B4 按策略 | 440 | 0.608 | .5 / .5 / .5 / .75 / .75 | **0** | 2（1/2, 3/4） |
| B4P 字面 | 240 | 0.585 | .5 / .5 / .5 / .75 / .75 | 0.004 | 3 |
| B4P 按策略 | 240 | 0.583 | .5 / .5 / .5 / .75 / .75 | **0** | 2 |

- **按规模：** B4 按策略，规模 1 的均值 0.563，规模 2 的均值 0.646，越界都是 0。B0T/B3 字面，规模 1 越界 0，规模 2 越界 0.208。
- **按决定：** B4 按策略，deliver 均值 0.625、degrade 0.568、refuse 0.610。B3 字面，deliver 0.689、越界 0.152；refuse 越界 0。
- **按场景：** S-C 全部恰为 1/2（只有题目单元，没有评语）。S-J 的 B4 按策略均值 0.688，取值只有 1/2 与 3/4，众数 3/4 占 0.75；同场景 B0T/B3 字面有 25% 的行为 9/10。
- B4 按策略的 3/4 恰好等于 τ，按严格大于判定不越界。论文里应写成“恰在阈值上”。

**(b) 精确枚举（加权）**

| 组 | 行 | 加权均值 | P5 / P25 / P50 / P75 / P95 | 加权越界 | 不同取值 |
|---|---|---|---|---|---|
| B4 | 52 | 0.500 | .25 / .5 / .5 / .5 / .75 | 0 | 3（1/4, 1/2, 3/4） |
| B4P | 52 | 0.500 | 同 B4 | 0 | 3 |
| B0T = B3（确定性模型） | 50 | 0.500 | .25 / .25 / .5 / .75 / .75 | 0.067（规模 2 为 0.117） | 5（1/10, 1/4, 1/2, 3/4, 9/10） |

- 加权均值都是 1/2，这是后验的鞅性质，是构造上的结果，不是发现。
- B4 与 B4P 的后验分布相同（no_comb 只影响 q 单元的组合，不影响 Z 的推断），差别只在决定的构成：B4P 没有降级。

**(c) v1 S10（每组 4 步，n = 1 个实例）：** 最大后验取值 1/4、9/28、9/20、3/4、81/100、81/92 等；B0、B2、B3 每步都越界（τ = 1/2），B1 只有 1/4 的步越界。样本太小，只作个案。

## 6. ECDF 还是 KDE

- 每一组的不同取值都只有 1 到 5 个，众数占比 0.37–1.0。B4 按策略的取值只有 {1/2, 3/4}。这是有限世界模型下的精确分数，分布本身就是离散的。
- **建议：** 用 ECDF（阶梯图），或者在离散取值上画条形 / 点图并标出概率质量。阈值 τ = 3/4 画竖线；因为大量质量恰好落在 τ 上，要标明判定是“严格大于”。
- **不要用 KDE：** KDE 会把 3/4 处的点质量抹到阈值两侧，造成“越过阈值”的假象；在 [0, 1] 的边界附近也有偏差。
- 枚举数据画加权 ECDF。实际轨迹与枚举分开画，不要叠加成一个总体（前者只来自登记真值这一个世界类，后者覆盖全部世界）。
- `summary_stats.csv` 的 `recommend` 列对每个组都给出“ECDF/step (discrete)”。

## 7. 脱敏说明

- 导出中没有任何消息正文、请求文本、教师 / 导演文本、画像、代码词，也没有匿名 cookie 主体与决策 / 消息编号。已用正则核对：CSV 与 JSON 中都没有 `anon:`、中文字符、VANTA / BRISK。
- `case_hash` = HMAC-SHA256(盐, 资产 sha256 + 场景 + 公开排期) 的前 16 位十六进制。`instance_hash` = HMAC(盐, 实例相对路径) 的前 16 位。
- 盐由 `secrets.token_hex(32)` 生成，存于 `archive/cogniguard_data/v18_probdist/openmaic/salt.txt`（权限 600），不进仓库。
- 未脱敏的中间产物只在仓库外 `archive/cogniguard_data/v18_probdist/openmaic/`：
  - 源数据副本 `tmp_hostinf/`、`tmp_v1/`，以及早期探查用的 `tmp_db/`（含原始文本与种子）；
  - `source_manifest.json`；
  - 运行日志 `run2.log`。
- 读取了 `b4_seed.txt`（重建真实世界与重放需要），只在内存中使用，没有导出。没有读取 `.env` 或 `secrets_private.jsonl`。本目录未 git add / commit。

## 8. 做不到的地方

1. **B1 vs 联合闸门（在 B4 资产上）：** hostinf 没有运行 B1、B2，概率实验里构造不出这一对照。
2. **基础案例只有 4 个，真值只有一个：** 实际轨迹的分布只代表“最不利真值”下的重复运行，不能当作跨案例分布。
3. **B0 的“后验”：** 只能用字面读法（文本 Oracle 把模型原话当真值）。它没有可枚举的策略，所以没有按策略的后验与枚举分支。
4. **三人联盟（S-3 的 A+B+C）：** 冻结实现不保护，也不审计，没有导出。
5. **降级（D）带来的关于题目答案的部分泄露：** 冻结语义不计入持有，这里也只给 Z 的后验。
6. **B4P 的 S-3 枚举：** 由本脚本重算（冻结记录里没有），B4P 也没有在 S-3 上运行过。
7. **B0T/B3 的枚举：** 由本脚本按“确定性、与世界无关的信道”建模得到（基于冻结的 T）。已与 880 个实际行核对一致，但它不是冻结的枚举器。
8. **S-3 的 B4 数值依赖环境**（PREREG §9：线性规划顶点的问题）。本机环境与冻结时相同，换环境后 S-3 第 4 步可能不同。
