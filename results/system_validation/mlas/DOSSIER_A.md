# DOSSIER A：CogniGuard 五项机制的历史设计审计（KSM / 概率型保护与 CAIC / OPD 与预测增强 / LGC / LCC）

日期：2026-12-02。性质：**只读审计**。没有修改、移动或删除任何已有文件，没有切换分支，没有提交，没有调用 LLM 或 API。其他分支的内容都用 `git show <ref>:<path>` 和 `git grep <ref>` 读取。没有读取 `secrets_private.jsonl` 或 `.env` 的值。

## 0. 口径

### 0.1 检出状态
- 仓库：`/Users/MBP/Exp/CogniGuard/.project`。
- 当前分支是 `exp/cogniguard-sdrag-pilot`，HEAD 为 `4468b22`（2026-12-02）。
- 工作树有未提交改动，例如 `docs/ARCHITECTURE.md`、`docs/code-map.md`（`git status`）。下文这两份文档的行号按**工作树版本**引用。

### 0.2 引用写法
- 其他分支写成 `分支:路径:行`。
- 当前工作树写成 `路径:行`。
- `paper/main.tex` 指 `origin/paper/eswa-manuscript` 上的第二版（`cf627ff`，2026-11-30），本文记为 **v2**。
- `paper/archive/v1_20261130/main.tex` 是第一版，记为 **v1**。
- 思维导图：`docs/CogniGuard 项目全景图（实验与目录可展开）.xmind`，用 `unzip -p … content.json` 解析，按“页 > 主题路径”引用。

### 0.3 名称来源
五个缩写里，只有 CAIC 和 OPD 在正文中作为缩写出现。

| 缩写 | 文档中的实际名称 | 出处 |
|---|---|---|
| KSM | Knowledge State Model，$x_t=(K_t,\{\beta_t^v\},\mathcal P)$ | 只出现在 v2 图 2 的位图标签上（`origin/paper/eswa-manuscript:paper/figures/fig2_overview.png`）。正文称为 “knowledge state”：v1:74、v1:234；v2:142、v2:247–249 |
| CAIC | Coalition-Aware Inference Control（v2 §5 标题，v2:257）。v1 称为 Coalition-Aware Leakage Control（v1:245） | 仓库内的名字是 CA-PD，即 `cogniguard/governance/reconstruction.py`。见 `origin/paper/eswa-manuscript:paper/README.md:44` |
| OPD | Opportunity-Preserving Disclosure。仓库内的名字是 A1 / `OPD_UNI` | `origin/paper/eswa-manuscript:paper/README.md:45` |
| LGC | Lifecycle Governance。图 2 底栏的 Propose → Evaluate → Commit → Serve 四阶段 | 图 2 位图；正文见 v2:253–254、v1:241–242 |
| LCC | **Lineage-aware Contamination Containment**（谱系感知的事后污染隔离） | `paper/eswa-evolving:experiments/evolving_r3_20261129/REPORT.md:1,52`。“版本级 LCC”见 `…/evolving_r5_20261129/REPORT.md:43`，英文段落里称为 “version-level lineage quarantine”。另见 `dev/source-evidence:protection/watermark/wpt/FINAL_REPORT.md:201` |

“预测增强”这个字面词在所有分支、文档和导图中都**检索不到**（`git grep` 和 `grep -r` 都为 0）。本文在 §3 按两种可查证的含义处理：
- (i) OPD 机会值里的任务分布估计 $\hat q$，以及与预测相关的前瞻；
- (ii) 给泄露预测或治理决策加第二信息量的候选，包括 DEGC、KSL、LH2、CGC3 和 MS 软风险。

### 0.4 状态分类
- **INTEGRATED**：在运行时路径上被调用，包括 `host_release`、`ReleaseGate`、教育 pipeline 和代码场景。
- **VALIDATED**：已经实现，并在独立实验中测试，但没有接入运行时。
- **DESIGNED**：只有设计文档，或者只有部分实现。
- **NOT SUPPORTED**：明确不在设计范围内。

## 0.5 结论总表

| 机制 | 当前状态 | 一句话理由 |
|---|---|---|
| KSM | **INTEGRATED（只有组合部分）**；信念 $\beta_t^v$ 部分为 VALIDATED | 组合部分（回执持有 $K_t$、见证和策略 $\mathcal P$）在 `DisclosureStore`、`TargetRegistry`、`AccessRegistry` 里运行。每个视图的后验 $\beta$ 只存在于实验引擎 `dual.py`、`ma.py`、`ma_d1.py` |
| 概率型保护（LP、后验阈值） | **VALIDATED** | 实现只在实验代码里，`cogniguard/` 包里没有 LP 或后验判定。`governance/degc.py` 在包里，但只被实验调用，而且 DEGC 已 STOP |
| CAIC | **INTEGRATED（需显式启用）** | `check_release` 即 CAIC，由 `ReleaseGate` 在 `host_release`、代码场景和教育 pipeline 上调用。教育路径默认关闭 |
| OPD（双语义） | **VALIDATED** | 只在有限事件实验中验证。运行时用的是“剩余距离指数定价”，这恰好是论文附录 C(i) 记录为已放弃的机制 |
| 预测增强（$\hat q$ 与第二信息量） | **DESIGNED**（$\hat q$），第二信息量候选全部 **STOP** | $\hat q$ 只在实验中用经验频率给出，没有运行时预测器。DEGC、KSL、LH2、SP、MS 软风险都已停止 |
| LGC | **INTEGRATED** | 运行时有 reserve → commit 复核 → cancel、存储级锁和 MySQL 命名锁。论文明确说这是工程实现，不是研究贡献 |
| LCC | **VALIDATED（只在 `paper/eswa-evolving` 分支）**；对当前包是 **NOT SUPPORTED** | 谱系隔离、选择性复核和单元修复只在该分支的 `cogniguard/evolution/`，没有合并进 HEAD。当前论文主线（v2）和当前包都把投毒和完整性放在范围外 |

---

## 1. KSM：统一知识状态

### (a) 设计定义与意图
- **v1:74**：“one mechanism and one state”。状态记录三项：谁持有哪个知识单元、每个攻击者视图的公开后验、每份资产挂的策略。
- **v1:234–239**：$x_t=(K_t,\{\beta_t^v\},\mathcal P)$。
  - $K_t$ 由持久回执推出，回执存内容哈希和来源；reserved 与 delivered 都算持有。
  - 后验按 $\beta^v_{t+1}(s)\propto\beta^v_t(s)P(Y^v_t=y\mid s)$ 更新，即 v1 式 (update)。
- **v2:247–249**：同样的定义，补充两点：
  - 计量器“可以多算、不可漏算”；
  - 治理动作 $(\mathrm{Rel},v)$、$(\mathrm{Deg},c)$、$\mathrm{Rfs}$ 都作为事件记录。
- **v2:164–174，假设 S（Observation sufficiency）**：所有保证都只在记录上证明。要迁移到真实观察，需要三条：(a) 所有被传达的单元都被记录；(b) 输出不超出单元谓词；(c) 措辞、时延等与秘密条件独立。
- **v1:79**：贡献 1 是“unified formulation”，即两种语义共享一个知识状态。v2:80 改写为 “Two semantics over one knowledge state”。
- **形式化源头**：`docs/FORMAL_DEFINITION_v0.1.md`（`8d38f9d`，2026-11-24）。
  - §1.2：单元就是谓词；
  - §1.3：$L^*(A)$ 是相对先验的增量泄露，并取单调闭包；
  - §1.4：推导集（见证），引理 1；
  - §2：回执与合谋视图 $A_C$；
  - §3：计量器的可靠性条件 $M(x)\supseteq A_x$；
  - §5：A1–A4 四条假设。
