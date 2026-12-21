# 理论修订文本（供论文会话采用；本文件不改 paper 分支）

**范围**：
- Lemma 0（LP 可行集 = 认证集）的完整适用条件；
- 修订后的 Proposition 2（同选项单步弱优势）；
- 四世界例子；
- 等价条件；
- 跨选项的说明。

审计修正另见 AUDIT_PATCH_FOR_PAPER.md（不变）。下面每条都注明代码中的对应位置与开发实例的检查方式。

---

## 1. 逐项核对：定理条件、代码条件、生成器条件

| 条件 | 定理要求 | 代码实际做法（v29 `cgc_algo.py`） | 生成器与实例 |
|---|---|---|---|
| **先验为 1 的取值**（p0 = 1，即在授权初始格中已经确定） | 不施加上限，也不算"新的重构" | `cap_constraints`：p0 ≥ 1 时 `continue`；KM-v2 把初始格中已重构的见证放进 `pre`，κ 行与 k2_ok 都跳过它们 | v25 生成器会剔除"目标由公开信息确定"的实例，但初始格中 p0 = 1 仍可能出现在多接收者视图中，代码按上述方式处理 |
| **先验为 0 的取值** | 与该组无交，不产生约束 | `inter` 为空时 `continue` | 自动满足 |
| **b < 1** | 对每个 0 < p0 < 1 的取值，需要 b(p0) < 1 | CG-C：b = min{max(θ, p0), λ·p0} ≤ max(θ, p0) < 1，**只需 θ < 1，而且 p0 < 1 这一前提必须保留**。CG-A 同理。CG-B 在 λ·p0 ≥ 1 时 b = 1，代码跳过（`cap_ge_1_skipped`），此时 Lemma 0 不成立 | v29 使用 CG-C，θ = 3/4 |
| **当前份额 ≤ b**（归纳不变量） | 每个组的当前后验份额不超过上限 | 超过即抛出 `InvariantError` | 在正式运行与开发运行中都从未触发（`cur_above_cap` = 0） |
| **零概率组** | 不存在 | 组只由正质量节点构成（`km2_groups`、`I.cons`） | — |
| **不可达输出**（在组上的质量为 0） | 没有后验，不施加约束 | LP 行是齐次的，零质量时 0 ≤ 0 自动成立；`cap_ok` 与 `p_ok` 只检查质量为正的输出 | — |
| **(P1) 单原子见证** | 每个 KM-v2 见证都是单一资产取值原子 ('tgt', T, v) | `equiv_preconditions` 逐实例检查 | v25 `gen.build` 只登记目标原子见证（`unit_witnesses=False`，没有规则），所以 v29、v32、v33 的实例全部满足。v33 的多路径资产，在原子层面仍是单原子 |
| **(P2) 规则有效** | Horn 规则在世界模型中成立 | 同上 | 这些实例没有规则 |
| **(P3) 编译族 = 取值集合** | 每个见证的编译族恰为 Y_v | 同上 | 全部满足 |
| **(P5) 不存在 κ < p0 < 1** | 使 κ 行被上限行蕴含 | 同上；CG-C-Lite 不依赖 P5，而是逐行检验蕴含 | κ = 0.999；在开发实例与 v33 实例上全部满足 |
| **多原子见证**（不满足 P1） | 不在定理范围内 | κ 行保留；k2_ok 照常检查 | 若见证是若干取值原子的合取，并且每个原子都受 b < 1 约束，那么合取的后验为 1 意味着每个原子的后验为 1，与上限矛盾，所以结论其实仍成立。但含非资产原子或经规则推出的见证不在此列。论文中只陈述 P1 版本 |
| **执行信道 = 候选信道** | 运行时没有回退或后过滤 | `cfg.fail_rate` 与 `post_filter` 为 None 时成立（代码中有断言） | v29 主臂满足 |

## 2. 修订后的命题（LaTeX 草稿）

> **Lemma 0 (Certified set equals the LP feasible set).** Fix an information set $G$, a request and an output alphabet $\mathcal O$. Assume (P1), (P3), (P5), that $b_{j,v}^C<1$ for every coalition view $C\in\cC_K$, asset $j$ and value $v$ with $0<p_0<1$ (for CogniGuard this holds whenever $\theta_K<1$), and that the executed channel equals the candidate channel. Then for every channel $x$ on $\mathcal O$, the exact certification of \meq{eq:rcheck}, \meq{eq:pcheck} and \meq{eq:k2} holds if and only if $x$ satisfies the privacy and recovery rows of \meq{eq:lp}. Values with $p_0\in\{0,1\}$ in the authorised initial cell impose no constraint: the former do not occur in the cell, the latter are already known and are not new reconstructions. Outputs of probability zero in a group impose no constraint.

