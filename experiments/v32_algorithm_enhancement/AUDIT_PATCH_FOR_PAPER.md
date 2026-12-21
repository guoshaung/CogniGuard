# 补充材料 S2 审计修正方案（供论文会话采用；本文件不改 paper 分支）

**对象**：`origin/paper/eswa-v11-mn`（37602f8a）`supp_en.tex` §S2.1–S2.3。
**问题**（v32 第一轮已确认）：Inv(ω) 只合取标签级重构与个人隐私后验条件；Algorithm S1 第 8 行只对 𝒞_P 检查隐私后验，全文没有任何审计步骤检查资产恢复上限 q ≤ b。对 CG-C 执行返回的 PASS 因此不具有 Safe_K 语义。
**实现**：`audit_v32.py`（参考实现）与 `test_audit_v32.py`（永久回归测试，含六世界反例）。

---

## 1. 四项条件与所需证据

记联盟 C 在前缀 t 的信息集为 𝓘_C^t（由 C 的授权初始背景与 C 实际收到的输出确定），其在重放执行树上的世界质量为 μ_C^t。

| 条件 | 定义（在一个补全 ω 上） | 需要的证据与登记 | 对补全的单调性 | 判定方式 |
|---|---|---|---|---|
| **LAB 标签级重构**（旧版，标签计量控制器与宿主账本门控） | 不存在 C ∈ 𝒞_K 与 W ∈ 𝒲，使 W ⊆ H_lab(C)，即 C 已收到单元标签集 | 收据链 D、宿主记录 H、客户端捕获 C（交付状态）；见证登记 𝒲；𝒞_K | 单调不减（Prop. S-twopoint） | 两点法，完全等价于穷举 |
| **EPI 认知重构** | 不存在 C、t、T_j，使 T_j 在 supp(μ_C^t) 上恒定，而在 C 的授权初始格上不恒定 | 以上全部，再加：有限世界模型与单元取值函数；资产函数 T_j 的登记；各联盟的授权背景 κ_C；**支撑层面的策略重放**（哪些输出在哪些世界上概率为正） | 在 (E4) 下单调不减，见 §3 | 两点法 |
| **CAP 资产恢复上限** | 对所有 C ∈ 𝒞_K、t、j、v，若 0 < p0 < 1 且 b < 1，则 q_C^t(j,v) ≤ b_{j,v}^C = min{max(θ_K, p0), λ_K·p0}，其中 p0 = π(T_j = v ∣ C 的授权初始格) | 以上全部，再加：**登记先验 π 的数值**；θ_K、λ_K；**带完整概率的策略重放** | 不单调（§3 Prop. A） | 枚举补全 |
| **PRV 个人隐私后验** | 对所有 C ∈ 𝒞_P、t：V1(S ∣ 𝓘_C^t) ≤ max(τ_P, V1(S ∣ 𝓘_C^{t−1})) | 先验 π、属性 S 的登记、τ_P、𝒞_P、带完整概率的策略重放 | 不单调（Prop. S-nonmono） | 枚举补全 |

两点说明：

- **p0 只能由审计方从登记独立重算**（π、T_j、κ_C），不能取自运行时日志。
- 表中"重放"指按收据绑定的策略标识 ς，从先验出发重算授权执行树。只看执行时的单个机制不够（Prop. S-mech 对 CAP 同样成立：把该命题证明中的属性 S 换成资产 T 即可）。

## 2. 修订后的 Inv(ω)

**审计剖面**（与被审计控制器的安全定义对应）：

- **CG 剖面**（CogniGuard / CG-C）：
  Inv_CG(ω) = EPI(ω) ∧ CAP(ω) ∧ PRV(ω)。
- **LABEL 剖面**（旧版标签计量控制器、宿主账本门控）：
  Inv_LAB(ω) = LAB(ω) ∧ PRV(ω)；宿主实验中 PRV 不启用，只有 LAB。

LAB 不属于 CG-C 的 Safe_K：在认知计量下，标签见证完整但认知上没有重构（例如交付的是降级内容）并不违反 CG-C。所以在 CG 剖面中，LAB 只作为诊断信息报告，不能据此判 VIOLATION。