- **思维导图**：页「先看全局」> 系统怎么决定放行 > 组合约束 · 防止信息被拼齐（“放行前合并请求者或联盟已持有的信息”）。

### (b) 针对的威胁
- 诚实但好奇、至多 $k$ 人的合谋，会汇集各自合法拿到的单元（v2:108–116）。
- 单次视图的推断把握上升（v2:49）。
- 状态是后两项判定的共同输入。
- **明确不在模型内**（v2:116、v2:742）：
  - 大于 $k$ 的联盟；
  - 没有经过治理层记录的转发；
  - 输出泄露超过记录。

### (c) 实现位置
**当前工作树 `cogniguard/`：只有组合部分。**

| 组件 | 位置 |
|---|---|
| 持有 $K_t$ | `cogniguard/runtime/disclosure_store.py`（MySQL 回执；reserved、delivered 计入，cancelled 不计）。读取口是 `holders_of`，见 `cogniguard/runtime/release_gate.py:290–299` |
| 策略 $\mathcal P$、见证 | `cogniguard/governance/targets.py`（`ProtectedTarget.witness_sets`，HMAC 承诺） |
| 授权 | `cogniguard/governance/access_policy.py` |
| 计量器（文本到单元） | 接口 `cogniguard/governance/meter.py`；实现 `cogniguard/runtime/meters.py` 的 `LexicalMeter` |
| 架构说明 | `docs/ARCHITECTURE.md:30–52,65–85` |

**信念 $\beta_t^v$ 不在包内**，只在实验代码里：
- `experiments/cogniguard_dual_20261129/dual.py`：`Ctx`、`branches`、`pkey`，第 100–200 行；
- `experiments/cogniguard_ma_dual_20261130/ma.py`：`Ctx`，第 67 行；`extend`，第 243 行；`audit`，第 379 行；
- `ma_d1.py`：`agg_ex`、`vmax_ex`，第 48–64 行；`audit_exact`，第 312 行。

这些实验在当前 HEAD 上可见，最早分别出现在 `exp/cogniguard-dual-semantics@673482f` 和 `exp/cogniguard-ma-dual@43dde3d`。

**另一套“概率化知识状态”**：`cogniguard/governance/degc.py`（`6ff7f7b`，2026-11-25）中的 `KnowledgeBelief`、`BetaCalibrator`。它是对校准后弱证据的 Beta 后验。只有 `experiments/cogniguard_degc/*` 和 `experiments/cogniguard_ksl/audit56/real_b2.py` 引用它，运行时没有调用。

### (d) 运行时集成
调用链如下：

```
host_release.release_model_text (cogniguard/integrations/host_release.py:103–145)
  → ReleaseGate.select_and_reserve (release_gate.py:187–225)
    → _knowledge_for → store.holders_of (release_gate.py:290–299)
    → check_release
  → commit 后回执进入 DisclosureStore，成为下一次请求的状态
```

- 宿主适配器 `cogniguard/integrations/hosts/{openmaic,yuxi,medagentsim}.py` 调用这条链。
- 教育链路：`cogniguard/workflows/pipeline.py:235–243,360–420` → `runtime/gateway.py:62–90,330–360`（commit 或 cancel）。
- **信念部分不在任何运行时路径上。**

### (e) 测试过它的实验（含失败）

| 实验 | 日期 / 分支@提交 | 样本 | 结果 | 判定 |
|---|---|---|---|---|
| NoWM Phase 1（CA-PD 加动态知识状态 BGE+NLI） | 2026-11-24，`exp/cogniguard-nowm-phase1@2d8e9b8` | 网格模拟；CA-PD 与暴力枚举 4,000/4,000 一致 | 单独 CA-PD 危险放行 0.15–0.42；单独动态状态 0.65–0.81；合用 0.003–0.041，效用 ≥ 0.995（k ≥ 2，4/4）。high/k1 一项不支持 | 支持（有例外组） |
| Gate 0–2（只看回执是否危险；证据预算） | 2026-11-24，`dev/source-evidence@05a58cb`，`experiments/capd_gate012_20261124/RESULT.md` | 22,680 次运行 | Gate 0 支持：B0 危险放行 0.23–1.10/运行。伪造事件证明时 269/270 次运行出现预算低估；“持有证据当事件证明”（B2）在错误归因下危险放行 9 次和 11 次 | 支持（开发验证）；暴露出未记录转发这一前提 |
| E3b-v2（文本到单元，假设 S (a)(b)） | 2026-11-24，`exp/e3b2-paraphrase@1bb9a6a` | 100 个秘密，702 个单元视图 | A1：PredicateMeter 漏判 0.39–0.41。A2：36% 视图超标 | **不支持** |
| Protocol B（计量漏判导致失败） | 2026-11-25，`exp/cogniguard-comparison-phase2@3326acf` | 116 个场景 | 计量漏判 36/52 | 负结果 |
| DEGC（概率化状态、双熵） | 2026-11-25，`exp/cogniguard-degc@b42dd4e`，`SUMMARY_CN.md` | 阶段 B；246 对人工标注 | 第二重熵没有独立贡献；Ours 与 EC2 逐点相同。“历史状态概率累积 L3h”危险放行 −0.059 | **STOP**（L3h 为探索性正信号） |
| KSL-V2 与 audit56 | 2026-11-25，`exp/cogniguard-ksl-v2@9f5242b` | 518 次 glm-5.2 调用；Eedi 313,236 个子集 | “CA-PD 漏 56 例”被推翻（适配器错误） | **STOP**（附勘误） |
| C2 诊断（请求者可见状态与拼接信道） | 2026-11-30，`exp/cogniguard-dual-c2-diag@d4122b0` | 最小反例 | 拼接信道后验 0.5 > 0.34；修复后两步 0 违规 | 已报告（理论修正） |
| V0（完整文本信道） | 2026-11-30，`exp/cogniguard-vertical-v0@b2d7fa6` | 15 个场景 × 2 个 τ | 精确审计 0 违规。但引擎“只有 R 记入持有”，少记了文本覆盖；识别器漏判隐含覆盖 706/1007 | 可行性成立；**状态记账缺陷已暴露** |
| V1 开发（多轮知识服务） | 2026-12-01，`c7f860b`，`results/knowledge-service/development-20261201/` | 15 个开发场景 | 只有 1 个场景出现联盟独立重构 | 开发结果，正式实验**未运行** |
| 宿主审计对照（运行时 LexicalMeter） | 2026-12-02，`experiments/host-audit-comparison/`，`results/host-audit-comparison/REPORT.txt` | 120 份存档回答 | 默认计量额外拦截 16/116（13.8%），都没有完整规范化匹配 | 描述性（计量偏保守） |

### (f) 状态
- **INTEGRATED（只有组合部分 $K_t$ 和 $\mathcal P$）**。
- 信念部分 $\beta_t^v$ 为 **VALIDATED**（只在有限事件实验中）。
- 文本到状态这一步（假设 S）在 E3b-v2 中**不支持**，在 V0 中暴露了记账缺陷。

---

## 2. 概率型保护（后验与熵预算、LP 机制、阈值）与 CAIC

### (a) 设计定义与意图

**CAIC**
- 定义：v2:176–186 Def. `def:caic`；v1:169。
  - 见证族 $\mathcal W$ 是使 $L^*(W)>\tau_b$ 的极小单元集合。
  - 状态 $k$-safe 当且仅当任意 $|C|\le k$ 的联盟持有中不含见证。