> *Proof.* The privacy and recovery rows are the linear forms of \meq{eq:pcheck} and \meq{eq:rcheck}, row by row. Under (P5) every $\kappa$-row is implied by a recovery row of the same group and output, because the compiled family is contained in the value set and $b\le\kappa$. Under (P1) a new reconstruction means that some value with $0<p_0<1$ reaches posterior $1$, which the recovery rows exclude because $b<1$. $\square$

> **Proposition 2 (Single-step dominance within one option).** Under the assumptions of Lemma 0, let the joint LP of every option be solved to exact optimality. At every information set, the immediate utility of CogniGuard is at least that of any method whose executed channel uses the output alphabet of a single option and passes the same certification. This includes sequential or joint filtering of any candidate set, independent optimisation followed by joint certification, the union of independent candidates, and any randomised mixture of candidates **of one option**.

> *Proof.* Such a channel lies in the option's channel set intersected with the certified set, which by Lemma 0 equals the feasible set of that option's joint LP. The joint LP attains the maximum utility over this set. $\square$

> **Remark (scope).**
> - The statement does **not** extend to methods that mix candidates **across options**. When options share the refusal output, mixing can average the refusal posterior below the cap. There are instances in which a cross-option mixture of independently optimised candidates has strictly higher immediate utility than CogniGuard (four worlds, two options: $4/9$ against $5/12$).
> - The proposition concerns one information set. Under immediate selection no ordering of cumulative utility over the horizon follows.

> **Example (four worlds).**
> - **Instance.** Worlds $y_0,\dots,y_3$ with uniform prior; asset $T=(1,1,2,0)$, private attribute $S=(1,0,1,0)$. One option: full release reveals $(0,2,2,1)$, the degraded release reveals $(0,0,0,1)$, utilities $1$, $1/2$, $0$. Caps and privacy threshold are $3/4$.
> - **Separated methods.** Every channel on the optimal face of the knowledge-only LP sends $y_0\to D_0$ with probability $2/3$, $y_1\to D_0$ with probability $0$ and $y_2\to D_0$ with probability $2/9$; the privacy-only face has $y_1$ and $y_2$ interchanged. Any mixture of these faces, of the deterministic options and of refusal therefore either violates $P(S{=}1\mid D_0)\le 3/4$ or $P(T{=}1\mid D_0)\le 3/4$ unless it never outputs $D_0$, and its utility is $0$.
> - **Joint LP.** It covers $D_0$ with both $y_1$ and $y_2$ ($y_0\to D_0$: $2/3$, $y_{1},y_2\to D_0$: $1/3$, $y_1,y_2\to R_2$: $2/3$, $y_3\to X$). Both posteriors equal $3/4$ on $D_0$ and on the refusal; utility $1/2$.
> - **What it shows.** Independent synthesis, including arbitrary mixing of the independent optima, can lose all service that joint synthesis provides under identical service and safety definitions.

> **Proposition 4 (equivalence).** For a fixed option, the joint LP and the best mixture of independent optima have the same value if (a) the optimal face of one single-constraint LP meets the other constraint set, or (b) the option's channels satisfying one constraint set all satisfy the other, or (c) a deterministic option or refusal is jointly optimal. A function relation between attribute and asset is **not** sufficient for (b): posteriors add up under many-to-one maps.

## 3. 正文中应删除或修改的说法
- 删除"联合合成优于一切分离方法"一类的表述，以及"多轮服务更优"。
- 只要提到"最强分离基线"，都改为"预先指定的同选项分离基线"，并写明：它与"独立最优面的凸包"（IND*）互不包含，而跨选项混合不在比较范围内。
- 不写"最小反例"，写"a four-world example"。

## 4. 开发实例上的条件检查（实际结果）
- **第二轮 36 个开发实例**：P1、P2、P3、P5 全部成立；CG-C-Lite 删掉的 κ 行全部被蕴含。
- **v33 的 4 个案例**：P1、P2、P3、P5 全部成立。
- **第四轮固定阈值运行（60 个种子 × 2 个 τ）**：B4mix-same > B5 的决策点数（定理违例计数）见 SAMPLE_SIZE_AND_POWER.md，预期为 0。