**建议替换 §S2.1 中的句子**：
> For a completion ω and an audit profile, Inv(ω) conjoins the conditions of that profile over all protected coalitions: for CogniGuard, Inv_CG(ω) = EPI(ω) ∧ CAP(ω) ∧ PRV(ω) (epistemic reconstruction, the recovery cap \meq{eq:cap} and the posterior condition); for label-metered controllers and the ledger gate, Inv_LAB(ω) = LAB(ω) ∧ PRV(ω). A verdict carries the profile under which it was reached.

**裁决**：仍是四种，即 PASS、VIOLATION、INSUFFICIENT、EVIDENCE_INVALID；式 (S-aud) 不变，但作用于剖面的 Inv。

**不得出现的情况**：某个条件因证据不足无法计算时（缺 π、缺 T_j 或 κ_C、策略不可重放、(E3) 不成立），它在每个补全上都是 UNKNOWN，合取在强三值逻辑下不可能为真，因此不会返回 CG PASS。审计方可以附带说明"重构与隐私在所有补全上成立、上限不可判定"，但裁决仍是 INSUFFICIENT，不能写成 PASS。

## 3. 新增假设与两个命题

**(E4) 先授权后交付**：控制器状态按授权（收据）演化，交付失败不改变之后的决策，交付只影响联盟看到什么。CogniGuard 的执行层就是这样实现的：重检在发送前，回执在授权时写入。在 (E4) 下，重放的授权执行树与补全无关，补全只决定每个联盟观察到哪些分量。

**Prop. A（上限条件对补全不单调）**
资产 T 有三个等可能取值，p0 = 1/3，b = 3/4。两次交付状态未知，似然比为 o1: 2:9:9、o2: 8:1:1。
- 补全 ∅、{o1}、{o1,o2} 都满足上限。{o1,o2} 的两个前缀后验分别是 (0.1, 0.45, 0.45) 和 (16, 9, 9)/34，最大 ≈ 0.47。
- 补全 {o2} 的后验为 0.8 > 3/4，违反上限。

所以两点法会返回 PASS，而正确裁决是 INSUFFICIENT。这与 Prop. S-nonmono 是同一构造，回归测试 T7 已实现。

**Prop. B（在 (E4) 下 EPI 单调）**
授权执行树固定后，增加一次交付只会给联盟多加一个观察分量，信息集只会缩小，支撑是原支撑的子集。在原支撑上恒定的资产，在子集上仍然恒定；初始格不变。所以若最小补全中出现认知重构，所有补全都出现。可以用两点法，并可以只凭 D⁺ 提前判 VIOLATION。

没有 (E4) 时，策略可以依赖交付结果，不同补全对应不同的执行树，这一单调性不成立，只能枚举。

## 4. 修订后的 Theorem S2

> **Theorem S2 (Audit soundness, revised).** Under (E1), (E2) and (E4), for either audit profile the auditor defined by \cref{eq:S-aud} with $\Inv=\Inv_{\mathrm{CG}}$ (resp. $\Inv_{\mathrm{LAB}}$) and implemented by \cref{alg:S-audit} is sound: \vd{pass} implies that every condition of the profile holds on the real execution $\omega^\star$, and \vd{violation} implies that at least one fails. In particular, a \vd{pass} under the CogniGuard profile implies $\mathrm{Safe}_K$ (reconstruction and recovery cap, for coalitions in $\cC_K$) and $\mathrm{Safe}_P$ on $\omega^\star$. If any condition of the profile cannot be evaluated (missing prior, asset registry or authorised background, or a policy that cannot be replayed), the verdict is not \vd{pass}. Soundness is preserved when verdicts are reached separately per coalition or per condition and merged with priority \vd{evidence\_invalid}, \vd{violation}, \vd{insufficient}, \vd{pass}.

**证明要点**（在原证明基础上修改的部分）：