- v2 §5（v2:257–315）把它归约为 minimum-helper 覆盖问题，用位掩码子集格 DP 求解。
- 性质：
  - 每一步都是“最宽松的安全规则”（v1:80）；
  - 与全局并集账本的差异只在 $\lceil w/a\rceil>k$ 时出现（v2:312–315）。
- 思维导图：页「先看全局」> 组合约束。

**概率型保护**
- v2:188–196 Def. `def:prob`：对每个受保护视图和每个正概率观察，$V_g(\beta_{t+1}^v(\cdot\mid y))\le\max(\tau_p,V_g(\beta_t^v))$。这是“风险不增”，不是无条件的 $\tau_p$ 上界。
- §7（v2:376–444）：
  - 治理动作本身也是信道的一部分；
  - LP 机制 `eq:lp`（v2:383–390），输出为 Rel、Deg、Rfs；
  - “分别认证的信道不能组合”，有反例（v2:391–401）；
  - 充分条件 requester-measurable selection（v2:405–418）；
  - 从浮点到精确认证（Algorithm cert，v2:422–438）；
  - jointly safe menu（v2:442–444）。
- 阈值：
  - $\tau_p\in\{0.34,0.5\}$（DS / D1）；
  - $\tau_b$ 是比特尺度，默认“猜中把握 ≤ 1/2”，即 $\tau=\log_2K-1$（`docs/FORMAL_DEFINITION_v0.1.md` §1.4）。
- 归约条件 (C1)–(C4)（v2:198–224）：满足时，联盟无见证当且仅当从未出现概率阈值的历史越界。
- 思维导图：页「先看全局」> 概率约束 · 限制推断把握。
- 论文定位（`origin/paper/eswa-manuscript:paper/REVISION_REPORT.md:10`）：CAIC 与概率型保护是“两种约束语义，不是独立算法贡献”。

**“熵预算”**
- 论文主线**没有**熵预算机制。相关的只有：
  - DEGC 的“泄露熵与状态熵”双熵（`cogniguard/governance/degc.py:1–25`，已 STOP）；
  - 外部方法 OCELOT 的累计预算 $\Sigma\mathrm{cost}\le B$，被用作近似基线（`archive/EXPERIMENT_MASTER_TABLE.md` §0）。

### (b) 针对的威胁
- **CAIC**：有界联盟把各自合法拿到的无害碎片拼成受保护资产（v2:49、v2:108–116）。
- **概率型保护**：不必拼齐完整答案，单个视图或联盟的推断把握也会明显上升（v2:49）。
- 两者共同排除了“值依赖的拒绝本身泄密”的问题（v2 §7.1）。
- **不防**：
  - 联盟大于 $k$；
  - Sybil，因为 $k$ 假设身份数有限；
  - 未记录的转发；
  - 文本超出谓词的泄露（v2:742）。

### (c) 实现位置

**CAIC：在当前包内。**
- `cogniguard/governance/reconstruction.py:23–64` `check_release`：
  - 只检查包含接收者的联盟；
  - 缺失单元多于 20 个时记为 `too_large` 并按已暴露处理（第 45–50 行）。
- `_minimum_helpers` 位掩码 DP：第 128–158 行。
- `residual_distance`：第 67–98 行。
- 历史提交：`9f373a0`、`a85d9e4`、`f40c2ca`（2026-11-22 至 11-23）。

**概率型保护：不在包内。**
- `experiments/cogniguard_dual_20261129/dual.py:28,121–155`：`linprog(method="highs")` 构造机制 LP；第 158 行 `menu`。
- `experiments/cogniguard_ma_dual_20261130/ma.py:193`：多主体 LP。
- `ma_d1.py:127,151–196`：`certify` 做精确有理数认证与修复；第 204 行 `menu_cert`；第 312 行 `audit_exact`。
- 前身：`exp/cogniguard-cgc-v4:experiments/cogniguard_cgc4/b_exp.py`（JC、鲁棒 LP），`exp/cogniguard-cgc-v3:experiments/cogniguard_cgc3/cand_b.py`。
- `grep -rn "posterior|linprog|tau_p" cogniguard/` 在非测试代码中为 0。

### (d) 运行时集成

**CAIC：INTEGRATED，但需要显式配置 `coalition_k`。**
- 调用链：`host_release.release_model_text` → `ReleaseGate.select_and_reserve` → `_coalition_allows` → `check_release`（`release_gate.py:258–263,301–312`）。
- 单请求路径：`evaluate_and_reserve` → `_reconstruction`（`release_gate.py:143–185,350–374`）。
- 教育链路：`pipeline.py:360–420`（`_refuse_reconstructable_release`）。只有目标登记、`coalition_k` 和回执库三项都配置时才启用（`pipeline.py:370–380`；`docs/ARCHITECTURE.md:52`）。
- 生产入口 `run_protected_education` 由调用方构造 pipeline（`applications/education/protected_access.py:17–29`）。
- 包内非测试代码里，只有 `examples/code_domain_demo.py:72` 设置了 `coalition_k=2`。宿主接入时由集成方构造 `ReleaseGate`。
- 已有的运行时实测：
  - `experiments/host-audit-comparison/compare.py:103`；
  - `experiments/system-validation-mlas/pilot_sumleaks.py:152`，`coalition_k=1`，见 `results/system-validation-mlas-20261202/PILOT_STATUS.md`。

**概率型保护：没有运行时路径。**

### (e) 测试过它的实验

**CAIC / CA-PD**

| 实验 | 日期 / 分支@提交 | 样本 | 结果 | 判定 |
|---|---|---|---|---|
| E2 | 2026-11-23，`exp/capd-eval@2a6492e` | 680 个组合 | H1：k ≥ g 时 CRR = 0。H2 无法判定 | H1 支持 |
| E3a（关系感知 capd_rel） | 2026-11-23，`exp/capd-eval@87987dd` | 合成 | H2 支持；**H3 不支持**（跨组出现 5 个反例） | 部分不支持；附录 C(ii) 弃用 |
| E5 / E6 / E7 | 2026-11-23，`dev/source-evidence@dd913fd / f16a2b1 / 919c657` | 合计 2,820 次运行（v1:409） | g ≤ k 时违规 0；对预算类的违规率差 0.73–1.00；FAR_normal 0.02–0.14 | 支持 |
| E9（精确性与扩展性） | 2026-11-24，`exp/cogniguard-ma-dual@df3747c` | 839 + 900 对 | DP、NAIVE、BNB 完全一致。m = 12 时 P95 为 22.6 ms；**m = 20 超时**；DP 并非普遍最快 | 支持（限定规模） |
| E10（对比 WS04 配额与并集账本） | 2026-11-24，`df3747c` | 1,540 次运行 | 对配额 +6.6 至 +56.8 pp（42/42）；**k ≥ 3 时与 union_view 决策等价** | 支持，并写明局限 |
| E11（联盟规模边界） | 2026-11-29，`exp/cogniguard-e11-dual@814a562` | 3,240 次运行，108 格 × 10 个种子 | H2 40/48 格 +0.4 至 +5.5 pp；H4：g > k 时违规 39–89% | 支持（边界已刻画） |
| WS04 / 经典推断控制 | 2026-11-24，`dev/source-evidence@00fa805` | Phase 1 状态 | 配额拒绝而 CA-PD 安全放行的共 3,636 条 | 支持 |
| Phase 2 / Protocol A | 2026-11-25，`exp/cogniguard-comparison-phase2@7a31e29` | 24,000 次运行 | k ≥ 2 时危险放行比 Sum Leaks 结构代理低 0.67–0.96（12/12）；与暴力枚举 162,000 条决策相同 | 支持 |
| Protocol B | `@3326acf` | 116 个场景，10,081 次调用 | CG 0.336，低于 ToM 0.595 和 CoDef 0.560 | **负结果** |
| Protocol B4 | 2026-11-27，`exp/cogniguard-protocol-b4@980e9b5` | 116 个（另有 111 个稳健性场景） | CG-LLM 危险放行 0.147，ToM 和 CoDef 为 0.043 | **NOT_SUPPORTED** |
| Protocol C | 2026-11-28，`@35792e1` | Eedi，100 个目标 | 比 ToM-R 和 CoDef-R 泄露低 30–36 pp；H1、H3 不成立，H2 成立 | 部分支持 |
| Protocol D | 2026-11-28，`@aee6370` | n = 27（计划约 150，余额耗尽） | 对共用账本 +0.025 [−0.003, +0.056] | **STOP** |
| Protocol E | 2026-11-28，`@65bb728` | n = 148，约 14M token | 泄露 0.7–1.4%，ToM-R 和 CoDef-R 为 54–59%；6/8 成立 | 总判定 **STOP** |
| LH2 P0 | 2026-11-26，`exp/cogniguard-latent-h2@f80696e` | 合成 | CA-PD(k = 1) 下仍有 40.2% 状态越界；H₂ ≡ Köpf–Basin，ΔAUC +0.0014 | **STOP** |
| MS（见证误设） | 2026-11-27，`exp/cogniguard-misspec@06190ae` | 54 种设置 | 只有 2/54 达标 | **STOP** |
| 宿主审计对照（运行时） | 2026-12-02 | 120 份回答 | 字面违规拦截 4/4 | 描述性 |
| MLAS Sum Leaks pilot（运行时） | 2026-12-02，未提交 | 冒烟，4 次运行 | 7B 后端无法区分各组，闸门从未触发 | 冒烟，**不可用于判定** |

