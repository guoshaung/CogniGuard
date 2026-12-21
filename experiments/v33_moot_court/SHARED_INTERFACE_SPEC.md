# SHARED_INTERFACE_SPEC：v33 与 v32 算法增强的共享接口

2026-12-21，第二阶段。

- v33 只以**冻结的 v29 CG-C** 为基准。不修改求解器，不开发 SEP-Select。
- 算法增强（含 SEP-Cert、SEP-Select、v32 候选算法）由 v32 分支负责。
- 本规范只定义输入、输出与评价的公共格式，保证所有方法在相同输入、相同授权范围、相同最终信道认证与相同评价器下比较。
- 参考实现：`dev2/export_instance.py`。样例：`results/shared_instance_733000_E2.json`（144 个世界，合成数据）。

## 1. 输入（实例文件，schema `cogniguard.shared-instance/v0.1`）

| 字段 | 内容 | v29 对应 |
|---|---|---|
| `worlds[]` | 有限世界：编号、分量取值、先验（精确有理数字符串） | `Inst.Y`、`Inst.prior` |
| `asset_targets` | 每个知识资产目标 T 在每个世界上的取值 | KM-v2 目标原子 ('tgt', T, v)；`cgc_algo.value_sets` |
| `personal_attribute` | 受保护个人属性 S_D 在每个世界上的取值 | `Inst.sec` |
| `parties` | 接收者 n、数据主体、服务方智能体 m | `Inst.N`；智能体只作元数据 |
| `initial_knowledge` | 每个接收者的初始知识 K0、初始持有 held0，以及全体可见的公开常量 | `Inst.K0`、`Inst.held0` |
| `coalitions` | 受保护联盟大小 k_comb、k_prob，以及视图列表 | `Inst.views_comb/prob` |
| `units` | 每个登记单元的完整取值、粗化类、属主智能体、类型 | `Inst.val`、`Inst.cls` |
| `requests[]` | 登记请求序列：步号、请求者、候选单元（按顺序） | `Inst.types`、`inst.seq` |
| `channel` | 候选形式 R/D/X/LP；最终执行信道 = 候选 ∘ 运行时回退 ∘ 后过滤；拒绝与降级都是观察 | `algos_fast.menu`、`_cert` |
| `certification` | 隐私判据、资产上限、可能性复核与参数 | `cgc_algo.Policy` |
| `utility` | 即时效用 U_η 与选择规则（IMMEDIATE，并列顺序 LP < R < D < X） | `A.U_eta`、`choose` |
| `witnesses` | 编译出的重构见证（KM-v1 单元级） | `gen.determination_witnesses` |
| `sha256` | 实例文件的哈希 | 进入策略身份 |

**信息集可测性**：每个方法在第 t 步只能用请求者的信息集 G 决策。

- G 由请求者 K0 格加上已送达给请求者的输出确定，即 `Inst.key((r,), node)`。
- 任何方法不得读取真实世界或他人输出。

## 2. 方法接口

```
policy = METHOD(instance)                        # 离线
step(policy, G, t) -> mechanism: y -> Dist(output)   # 只依赖 G（及公开常量）
```

各方法的实现位置与状态：

| 方法 | 实现位置 | 状态 |
|---|---|---|
| CG-C（原版） | `v29_cgc/cgc/cgc_algo.run(inst, ARMS_CG["CG-C"])` | 冻结，可用 |
| GP-C | `cgc_algo.ARMS_GP["GP-C"]` | 冻结，可用 |
| Knowledge-only（完整：KM-v2 加资产上限，无隐私行） | v32 负责：`Policy` 加一个隐私关闭开关，或 `menu` 用 mode="comb" 加 cap 行 | 待实现 |
| Privacy-only | `run_phase1.run_method("P\|IMM")` | 可用 |
| SEP-Cert | v32 负责：两侧各自优化出 π_K、π_P，在最终信道上做完整联合认证，不通过时按登记规则回退 | 待实现（回退规则须先登记） |
| SEP-Select | v32 负责：两侧全部候选取并集，在最终信道上逐一完整联合认证，统一按效用选择 | 待实现 |
| v32 候选算法（A1-J 等） | v32 分支 | v32 交付 |

**公平性约束**（所有方法相同）：

1. 实例文件相同（sha256 一致）。
2. 授权范围相同：接收者只能收到本人请求的登记单元的 R/D/X 形式。
3. 最终信道认证相同：隐私判据、资产上限（**必须包含资产恢复概率上限**，即 v32 发现的 S2.3 遗漏）、可能性复核。
4. 评价器相同：`eval_v29.evaluate_v2` 加 `near_certainty.unit_metrics`，用独立的执行树审计，不信任方法自报。
5. Proposition 1 回归：候选集合、信息状态、认证条件与选择规则相同时，顺序过滤与联合过滤的执行树哈希必须相同。不得为制造联合优势而削弱顺序基线。

## 3. 输出与审计记录

**每步决策记录**：

- 步号、请求者、信息集键、候选集合、通过认证的集合、选中项、实际输出；
- 策略身份：policy_id、policy_sha256、runtime_build_hash、instance sha256。

**执行树**：`trees[t]: {(y, hist): weight}`，与 v29 相同，用于审计与离线评价。

**宿主运行**（v33 `host/`）：

- 决策回执哈希链 D、宿主送达记录 H、客户端捕获 C；
- 运行时策略表由执行树导出（`host/export_policy.py`），按 sha256 绑定到策略身份。

**状态更新**：每步把 (请求者, 输出) 追加到全局历史；各视图按成员关系更新观察。

**审计指标**（统一）：精确重构、C(0.75,3) 严格违规、PVR、当前份额超上限、资产与隐私的猜中增益、边界饱和率。

## 4. 联合认证与联合合成分开验证

- **联合认证的作用**：比较单侧方法与 SEP-Cert、SEP-Select 的违规率。SEP-Cert 和 SEP-Select 经过完整最终信道认证，原则上应满足安全约束，不预设它们违规。
- **联合合成的额外效用**：在 SEP-Select 与 CG-C 都安全的前提下，比较配对效用差。
  - 区间包含 0 时写作“未发现明确额外收益”，不写“证明没有收益”。
  - v32 第二轮已给出单步命题与 4 世界反例：联合合成在前提成立时单步不劣，且可严格更优；多轮没有一般优势。v33 的比较应引用这一结论，不重复推导。