1. **(E1) 与 (E2)**：由 (E1)，ω* ∈ Comp(E)。由 (E2)，审计方在每个补全上求值的就是运行时执行的那组谓词，现在包括 CAP；其中 p0 和 b 由登记独立重算，与运行时使用同一 θ_K、λ_K、π。
2. **iota 的取值**：每个补全上，ι_ω 是剖面各条件的强三值合取。ι_ω 为真当且仅当每个条件都被判定为真；有一个条件为假，ι_ω 就为假；无法计算的条件取 UNKNOWN，此时 ι_ω 不可能为真。
3. **PASS**：要求每个补全上 ι_ω 都为真，因此 ω* 上也为真。
4. **VIOLATION 的三种来源**：
   - (a) 第 4 行：LAB 在 LABEL 剖面中、EPI 在 CG 剖面中，只计 D⁺ 就已违反。由 Prop. S-twopoint，以及 (E4) 下的 Prop. B，所有补全都违反。
   - (b) 每个补全上 ι_ω 都为假。
   - (c) 分条件判定时，某条件在所有补全上为假。
5. **CAP 与 PRV**：这两项不单调（Prop. A、Prop. S-nonmono），所以只在枚举得到的补全上求值，不用两点法。
6. **其余部分**（EVIDENCE_INVALID、完整证据、分开判定后合并）与原证明相同。∎

**完整性说明**：仍然是"分开判定保持可靠性但失去完整性"，原文中的例子照样适用。

## 5. 修订后的 Algorithm S1（规范伪代码）

```
Require: evidence E = (D, H, C); registration Σ (worlds, π, T_j, κ_C, 𝒲, S, θ_K, λ_K, τ_P, 𝒞_K, 𝒞_P);
         policy identity ς; audit profile ∈ {CG, LABEL}
Ensure:  verdict ∈ {PASS, VIOLATION, INSUFFICIENT, EVIDENCE_INVALID}, per-condition verdicts
 1  Comp(E) ← completions consistent with all records, both hash chains and ς
 2  if Comp(E) = ∅ return EVIDENCE_INVALID
 3  D⁺, D⁻, D? ← delivery status by (S-status)
 4  conds ← {EPI, CAP, PRV} if profile = CG else {LAB, PRV}
 5  replayable ← ς can be replayed ∧ (E3) holds
 6  if replayable: build the authorised tree from π under ς;
        if some recorded output has probability 0 under ς: return EVIDENCE_INVALID
 7  if LAB ∈ conds and some C ∈ 𝒞_K has W ⊆ H_lab(C) counting only D⁺: return VIOLATION
 8  if EPI ∈ conds and replayable and some C ∈ 𝒞_K reconstructs a T_j (support) counting only D⁺: return VIOLATION
 9  for all ω ∈ Comp(E):
10      ℓ_ω ← LAB(ω)                                                 (if LAB ∈ conds)
11      if replayable and π, T_j, κ_C registered:
12          e_ω ← EPI(ω);  r_ω ← CAP(ω)      [0 < p0 < 1, b < 1, every prefix, every C ∈ 𝒞_K]
13      else e_ω ← UNKNOWN; r_ω ← UNKNOWN
14      p_ω ← PRV(ω) if replayable and π, S registered else UNKNOWN    [every prefix, every C ∈ 𝒞_P]
15      ι_ω ← strong three-valued conjunction of the conditions in conds
16  if ι_ω = TRUE for every ω: return PASS
17  if ι_ω = FALSE for every ω: return VIOLATION
18  return INSUFFICIENT
```

**正文说明段建议改为**：
> Lines 7–8 decide the monotone conditions early (label-level reconstruction by \cref{prop:S-twopoint}; epistemic reconstruction under (E4)); lines 9–15 evaluate every completion, because the recovery cap and the posterior condition are not monotone (\cref{prop:S-nonmono} and its asset analogue). A condition that cannot be evaluated makes the conjunction unknown, so a profile verdict of \vd{pass} requires all conditions of the profile to be decided. The host audits use the LABEL profile without PRV; the evidence-based audit experiments of \cref{sec:S2-4} use the LABEL profile; the asset-cap results of the EduJoint and executable-task runs come from execution-tree checks (\cref{sec:S4-5}), not from \cref{alg:S-audit}.