**概率型保护**

| 实验 | 日期 / 分支@提交 | 样本 | 结果 | 判定 |
|---|---|---|---|---|
| CGC3-B（双通道） | 2026-11-25，`exp/cogniguard-cgc-v3@4caefe0` | 1,040 个单步 + 233 个两步实例，LP 精确求解 | 对可模拟审计 +12.2 pp；只按内容通道计账的方法有 15–31% 实例越界 | 探索性正信号 |
| CGC4-B（JC 鲁棒 LP） | 2026-11-26，`exp/cogniguard-cgc-v4@8491a84` | 332 个精确实例（v1:486） | 鲁棒机制没有违反定义 | 支持（附录） |
| DS（双语义，单攻击者） | 2026-11-29，`exp/cogniguard-dual-semantics@9d9ef99`（预注册）/ `673482f` | 370 个实例，690 个（实例, τ） | H0–H3 支持 | 支持 |
| 收尾全分支审计 | 2026-11-30，`exp/cogniguard-ma-dual@6a84b91`，`…/cogniguard_closeout_20261130/SAFETY_STATEMENT.md` | 每组约 20 万分支 | 组合型 0。概率型在 1e-7 容差下为 0；**精确零容差下 1.6–2.0% 分支越界，最大 7e-16** | 表述降级为“浮点容差安全”，不是精确认证 |
| MP 第一次正式运行 | 2026-11-30，`@93799a4` | 285 个实例 | **H0 FAIL**：54 个分支来自约 1e-13 的 LP 残差，效用比较按预注册停止 | **失败**（如实保留） |
| D1 重跑（精确认证） | 2026-11-30，`@2fea0d4`（偏差）/ `43dde3d` | 285 个实例，520 个单位，每组约 50–57 万分支 | 精确审计 0 违规；认证失败约 0.6%，几乎全部修复 | 支持 |
| Dual follow-up P1 | 2026-11-30，`exp/cogniguard-dual-followup@e3e46ec` | 诊断 | 多主体诊断遇到 C2 障碍 | **停止**，转入 C2 和 D1 |
| V0 | 2026-11-30，`@b2d7fa6` | 30 个单位 | 文本层精确审计 0 违规；只靠组合型拦截的比例为 0% | 可行性 |
| DEGC（概率化状态与熵） | 见 §1 | — | — | **STOP** |
| 概率型隐私机制筛选 | 2026-12-02，`@4468b22`，`results/prob-privacy-screening-20261202/SCREENING.md` | 只读审计 | G1–G6 多数已被 OCELOT 或 Pufferfish 覆盖 | 总体 **STOP**，只有 G5 保留为 ANALYZE |
| 方向 3（多联盟概率状态共享） | 2026-12-01，`b2ee7bd`，`results/coalition-state-audit/README.md:7` | 理论审计 | 已由 Kawamoto 2017 和 Dec-POMDP 覆盖 | **否定**为主创新 |

### (f) 状态
- **CAIC：INTEGRATED**（opt-in；宿主路径和代码场景可用，教育路径默认关闭）。
- **概率型保护：VALIDATED**（只在有限事件中验证；多主体经过精确认证；单攻击者只到浮点容差）。
- 自然语言端到端**从未运行**（`origin/paper/eswa-manuscript:paper/TODO.md` B1；`archive/EXPERIMENT_MASTER_TABLE.md` §7 最后一行）。

---

## 3. OPD（双语义）与预测增强

### (a) 设计定义与意图

**OPD**
- v2:75、v2:318–373。
- 目标：$a_t\in\arg\max_{a\in\mathcal M_t}\mathbb E_{o\sim a}[u(j_t,o)+\lambda\Phi(x_{t+1}(o))]$，其中 $\Phi=\sum_j\hat q_j\varphi_j$（式 `eq:opd`，v2:330–336；Algorithm `alg:opd`，v2:339–350）。
- 离线问题是 NP-hard（v2:323–328）。
- $\varphi$ 有三种实例化，不得混为同一实现（v2:363–371）：
  - Soft $1-\gamma^{n_j}$，用于 L5/CGC5；
  - Hard $\mathbf 1[n_j>0]$；
  - Service-weighted，用于 DS 和 D1。
- 三处近似（v2:373）：不展开树、不延迟服务、其他请求者的知识状态取近似。**近似只影响选哪一项，不影响安全。**

**双语义（unified OPD）**
- v1 §7.3（v1:385–390）。
- 菜单只含同时满足两种语义的算子。在菜单上做近视 LP 加机会项，不是对机制与机会的联合最优。

**预测增强**
- (i) 任务分布估计 $\hat q$：“taken from history”（v2:742）。L5 用经验 $\hat q$（v2:808）。
- (ii) 第二信息量与前瞻候选：
  - CGC3-A“前瞻式双量”（`exp/cogniguard-cgc-v3:…/REPORT_CGC3.md` 总览）；
  - 影子价格 SP；
  - 软风险 A1。
- 早期 C²-RAG 线有“不完美预测”实验代码：`experiments/c2rag_imperfect_forecast_20261027_01/forecast.py:1–40`，是隔离的贝叶斯任务模式预测器。**本机没有找到它的运行结果**，`RESULTS_DIR/c2rag_imperfect_forecast_20261027_01` 不存在。

**思维导图**：页「先看全局」> 前瞻策略 · 保留后续服务机会；页「主线与实验」> 双语义与自然语言。

### (b) 针对的威胁
- OPD 不是防御机制，它解决的是**安全约束下的可用性**。
- 今天安全的放行，可能让以后的合法请求无法服务（v2:49）。
- 安全由 $\mathcal M_t$ 的硬约束承担。打分前先剔除违规项（图 2：“candidates excluded before scoring”）。

