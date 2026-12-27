# V47 收尾核查与 V41–V47 汇总（停止实验扩展）

日期：2026-12-27。分支 `exp/v47-unified`；未修改论文、冻结数据或旧实验；未启动新运行。此前 V47 交付提交：`9ca65dac`（五快照/接口）、`0261a238`（30-seed pilot/局部审计/V48 接口）。

## 1. 739025 InvariantError 来源与影响

- 原始失败记录保留：`results/pilot30/seed_739025.json`、`results/pilot30.log`。
- 报错：`InvariantError: current share 83/659 above cap 1/9 (view (1, 2), T_key=('B', 'C', 'A'))`，发生在 `Centralized H2` 方法内部 `V42Engine.choose(look="L2")` → `_next_step_value(new, t+1)` → rollout `pick_one(Gn,t+1)` → `menu` → `cap_constraints`（`experiments/v42_joint_enhancement/engine_v42.py`；`cap_constraints` 在 `experiments/v41_core_engine/engine/engine.py`）。
- 原因：H=2 前瞻为当前信息集 G 的每个候选动作构造 `new` 树，随后把**仅来自该 G 的部分后继** `Gn` 当作完整下一层信息集调用 `menu/pick_one`；`cap_constraints` 的 current-share 不变式按完整执行树信息集定义，部分后继组的当前份额会高于 cap，实际执行树合并其他父信息集后的组满足约束。它是 V42 `CG-L2` 前瞻评估中的部分信息集评估伪影，不是已执行信道安全违规；同一 seed 的 Local Greedy、Local H2、Robust Local H2、Matched GP-Full 均正常完成且候选先验安全 0。
- 影响范围：仅 V42 `look="L2"` / V47 `Centralized H2` 探索性对照。**不影响 V41 `run_cg_c/run_gp_c/run_cg_j2/exact`、V41 精确认证、V43 有限多先验鲁棒核心、V29/V32/V38 原正式方法**（均不走 V42 `look="L2"` 前瞻）。建议论文只报告正式集中式 CG-C/GP-C/CG-X/robust 结果，不把 V42 L2/XL2 或 V47 Centralized H2 作为正式主方法。

## 2. 局部可实施性缺口影响范围

- V44/V47 的局部约束是在**每个请求者信息集 G 内**按发送者角色单元等价类保持信道恒定；`audit_local_planner.py` 发现 V29/703001 有 3/10 个发送者局部键跨 G/t 取不同信道（tutor），V38/738000 为 0/58。H=2 规划器还在当前 G 上使用完整后验/菜单价值做选择，因此当前实现**没有证明严格跨 G 的分布式局部可实施性**。
- 该缺口只影响 V44–V47 对角色局部信息约束、协调机制及 H=2 局部规划/Unified local 的探索性主张；**不涉及**原 V29/V32/V38 正式实验、V41/V43 集中式核心（它们本身是可信集中式控制器，不声称发送者局部可测性，V41 精确安全认证不变）。V44–V47 仅作为探索性边界研究保留，不能宣称严格分布式可实施性。

## 3. V41–V47 方法、证据、负面结果、可引用数字与代码位置

