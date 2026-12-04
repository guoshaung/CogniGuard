# V6 方法—代码—实验对应表（2026-12-04，草案）

继承 `experiments/cgc_e2e_hosts_v1/METHOD_CODE_EXPERIMENT_MAP.md`（含同日更正），并加入 V6 的新增项。

**证据等级：**
- **T**：理论；
- **S**：离线；
- **ST**：结构化测试；
- **RH**：真实宿主；
- **H**：未验证。

| 方法组件 | 定义 | 冻结代码 | 运行时代码 | 宿主上实际执行了什么 | 证据 | 等级 |
|---|---|---|---|---|---|---|
| 组合约束，联盟 ≤ k | V6_METHOD_FREEZE §2 | `ma.comb_ok` | `reconstruction.check_release`、`ReleaseGate` | OpenMAIC sidecar B3（词面计量） | D1、E-V1 H5、V4 A1、rep0、ACCUM | T、S、ST、RH |
| 组合侧 k = N 等价于全局账本 | V6_K_POLICY §2（由单调性直接推出） | — | sidecar B2 | OpenMAIC B2 | E-K1（待正式结果）；rep0 | T、S |
| 概率约束，单主体视图 | max(τ, V1) | `dual.py` | `ReleaseGate.release_with_policy` | **未在宿主上执行** | DS；V4 G5 112/112 | S、ST |
| 概率约束，联盟视图 | THEORY_FIX | `ma_d1.menu_cert`、`certify` | **无** | **无** | D1 H0（精确审计）；E-K1 | S |
| OPD / K-OPD | OPD/THEORY | `ma_d1.choose("OPD_UNI")`、`kopd.py` | `DisclosurePolicy.choose`（单主体） | **无** | DS、D1 H1、V15、KOPD | T、S |
| k 的选择（K_POLICY） | V6_K_POLICY | 复用 `md.make`、`ma_d1` | sidecar 参数 `--k` | OpenMAIC 中 k = 1、2、3 的部分格（rep0 sens 计划） | **E-K1**（离线，运行中）；E-K2（计划） | S；H |
| C2 反馈信道 | V6_CHANNEL_SPEC C2 | — | **无**（计量器看不到 "Yes"） | 未覆盖 | NCAL 4/5、0/15；rep0 S10 | RH（只是测量） |
| C3 选择 / 拒绝信道 | V6_CHANNEL_SPEC C3 | `ma_d1`：可模拟的菜单 | sidecar B2、B3：**不可模拟** | B3 的拒绝依赖同伴持有 | **E-C3a**（ST）；E-V1 H1（S） | T、S、ST |
| C4 时间信道 | V6_CHANNEL_SPEC C4 | — | 缓冲 → 判定 → 发出 | 存在，未测量 | E-C4a（计划） | H |
| 策略身份绑定 | E-V1 的教训 | `ev1.py`（A4） | `governor.set_policy_version`、`identity` | OpenMAIC | E-V1 H4；rep0 S6、S8 | S、RH |
| D、H、C 三层证据 + 四值审计 | IMPLEMENTATION §3；定理 S | `audit.py`、`ev1.py` | 账本（两条哈希链） | OpenMAIC | 单元测试；rep0 | T、S、RH |
| 跨会话持久的账本 | V6_THREAT_MODEL §1 | — | sidecar 只需传入同一个 db 路径（未做成默认） | ACCUM：persistent 条件 | ACCUM_WB（n 很小） | RH |
| Yuxi / MedAgentSim | HOST_AUDIT §2、§3 | — | 只有适配器 | **未运行** | — | H |