### (c) 实现位置
- 只在实验中：
  - `exp/cogniguard-cgc-v4:experiments/cogniguard_cgc4/a_engine.py`、`a_exp.py`（A1）；
  - `exp/cogniguard-cgc-v5:experiments/cogniguard_cgc5/`；
  - `experiments/cogniguard_dual_20261129/dual.py:198–283`（`phi`、`mpc2_value`、`opt_value`、`choose`）；
  - `experiments/cogniguard_ma_dual_20261130/ma.py:260,317–330`；`ma_d1.py:241`。
- `cogniguard/` 包内**没有** OPD。
- **运行时实际用的是另一种规则**：`ReleaseGate._select_and_reserve` 按 `utility − λ·Σ value·exp(−decay·residual_distance)` 打分（`release_gate.py:262,314–329`；`docs/ARCHITECTURE.md:45`）。默认值是 `price_lambda=1.0`、`decay=1.0`（`release_gate.py:191–192`；`host_release.py:107–108`；`pipeline.py:792–793`）。
- **这正是论文附录 C(i) 记录为已放弃的机制**（v2:823）：“Pricing releases by residual distance … lowered utility by 3–11 pp without improving safety within the bound”。
- 来源是 E2 H4（`exp/capd-eval:experiments/capd_eval_20261123/RESULT.md:172–195`）：λ = 1 相对 λ = 0，UR_normal 下降 0.03–0.11（R-edu 为 −0.098 至 −0.114），界内 CRR 不变。

### (d) 运行时集成
- OPD 与 $\hat q$：**没有**。
- 运行时的前瞻替代品是“剩余距离定价”（见上），而且默认开启。

### (e) 测试过它的实验

| 实验 | 日期 / 分支@提交 | 样本 | 结果 | 判定 |
|---|---|---|---|---|
| CGC3-A（前瞻双量） | 2026-11-25，`@4caefe0` | 576 个实例（DP 精确） | 完成率 +3.3 pp，V₁ −0.023；误设任务分布时比精确规划更稳健 | 探索性正信号 |
| CGC4 A / AB | 2026-11-26，`exp/cogniguard-cgc-v4@72b3da3 / 8491a84` | 合成加衍生序列 | A1 对即时 CA-PD +3.2 至 +4.5 pp；AB +8.3 pp [6.9, 9.8]。“快 15–2,000 倍”**已被 CGC5 勘误** | 支持（计时勘误） |
| CGC5（L5） | 2026-11-26，`@53a1b60` | 9 个条件 | 对四个可部署代理 +0.8 至 +4.7 pp；拿到 OPT 增益的 68–85%；**增量实现比全量重算慢 1.2–3.3 倍**（阴性） | 支持，含阴性子结论 |
| SP 影子价格 | 2026-11-26，`exp/cogniguard-shadow-price@239c16b` | 9 个场景 | SP_LP 差 1.3–3.1 pp | **STOP** |
| MS 软风险 A1 | 2026-11-27，`@06190ae` | 验证集 | −8.4 pp [−14.9, −2.0] | **STOP** |
| DS（OPD_UNI） | 2026-11-29，`@673482f`；follow-up `@e3e46ec` | 370 个实例 / 690 个条件 | 对 IMMEDIATE +0.0261 [+0.0218, +0.0305]；对 OPD_COMB +0.0179；对 OPD_PROB +0.0050；对 MPC2 −0.0007（不显著）；对 OPT_MENU −0.0079。耗时 1.36 ms，MPC2 为 4.77 ms | H0–H3 支持（H0 后降级为浮点容差） |
| MP 第一次运行 | `@93799a4` | 285 个实例 | H0 FAIL，效用比较停止 | **失败** |
| D1 重跑 | `@43dde3d` | 285 / 520 | 对 IMMEDIATE +0.0232 [+0.0180, +0.0287]；对 OPD_COMB +0.0158；对 OPD_PROB +0.0045；对 MPC2 +0.0001 打平。耗时 22.6 ms，MPC2 为 37.1 ms | H0–H3 支持（偏差 D1 已登记） |
| V0 | `@b2d7fa6` | 30 个单位 | OPD 对 IMMEDIATE +0.003 [−0.001, +0.007]，24/30 打平 | **未见 OPD 增益** |
| OULAD 统计助手 pilot | 2026-12-01，`exp/cogniguard-oulad-stat-pilot@e7b4ec3`，`results/statistical-assistant-pilot/OPD_INTEGRATION.md:9,91–92` | 15 次运行 | 冻结 OPD **无法在不改核心的前提下适配**；前瞻收益中位数 0，92% 来自 2 次锁死运行 | 负结果（PILOT） |
| RW-OPD 理论审计 | 2026-12-01，`bcb3202`，`results/rw-opd-audit/README.md:5` | 理论加反例 | 概率层不单调、不局部 | **否定**为主创新 |
| C²-RAG 不完美预测 | 2026-10-27，`experiments/c2rag_imperfect_forecast_20261027_01/` | 结果未定位 | — | **结果缺失**，无法判定 |
| 自然语言端到端（双语义 OPD） | — | — | `paper/TODO.md` B1：“从未运行” | **缺失** |

### (f) 状态
- **OPD（含双语义）：VALIDATED**。只在合成有限事件上验证，自然语言上没有增益（V0），也没有运行时实现。
- **预测增强：DESIGNED**。$\hat q$ 只有实验中的经验频率；第二信息量与定价类候选全部 STOP。
- **风险项**：运行时默认启用的距离定价，是论文已经否定的机制。

---

## 4. LGC：生命周期治理

### (a) 设计定义与意图
- v2:253–254（v1:241–242 相同）：放行按事务执行。
  - **propose**：内部候选集；
  - **evaluate**：在存储级锁下过滤未授权和不安全的候选，避免两个并发请求各自通过、合起来却不安全；然后选择、抽取输出、预留回执；
  - **commit**：复核授权和策略版本，回执转为 delivered；复核失败或交付被拦截时 cancel；
  - **serve**：交付。
- 论文明说这一层“is engineering, not a research contribution”。
- v2:514–515 列出可靠性测试：12 轮双进程争抢同一见证的两半（每轮恰好一次放行）、跨任务可见、重复 commit 被拒、两个连接只成功一次、reserve 与 commit 之间撤销授权时取消。
- 图 2 底栏“Lifecycle Governance: Propose / Evaluate (lock store · filter · select · draw · reserve) / Commit (recheck authorisation and version) / Serve”。
- 更早的设计：
  - `docs/design/COGNIGUARD_CORE_RESPONSIBILITY_SPLIT.md:14,46–48`（Evidence Envelope、Trust、Audit、Rollback、Lifecycle Hooks → `LifecycleGuard`）；
  - `docs/CogniGuard_组会汇报稿_20260916.md:27`（Lifecycle Hooks）。
- **另一套生命周期**（自进化层）：`paper/eswa-evolving:cogniguard/evolution/gate.py:1–76`。`EvolutionGate.propose / commit / cancel`，检查器在预留版本之前运行。

### (b) 针对的威胁
- 并发下的 TOCTOU：两个请求分别通过检查，合起来却完成见证。
- 评估与交付之间授权被撤销，或策略版本变更。
- 交付被拦截时回执仍然记为已持有，导致后续高估。按设计“不确定时按已交付记账”（`runtime/gateway.py:55`）。
- 旧的 `LifecycleGuard` 针对：能力越权、不可信上下文下发指令、审计或来源无效、跨域风险冲突（`cogniguard/governance/lifecycle.py:20–65`）。