| 版本 | 方法/定位 | 证据与可引用数字 | 负面结果/边界 | 代码与报告位置 |
|---|---|---|---|---|
| V41 | 独立高性能引擎：稀疏 HiGHS+活跃面精确恢复+零容差认证，保留精确单纯形回退 | V29 CG-C `31/42` U，wall 4.54→0.164s（27.7×）/CPU 2.15→0.125s（17.2×）；V32 `20/21`，0.57→0.158s（3.6×）；V38 `25/84` vs 旧 `277/924`，244.29→1.739s（140.5×wall，112.1×CPU）；exact V29/V32 5/5 `EXACT_DUAL`，V38 14/16 + 2 精确回退；V38 安全 cap/km2/pvr 全 0。 | V38 目标差来自并列最优顶点（旧84节点→新75，单步均最优）；exact V38 慢且保留2回退；不是新安全理论。 | `experiments/v41_core_engine/engine/{instance,lp,engine}.py`；`experiments/v41_core_engine/REPORT_V41_FIRST.md`；`results/first_benchmark.json`、`old_baseline_measured.json`、`v38_pairwise_summary.json` |
| V42 | 探索 CG-X 跨选项并集 LP、Sep-Mix、L1/L2、CG-XL | 4世界反例：Sep-Mix `2/5`、CG-C `5/12`、CG-X `2/3`；实际快照 V32/833000 `20/21→107/112`（+1/336）、V32/833001 `17/18→59/60`（+7/180）；V29/V38 无变化；CG-L1/L2 五快照无收益；CG-XL 无互补；安全约束全 0。 | CG-X 不是普适；依赖选项可替代/共享拒绝；V32/833001 属性 Bayes 猜中 `11/18→19/30`（最大后验仍3/4，PVR 0）提示阈值内风险转移；L1/L2 只有合成机制测试正例；CG-XL 无收益。 | `experiments/v42_joint_enhancement/engine_v42.py`；`REPORT_V42.md`；`results/v42_results.json`、`results/counterexample.json`、`results/synthetic_L2_positive.json` |
| V43 | 有限多先验鲁棒联合披露（共享策略/树、只有候选先验保证） | V43 phase1（10开发单元）：K=5 时资产越界降到0、隐私越界下降；V47 30-seed robust local 候选先验 cap/PVR 最大越界均0；鲁棒代价在 pilot 均值 −5/58464。 | 只覆盖候选先验，集外先验仍越界（V43 报告及 V47 out-of-set 证据）；R-GP-C/R-CG-C 大量相同、仅个别不同；未做连续 credal/全集保证。 | `worktrees/v40-redteam-audit/experiments/v43_robust_prior/robust.py`；`REPORT_V43_PHASE1.md`；V47 本地副本 `experiments/v47_unified_algo/algorithms_v47.py:RobustLocalEngine` |
| V44 | 角色局部等价类 LP、受限处方混合协调；Sep-Mix 对照 | V44 5快照 local 对 centralized CG-C 损失 V29 `1/14`、`1/8`，V38 `1/168`，V32 两例 0；LP 列数 `72→21`/`36→18`/`162→81`；局部安全全0；处方 bug 修复：三类别有效策略 7→15；修复后5快照 Coordinated 仍无增益。 | 受限处方协调 5快照均等于 local，无严格协调收益；局部约束仅在 G 内，不是严格全局分布式实现。 | `experiments/v44_local_coordination/{v44_methods,v44_worker,run_v44}.py`；`REPORT_V44.md`；`results/v44_results.json`、`results/math_verification.json`、`tests/test_v44_policy_library.py` |
| V45 | 两步公共历史顺序协调统一协议（4世界严格实例） | Independent `2/3`、Sequential Local Greedy/Joint/Hidden `4/5`、Centralized `1`；总 `8/3<16/5=16/5<4`；协调恢复率40%；全部前缀/最终安全0；Fraction原始/对偶证书。 | 原 V29/V32/V38 无显式授权公共广播历史；不能把接收者私有输出当公共历史；该收益仅在数学协议成立，未在真实数据复现。 | `experiments/v45_public_history/{strict_protocol,audit_public_history}.py`；`REPORT_V45.md`；`results/strict_protocol_results.json`、`public_history_audit.json` |
| V46 | 商业教育/MedAgentSim-style 两步交接合成业务 pilot | 4世界合成：最终报告任务成功 `1/6→1/5→1/3`（Independent→Sequential→Centralized），双阶段 `1/9→1/5→1/3`，回答率 `1/3→2/5→1/2`；公共历史信息增益 `2/15`，联合规划增益0，集中式优势 `1/5`；安全0；鲁棒 pilot 名义 `11/12`（central）/`2/3`（local），候选集安全0。 | 合成最小实例、非真实系统日志；顺序贪心已达 H=2/联合上界（规划额外收益0）；绝对任务成功低；集外先验仍越界。 | `experiments/v46_multi_agent_application/{business_instance,robust_pilot}.py`；`REPORT_V46.md`；`SYSTEMS_SURVEY_V46.md`；`results/v46_business_results.json`、`v46_robust_pilot.json` |
| V47 | 统一兼容性/公平 GP 对照、H=2 局部规划 30-seed pilot、局部审计 | 5快照：V29/703001 local planning `1/3→59/144`（+11/144），robust `7/18`，candidate prior violation `9/2204/93/112→0`；V32/833000 robust `20/21→11/12`；其余0。30 V38 新种子（29有效）：plan gain mean0 CI[0,0] 0/0/29；鲁棒代价 mean−5/58464 CI[−2.61e-4,+8.97e-5]；GP-Full−Robust mean+1/1624 CI跨0 7/4/18；Centralized H2−Local H2 mean0.00756 CI[0.00544,0.00967] 25/1/3（29/29候选先验越界）。 | 30-seed 规划收益0；1 seed（739025）Centralized H2 部分后继InvariantError；GP-Full与CG差异只来自去κ行/并列轨迹，无独立效用优势；跨G发送者局部一致性未强制；out-of-set先验仍越界；未扩大正式实验。 | `experiments/v47_unified_algo/{algorithms_v47,worker_v47,run_v47,pilot30_worker,run_pilot30,analyze_pilot30,audit_local_planner}.py`；`REPORT_V47.md`；`results/v47_summary.csv`、`pilot30_summary.json`、`planner_local_audit.json`、`PILOT30_REGISTRATION.md` |

## 4. GP-C 与 GP-Full 的方法来源、消融身份

- **GP-C**（正式对照）：项目 V29 `cgc_algo.ARMS_GP` 构造的通用概率基线；项目自定 cap C(3/4,3)、隐私后验行，去掉 KM-v2 κ 行与 `k2_ok`。不是外部文献直接给出的命名算法；QIF/阈值背景非本项目算法来源。V41 `run_gp_c` 实现同一策略。
- **GP-Full**（V47 消融对照）：V47 自行构造；与 `CogniGuard-Unified Robust` **同局部单元、同候选、同 H=2 规划范围、同有限候选先验**，移除 KM-v2 κ 行与 `k2_ok`；因此它是“完整 V47 统一算法去掉 KM-v2 的版本”，属于消融/公平对照，不是独立外部基线。30-seed 的 GP-Full−Robust 差值 mean +1/1624、CI 跨0，说明去掉 KM-v2 在当前数据无显著效用/候选安全差；不能把 GP-Full 的数值差异写成 GP-C 独立文献优势。
- **V41/V43/V44/V47 机制归属**：V41 精确求解/认证、V43 有限多先验、V44 角色局部、V47 H=2 规划均为 CogniGuard 项目新增实现；V42 跨选项为项目探索算法；V44–V47 是探索性扩展，论文正式方法暂保留 V32 联合合成+V41 精确认证+V43 有限多先验鲁棒。

## 5. V48 接口与停止扩展

- V48 接口文件：`experiments/v48_interface/INSTANCE_INTERFACE_V48.md`（真实教育应用字段、内部交接/外部观察者边界、候选/效用/任务成功、候选先验等）。
- 本轮无新运行、无代码机制改动；等待 Claude 的真实教育应用实例。停止 V47/H=2 及后续实验扩展，保留所有负面结果与原始失败记录。