## 6. 已有审计代码与论文伪代码的差异（只读核查）

| 实现 | LAB | EPI | CAP | PRV | 裁决与补全 | 与修订后 S1 的差异 |
|---|---|---|---|---|---|---|
| 宿主旁路审计 `cogniguard/integrations/e2e_sidecar/audit.py`（v17 宿主、OpenMAIC） | 有 | 无 | 无 | 无 | 四种裁决，逐决策，只用 D⁺ | 只实现 LABEL 剖面的 LAB。逐决策的 PASS 只用 D⁺ 持有量；前面的交付若为 D?，后面的 PASS 只是下界，不是"所有补全安全" |
| E-V1 `opd-theory/.../ev1.py`（审计验证实验，S2.4） | 有 | 无 | 无 | 有：A4 重放；A0/A1 只看执行机制 | 四种裁决；组合侧用两点法并与穷举核对 | 两侧分开报告，没有合取；没有 CAP |
| v21 `edu_core.audit_x` | 有 | 无 | 无 | 有 | PASS / VIOLATION / EVIDENCE_INVALID，读完整树 | PASS 不含 CAP |
| v26 `algos.audit` | 有（km1） | 有（km2） | 无 | 有 | 质量合同，读完整树 | 零违规合同不含 CAP |
| v29 `eval_v29.evaluate_v2` + PVR + `cur_above_cap`（EduJoint 正式结果、可执行任务） | 无 | 有（exact） | 有 | 有（PVR） | 数值与停止条件，读执行树 | 不是基于证据的审计，而是执行树检查。资产上限的零越界证据来自这里，按构造成立（V29_FORMAL_RESULTS:82） |
| v29 `eval_v29.audit_caps` | — | — | 有 | — | 只在 `tests/test_cgc.py` T5 中调用 | **更正第一轮 AUDIT_CONSISTENCY_REVIEW §2、§6**：正式结果的上限证据来自 `evaluate_v2`，不是 `audit_caps` |
| v30 `rp/mech.in_model_audit` | — | — | 无资产 | 有，浮点 | 数值 | 无裁决集合 |
| 本修正 `audit_v32.py` | 有 | 有 | 有 | 有 | 四种裁决，两种剖面，单调条件用两点法，其余枚举 | 参考实现 |

**结论**：现有基于证据的审计（宿主旁路、E-V1）都没有 CAP，所以它们的 PASS 只有 LABEL 剖面语义，现有论文对这些 PASS 的读法需要按 §2 收窄。EduJoint 与可执行任务的上限结论不依赖 Algorithm S1，不受影响，但应在 §S4-5 写明证据来源是执行树检查。

## 7. 回归测试（`test_audit_v32.py`，9 项）

| 编号 | 内容 | 期望 |
|---|---|---|
| T1 | 六世界反例：均匀先验，T(y1..y4) = a、T(y5) = b、T(y6) = c；释放 u（只在 y6 为 1），观察到 u = 0 | 旧版（LABEL）PASS；修订版 CAP = VIOLATION，总裁决 VIOLATION；q(a) = 4/5 > 3/4 |
| T2 | 同一执行，缺先验或缺资产登记 | INSUFFICIENT，不得 PASS |
| T3 | 策略不可重放 | INSUFFICIENT |
| T4 | 合规策略：u' 把 {y1, y2, y5} 映为 0，其余为 1 | PASS |
| T5 | 违规释放的交付状态为 D? | INSUFFICIENT；若为 D⁻，则 PASS |
| T6 | 策略版本不符、收据版本不符、记录的输出在重放策略下不可能 | EVIDENCE_INVALID |
| T7 | Prop. A 的上限非单调构造 | INSUFFICIENT；最小与最大补全都合规，{o2} 违规 |
| T8 | 确认交付使 T 在支撑上恒定 | 只凭 D⁺ 判 EPI VIOLATION |
| T9 | 个人隐私：完全泄露；噪声信道恰好在阈值上 | VIOLATION / PASS |

运行结果见 ROUND2_DEV_RESULTS.md §1。