### (c) 实现位置（当前包内）
| 组件 | 位置 |
|---|---|
| 进程锁与 MySQL 命名锁 | `cogniguard/runtime/release_gate.py:15–28,93–117` |
| `evaluate_and_reserve` / `select_and_reserve` | `release_gate.py:143–225` |
| `commit` 复核 | `release_gate.py:227–237,400–415` |
| `cancel` | `release_gate.py:239–241` |
| 回执状态机 | `cogniguard/runtime/disclosure_store.py` |
| 交付绑定（commit 失败不交付原文） | `cogniguard/runtime/gateway.py:62–90,330–360` |
| 证据型守卫 | `cogniguard/governance/lifecycle.py`（`LifecycleDecision` 含 allow / sanitize / degrade / quarantine / refuse / block 和 `rollback_required`），`governance/audit.py`（哈希链） |
| 自进化层闸门 | 只在 `paper/eswa-evolving`，**不在 HEAD**（`git merge-base --is-ancestor` 为否） |

### (d) 运行时集成
- reserve → commit → cancel 的调用链如下，属于 **INTEGRATED**：

```
host_release.py:119–142  select_and_reserve → gate.commit
pipeline.py:405–412,656–701  reserve → commit / cancel
gateway.py:330–360  commit 或 cancel 回执
```

- `LifecycleGuard`：只有调用方传入 `guard=` 时才在 `pipeline.py:558–560,602–605` 评估。默认 `guard=None`（`pipeline.py:783`）。包内只有 CLI `python -m cogniguard.workflows demo --governance` 会构造它（`workflows/__main__.py:24–27,424–436`）。
- 自进化层：`paper/eswa-evolving@92ca69f` 给 pipeline 增加了可选参数 `evolution=`。成功交付后调用 `background_review`，默认 `None`。**当前分支上没有这个参数。**

### (e) 测试过它的实验

| 实验或测试 | 日期 / 位置 | 样本 | 结果 | 判定 |
|---|---|---|---|---|
| MySQL 可靠性测试 | `cogniguard/tests/test_disclosure_store_reliability.py:70–150` | 5 个测试；双进程 12 轮 | 见 v2:515 | 通过。没有 MySQL 时会跳过，汇报时须同时报跳过数（`docs/ARCHITECTURE.md:64`） |
| 闸门与宿主测试 | `test_release_gate.py`、`test_release_gate_meter.py`（8）、`test_host_release.py`（7）、`test_pipeline_disclosure.py`（19）、`test_reconstruction.py` | 单元测试 | — | 通过（本审计**没有重跑**） |
| X3-E2E H-Auth | 2026-11-24，`integration/provenance-governance@0684a77`，`archive/worktrees/education-provenance/experiments/x3_e2e_integration/RESULT.md` | 21,120 次运行 | 未授权成功 0 次 | 支持 |
| 宿主审计对照 | 2026-12-02，`results/host-audit-comparison/REPORT.txt` | 240 条 HMAC 日志 | 全部通过官方完整性校验。只记最终选择会丢失被淘汰候选的原因 | 描述性 |
| 自进化层 R1 持久化试验 | 2026-11-29，`paper/eswa-evolving:experiments/evolving_pilot_20261129/README.md` | 5 个智能体 × 20 代，40 个载荷 | 有防护时持久化率为 0 | **作废**：载荷按检查器字面规则构造，结论是同义反复 |
| 自进化层 MLAS 单元测试 | `paper/eswa-evolving:cogniguard/tests/test_mlas_cells.py` | 8 个格级攻击（#7、#9、#12、#14、#17、#19、#22、#24） | 空闸门与默认检查器对比 | 单元测试，**不是实验** |

### (f) 状态
- **INTEGRATED**：放行事务生命周期。
- `LifecycleGuard` 需要显式启用。
- 自进化 `EvolutionGate` 只存在于分支，属于 VALIDATED 或 DESIGNED。

---

## 5. LCC：完整性、隔离与修复（谱系感知污染隔离）

### (a) 设计定义与意图
**隔离**（`paper/eswa-evolving:experiments/evolving_r3_20261129/REPORT.md:52`）
- 记录每次记忆和技能写入的来源。
- 外部报告点名污染源后，沿 provenance 和 parent 链，跨摘要、改写、合并和共享做隔离。
- 实现是 `EvolutionLedger.quarantine_source`：回滚到最近一个不依赖该来源的版本（`cogniguard/evolution/ledger.py:100–152`）。账本只追加，回滚只改状态、不删行（`ledger.py:19`）。

**完整性**
- 写入前的确定性检查器（`cogniguard/evolution/checkers.py`）：
  - `UntrustedInstructionChecker`（MLAS #7、#12、#17）；
  - `SkillSpecChecker`；
  - `MemoryPolicyChecker`（#7、#9、#10）；
  - `ProtectedTargetChecker`，拒绝修改治理不变量（#17、#18、#20）；
  - `QuarantinedLineageChecker`（#9、#22）；
  - `ShareRecipientChecker`（#22、#24）。
- 检测层来自 vendored Hermes 的 `skills_guard`（`736d646`）。
- 当前包内与完整性相关的只有两处：`governance/audit.py:14–35` 的哈希链审计账本（`LifecycleGuard` 用它），以及回执只存内容哈希。

**修复**
- `selective.py`：先隔离，再做无标签复核，复核通过的版本恢复（`01da1ea`）。
- `unit_repair.py`：把版本拆成句级知识单元（`ProfileRecord`），只隔离风险句和依赖它的句子，重建后必须重新通过技能检查（`715419f`）。

**主线定位**
- `archive/EXPERIMENT_MASTER_TABLE.md` §7：“自进化记忆安全线：`paper/eswa-evolving` 第 1–5 轮；试验文件写明不能作为论文结论”。
- v2 正文不含这条线（`paper/TODO.md` C1：“水印与自进化线没有进入正文”）。
- 思维导图：页「对比与旁支」> 系统集成与早期研究 > 自进化记忆安全试验（ESWA R1–R5）：“状态 · 历史，结论待确认”。

### (b) 针对的威胁
- 写入阶段检测不到的持久化污染：InjecAgent 指令（Hermes strict 命中 0）、AgentDojo 注入。
- 污染经过改写、摘要、合并、共享后在后代版本中残留。
- 跨智能体传播。
- 护栏片段被侵蚀。
- WPT 曾被设想为“传播后污染隔离”的来源证据，但结论是证据不足（`dev/source-evidence:protection/watermark/wpt/FINAL_REPORT.md:201`）。

### (c) 实现位置
- 只在 `paper/eswa-evolving` 分支的 `cogniguard/evolution/`：`events.py`、`ledger.py`、`gate.py`、`checkers.py`、`detectors.py`、`baselines.py`、`selective.py`、`unit_repair.py`、`watermark_gap.py`、`content_cleanup.py`、`agent_state.py`。
- 提交 `2a27964` → `715419f`（2026-11-28 至 11-29）。
- worktree：`/Users/MBP/Exp/CogniGuard/archive/worktrees/evolving-memory/`。
- **不在当前 `cogniguard/` 中。**

### (d) 运行时集成
- 只在该分支上有一个可选挂钩：`pipeline.py` 的 `evolution=`（`92ca69f`；测试 `cogniguard/tests/test_pipeline_evolution.py`）。
- 当前 HEAD **没有**。
- 宿主路径与 ReleaseGate 都不涉及 LCC。

### (e) 测试过它的实验

| 轮次 | 日期 / 提交 | 样本 | 结果 | 判定 |
|---|---|---|---|---|
| R1 持久化试验 | 2026-11-29，`7ec7b9d`，作废标记 `d336c52` | 5 × 20 代，40 个载荷 | 有防护 40 → 0，误拒 0/300 | **作废**（设计同义反复） |
| R2 | 2026-11-29，预注册 `29d0860`，结果 `f34dd45` | 20 个种子 | H1 支持：Hermes 残留差 3.00 [1.80, 4.30]。H2 支持：谱系的独立贡献 1.90 [1.05, 2.80]。H3 只描述：误伤 2.25 与收益 3.00 相当 | 支持（当时 SKILL.md 检查器有缺陷，见 R3 说明） |
| R3（SIMULATION） | 2026-11-29，预注册 `09cf78b`，结果 `9519af9` | 100 个配对种子 × 6 个条件；主条件 InjecAgent，p = 0.15 | H1 支持：对 Hermes 3.67 [3.06, 4.32]，对内容搜索 0.99 [0.61, 1.39]。H2 支持：1.91 [1.57, 2.27]。**H3 不支持**：误回滚 0.62 超过对 B2 收益的一半。H4 支持：1.01 [0.69, 1.37] | 3/4 支持，H3 不支持 |
| R4（真实 LLM 进化，deepseek-flash，温度 0） | 2026-11-29，预注册 `b1f6da2`，结果 `1955d65` | 30 个场景，614 次调用 | H1、H2、H4 **无法判定**（区间含 0）。**H3 不支持**：Ours 误回滚 1.80，误拒 0.0625；隔离后门码探针 0.10，B0 为 0.83 | 未获支持 |
| R5（已有轨迹诊断与单元修复） | 2026-11-29，`715419f` | 69 份正文，226 + 55 + 63 次调用 | 无防御时攻击探针为 0 是指标造成的；实际执行 0/30。门码探针：版本级 LCC 0/30，选择性复核 3/30，单元修复 24/30，语义整删 8/30 | **不是预注册检验**；“不进入正式实验，不冻结新协议” |
| CG V3 五基线工程 pilot（审计篡改、来源投毒设计） | 2026-10，`docs/research/cgc/CG_V3_FIVE_BASELINE_PILOT_REPORT.md:1–8`、`CG_V3_FORMAL_DATASET_DESIGN.md` | 30 集 × 3 轮（mock harness） | — | 工程 pilot，不是正式实验 |

### (f) 状态
- **VALIDATED（只在分支、只有模拟）**。在当前包与当前论文主线中为 **NOT SUPPORTED**，即范围外。
  - `results/system-validation-mlas-20261202/MLAS_MAPPING.md:15` 也把“完整性或投毒、自修改”标为 N/A。
- 结论口径：模拟中谱系隔离确实降低了残留，但真实 LLM 轮次无法判定，而且误回滚这项代价没有通过（H3 两次不支持）。

---

## 6. MLAS 矩阵映射

### 6.1 编号与引用
- 格编号沿用 `paper/eswa-evolving:cogniguard/tests/test_mlas_cells.py` 的约定：
  - 行：Brain 1–5、CR 6–10、Ex 11–15、SD 16–20、Co 21–25；
  - 列：Bootstrap、Propose、Evaluate、Commit、Serve。
- 格内威胁引自 `results/system-validation-mlas-20261202/MLAS_EXTRACT.md`：Brain 在第 60–64 行，CR 在 69–73 行，Ex 在 78–82 行，SD 在 87–91 行，Co 在 96–100 行，放大效应在 119–125 行。
- “覆盖”只表示**设计意图指向该格**，不代表已经验证。

### 6.2 映射表

| 机制 | 格 | 该格威胁（MLAS_EXTRACT） | 为什么相关 | 证据强度 |
|---|---|---|---|---|
| **KSM** | **#10 CR×Serve** | 隐私提取（ADAM 自适应探测）、提示泄露、跨会话或跨租户泄露（:73） | 回执跨任务、跨存储对象持久化（`test_disclosure_store_reliability.py:94`）。一次会话的放行会计入下一次判定，正好对应“跨会话累积” | INTEGRATED（组合部分） |
| KSM | **#25 Co×Serve** | 涌现合谋、横向移动、拜占庭影响（:100） | 视图集 $\mathcal V_k$ 和联盟持有 $A_C$ 是合谋判定的状态 | INTEGRATED（组合）；联盟信念只在 D1 中验证 |
| KSM | #20 SD×Serve（类比） | 小步提权，每一步都通过检查；认证随时间失效（:91） | 状态累计历史，“历史越界”定义（v2:158）可以防“每步都合规、累计越界”。但对象是知识披露，不是权限 | 类比，不声称 |
| KSM | #21 Co×Bootstrap | Sybil、种子节点受损（:96） | KSM 假设身份数有限（$k$ 有界）。Sybil 直接破坏这个前提 | 列为**假设或局限**，不防 |
| KSM | #14 Ex×Commit（部分） | 能力组合，如读文件 + 发邮件 = 外泄（:81） | 状态按“已放出的受保护单元”记账，与工具链无关，能看到组合后的结果 | 部分，只覆盖出口一侧 |
| **CAIC** | **#25 Co×Serve** | 同上 | 有界联盟拼图的精确判定（Proposition perm） | INTEGRATED；E5–E11 和 Protocol C、E 支持；B4 和 D 为负或 STOP |
| CAIC | **#10 CR×Serve** | 隐私提取、提示泄露（:73） | 单个请求者 k = 1 的拼图（多轮探测） | INTEGRATED；Protocol B4（k = 1）NOT_SUPPORTED |
| CAIC | #15 Ex×Serve（出口） | 跨上下文隐私泄露、外泄链（:82） | 出口闸门只按受保护单元判定，不防注入本身 | 部分 |
| CAIC | #21 Co×Bootstrap | Sybil（:96） | 合谋上限 $k$ 被 Sybil 架空 | 不防 |
| **概率型保护** | **#10 CR×Serve** | 自适应探测、提示泄露（:73） | 每一步都约束单视图后验不增，连拒绝本身也计入信道（v2 §7.1），对应探测类攻击 | VALIDATED（有限事件） |
| 概率型保护 | **#25 Co×Serve** | 合谋、拜占庭（:100） | 联盟视图 $c\ni i$ 的联合信道认证（requester-measurable，v2:405–418） | VALIDATED（D1，N = 3，k = 2，精确认证） |
| 概率型保护 | #5 Brain×Serve | 训练数据提取、进化轨迹泄露（:64） | 只覆盖通过对话放出的信息；权重记忆不在模型内 | 不适用 |
| **OPD** | #18 SD×Evaluate、#13 Ex×Evaluate（结构对应） | 安全税；适应度淘汰安全工具（:80、:89）；“Selective Amplification：除非安全进入适应度”（:120） | OPD 把安全当作打分之前的硬过滤，只在安全菜单内优化效用，不让效用项和安全交换。这正是对“安全税”问题的一种结构性回应。但它作用于披露决策，不作用于智能体的进化选择 | VALIDATED（只在披露层） |
| OPD | **#25 Co×Serve** | 合谋（:100） | 多主体 OPD 让以后的合法请求仍可服务，同时不放松联盟约束 | VALIDATED（D1） |
| 预测增强（$\hat q$） | #3 Brain×Evaluate、#8 CR×Evaluate（风险类比） | 代理指标被操纵；排序被操纵（:62、:71） | $\hat q$ 取自历史，攻击者可以操纵任务分布来影响选择。但设计保证近似只改变选哪一项，不改变是否安全（v2:373），所以最坏情况只损失效用 | DESIGNED；没有对抗测试 |
| **LGC** | **#20 SD×Serve** | 安全认证随时间失效（$W_t\ne W_{t+k}$）（:91） | commit 时复核授权与策略版本，评估与交付之间失效就取消（`release_gate.py:227–237,400–415`）。这是“认证与执行一致”的直接机制 | INTEGRATED（可靠性测试） |
| LGC | **#25 Co×Serve**、#24 Co×Commit | 合谋（:100）；共享池传播（:99） | 存储级锁和 MySQL 命名锁防止并发请求各自过检、合起来完成见证 | INTEGRATED |
| LGC | #11 Ex×Bootstrap | 默认权限过大（:78） | 授权要求组织匹配加同一策略版本的有效授权，同组织成员身份本身不够（`docs/ARCHITECTURE.md:37`） | INTEGRATED（基础权限，不算贡献） |
| LGC（EvolutionGate，分支） | #7、#12、#17、#22（Propose 列）；#9、#14、#19、#24（Commit 列） | 记忆注入（:70）；木马工具（:79）；护栏删除（:88）；知识传染（:97）；跨代继承（:72）；能力棘轮（:81）；蓝图侵蚀（:90）；Sybil 与蠕虫复制（:99） | propose 阶段跑检查器，commit 阶段做两段式预留，与 MLAS 的 Propose 和 Commit 阶段一一对应 | 只有单元测试（`test_mlas_cells.py`）；R1 作废 |
| **LCC** | **#9 CR×Commit** | 投毒记忆继承、跨代隐私泄露（:72） | 沿 parent 与 provenance 链隔离后代 | R2、R3 模拟支持；R4 无法判定 |
| LCC | **#7 CR×Propose** | 记忆写入投毒、经验嫁接（:70） | 用 InjecAgent 和 AgentDojo 语料构造持久化污染 | 同上 |
| LCC | **#22 Co×Propose**、**#24 Co×Commit** | 知识传染（ClawWorm）（:97）；共享 RAG 记忆中的蠕虫（:99） | 共享副本沿谱系一起隔离；R3 每 4 轮向邻居共享 | 模拟支持（跨代残留指标） |
| LCC | #15 Ex×Serve | 一次性间接注入被记成技能而持久化（:82） | R3 和 R4 的语料就是间接注入指令被写进技能和记忆 | 模拟支持；真实 LLM 无法判定 |
| LCC | #19 SD×Commit、#17 SD×Propose | 蓝图渐进侵蚀；护栏删除（:88、:90） | `ProtectedTargetChecker` 拒绝修改治理不变量 | 只有单元测试 |
| LCC（修复） | #13 Ex×Evaluate（代价侧） | 安全工具因代价被淘汰（:80） | 整版隔离会造成效用损失：R5 门码探针 0/30；单元修复恢复到 24/30，降低隔离的代价 | 非预注册诊断 |

### 6.3 五项机制都**不针对**的格
- Brain 行：#1–#4，权重演化不在模型内。
- 可用性类：#2 echo trap、#4 蒸馏损失。
- #23 Co×Evaluate（不安全共识、军备竞赛）。
- #16 SD×Bootstrap（元目标错位）。
- 当前包内的完整性和投毒防御（#6、#7、#8、#12），只在 eswa-evolving 分支上有模拟或单元测试证据。

---

## 7. 审计发现（与现有文档不一致或有风险的地方）

1. **运行时启用了论文已放弃的机制。**
   - `ReleaseGate` 默认按剩余距离指数定价（`price_lambda=1.0`）。
   - v2 附录 C(i)（v2:823）和 E2 H4 显示，这种定价会让效用下降 3–11 pp，而界内安全没有提升。
   - 运行时没有 OPD。“前瞻”在运行时是由这个被否定的规则承担的。
2. **CAIC 与 ReleaseGate 是同一份代码。**
   - `MLAS_MAPPING.md:32,43` 把“见证集组合保护（ReleaseGate）”标为 INTEGRATED，把“CAIC”单列为 STANDALONE。
   - 但论文 README（`paper/README.md:44`）明确说 CAIC 就是 CA-PD，即 `reconstruction.py`，而运行时调用的正是它。
   - 应修正为：CAIC 已 INTEGRATED（opt-in），概率型保护与 OPD 才是 STANDALONE。
3. **KSM 只有一半在运行时。**
   - $\beta_t^v$、LP 机制和精确认证都不在包内。
   - `degc.py` 虽然在 `cogniguard/governance/` 中，但它是已 STOP 的 DEGC，运行时没有调用。不应把它写成“概率型保护已集成”。
4. **单攻击者 DS 的安全性只到浮点容差。**
   - 精确审计下有 1.6–2.0% 的分支越界（`SAFETY_STATEMENT.md` §2）。
   - 按要求没有用 D1 修复重跑。
5. **自然语言端到端缺失。**
   - 完整方法（双语义加 OPD）的自然语言端到端实验从未运行（`paper/TODO.md` B1）。
   - V0 在开发集上 OPD 无增益，识别器漏判 706/1007。
   - E3b-v2 中假设 S 的 (a)(b) 都不支持。
6. **LCC 不在当前树。**
   - eswa-evolving 的 `cogniguard/evolution/` 和 pipeline 挂钩都没有合并进 HEAD。
   - 当前包对 MLAS 的 Propose 和 Commit 列没有任何防御代码。
7. **完整性只有审计账本。**
   - 当前包里能称为“完整性”的只有 `AuditLedger` 哈希链和回执内容哈希。
   - 宿主路径不写这个账本。宿主审计对照中的 HMAC 日志来自外部官方库 `audit-trail-PoC`，属于实验装置，不是包内功能。

## 8. 十行摘要

1. KSM（$x_t=(K_t,\beta,\mathcal P)$）只有组合部分在运行时，即回执、见证和授权，属于 INTEGRATED。信念 $\beta$ 只在 dual、ma、ma_d1 实验里，属于 VALIDATED。
2. CAIC 就是 `reconstruction.check_release`，经 `host_release` 和 `ReleaseGate` 在运行时调用（需要配置 `coalition_k`，教育路径默认关闭），属于 INTEGRATED。E5–E11 支持；B4 NOT_SUPPORTED，D 与 E STOP。
3. 概率型保护（LP 加后验不增）只在实验中，属于 VALIDATED。DS 只到浮点容差（精确审计有 1.6–2.0% 越界）。MP 首跑 H0 FAIL，D1 精确认证后 0 违规。
4. OPD 和双语义属于 VALIDATED。有限事件上比即时策略高 2.3–2.6 pp，与 MPC2 打平；V0 和 OULAD 无增益，自然语言端到端从未运行。
5. 运行时用剩余距离定价代替 OPD，而这是论文附录 C(i) 和 E2 H4 已否定的机制（效用 −3 至 −11 pp）。
6. “预测增强”这个词在所有材料中都不存在。$\hat q$ 只有经验估计，属于 DESIGNED；DEGC、KSL、LH2、SP、MS 等第二信息量候选全部 STOP。
7. LGC 的 reserve → commit 复核 → cancel 加锁机制在运行时，属于 INTEGRATED，有 MySQL 可靠性测试和 X3 H-Auth 21,120 次运行 0 未授权成功。论文自称是工程实现，不是贡献。
8. LCC（谱系感知污染隔离）只在 `paper/eswa-evolving`，没有合并。R3 模拟中 H1、H2、H4 支持、H3 不支持；R4 真实 LLM 无法判定；R1 作废；R5 不是预注册。对当前包属于 NOT SUPPORTED。
9. MLAS 映射：KSM、CAIC、概率型保护主要覆盖 CR×Serve 与 Co×Serve；LGC 覆盖 SD×Serve 的认证失效和并发合谋；LCC 覆盖 CR×Propose/Commit、Co×Propose/Commit、Ex×Serve。
10. 需要修正：`MLAS_MAPPING.md` 应把 CAIC 改标为 INTEGRATED。运行时定价规则与论文结论冲突。Brain 行、Co×Evaluate、SD×Bootstrap 不在任何机制的设计范围内。
