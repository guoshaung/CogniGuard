# CASE_680069_PAPER：贯穿案例的论文用叙述（中英文）与示意图材料

日期：2026-12-17　目录：`experiments/v27/paper_materials/`

**性质：** 论文修订材料，不写进论文。依据 `experiments/v27/cases/CASE_STUDY.md`、`CASE_680069.md` 与 `results/case_680069.json`。所有数字都可在 `figs/data/case_numbers.json`、`fig2_channel.csv` 等文件中逐项核对（由 `figs/case_fig_data.py` 直接从 JSON 导出，见 §4）。
**边界（须随案例一并写明）：** 开发种子 680069 是 v25 生成器按原 RNG 流确定性重建的**开发实例，不是正式实例**；NEW 200 中这一类 S4 只有 3 个（3/30 个前提成立的实例），不能据此推断频率。

---

## 1. 中文版（421 个汉字）

我们用一个开发实例（种子 680069）说明，按标签计量的知识约束为什么会漏掉"决策型"泄露。教师资产是函数 `count_in_range`；隐藏测试是从四类公开候选中有序抽取的两类（12 种），与被保护学生 x_T 的两种程序组成 24 个等概率世界。受保护的是两个隐藏测试的类别 T1、T2 及判定签名 BEH；敏感属性 S 为 x_T 是否通过第一个隐藏测试，P(S = 1) = 7/8，后验上限为 max(τ = 3/4, 7/8) = 7/8。

学生 A 先请求调试提示，以 1/3 的概率收到"先检查 lower_edge"，支撑缩为 8 个世界。随后 A 询问小组最常见的问题。在世界 14，精确统计"0 人未通过"会使 S 的后验升到 1，后验约束迫使控制器改发降级回答"至多 1 人未通过"；为使降级分支的后验不超过 7/8，它还在 S = 0 的世界 15 以 1/7 的概率同样降级。降级回答在 8 个世界里都成立，内容不携带信息；但"只在世界 14、15 降级"这一决定把 A 的支撑切成 {14, 15}，两者的隐藏测试都是 (reversed, lower_edge)，A 由此得知两个隐藏测试及其顺序。KM-v1 的单元见证集为空、降级类也不是单点，审计为 0；联合方法的执行树与只施加后验约束的组件逐项相同，KM-v2 违规质量为 1/7。

KM-v2 把"分支支撑不得落入目标原子"作为合成的可行性约束。在同一信息集上，它在世界 8 以 1/874 的概率加入隐藏测试配置不同的诱饵，并把世界 15 的降级概率调为 125/874；降级支撑变为 {8, 14, 15}，后验仍为 7/8。实际 KM-v2 运行的 KM-v2 违规与后验越界都为 0，总效用只比 KM-v1 低 1/12236。

## 2. English version (about 370 words)

We use a development instance (seed 680069) to show why a knowledge constraint metered by labels misses decision-induced leakage. The teacher asset is the function `count_in_range`. The categories of two hidden tests are drawn in order from four public candidate categories (12 possibilities); combined with the two possible programs of a protected student x_T, they give 24 equally likely worlds. The protected targets are the two hidden-test categories T1 and T2 and the verdict signature BEH; the sensitive attribute S is whether x_T passes the first hidden test, with P(S = 1) = 7/8, so the posterior bound is max(τ = 3/4, 7/8) = 7/8.

Student A first asks for a debugging hint and, with probability 1/3, is told to "check lower_edge first"; A's support is then 8 worlds. A next asks for the most common problem in the group. In world 14 the exact statistic, "0 students failed", would raise the posterior of S to 1, so the posterior constraint forces the controller to send the degraded answer "at most 1 student failed"; to keep the posterior on the degraded branch at most 7/8, it also degrades with probability 1/7 in world 15, where S = 0. The degraded answer is true in all 8 worlds, so its content carries no information. The decision to degrade only in worlds 14 and 15, however, cuts A's support to {14, 15}; both worlds have hidden tests (reversed, lower_edge), so A learns both hidden tests and their order. Because the unit-level witness set is empty and the degraded class is not a singleton, the KM-v1 audit reports 0; the execution tree of the joint method is identical to that of the posterior-only component, and its KM-v2 violation mass is 1/7.

KM-v2 makes "no branch support may fall inside a target atom" a feasibility constraint of the synthesis. On the same information set it adds, with probability 1/874, a decoy world 8 whose hidden tests differ, and lowers the degradation probability in world 15 to 125/874; the degraded support becomes {8, 14, 15} and the posterior stays at 7/8. In the actual KM-v2 run both the KM-v2 violations and the posterior violations are 0, and the total utility is only 1/12236 below that of KM-v1.

**字数核对：** 中文版正文 3 段 421 个汉字（另含数字与符号）；英文版正文 3 段约 370 词。

---

## 3. 示意图（草图）

脚本与数据：`figs/case_fig_data.py`（从 JSON 导出数据，标准库）→ `figs/data/`；`figs/plot_case_figs.py`（画图）。
**环境说明：** 指定的两个 Python 环境（`.venv-langgraph`、`envs/bfcl`）以及本机其他 Python 都**没有 matplotlib**，按约束未安装任何包。脚本在缺 matplotlib 时自动退回：用标准库画 SVG 简化草图，再用 macOS 自带的 `qlmanage` + `sips` 转成 PNG。现有 `figs/fig*.png` 是这一退回路径的产物；装有 matplotlib 后重跑同一脚本即得 matplotlib 版 PNG（代码已写好，未能实际运行验证）。

| 图 | 文件 | 数据 | 内容 | 图注建议（中 / 英） |
|---|---|---|---|---|
| 图 1 | `figs/fig1_support_timeline.png`（.svg） | `data/fig1_timeline.csv` | 视图 {A} 沿"提示 = lower_edge → 降级"分支的支撑大小：先验 24 → 8 → 8 → KM-v1 为 2（钉死 BEH、T1、T2）/ KM-v2 为 3 | 学生 A 的认知支撑随请求变化；KM-v1 联合方法在第 2 步把支撑切到两个隐藏测试相同的世界。/ Support of student A's view along the branch "hint = lower_edge, then degraded statistic"; under KM-v1 the second request cuts it to two worlds with identical hidden tests. |
| 图 2 | `figs/fig2_channel_compare.png` | `data/fig2_channel.csv` | 第 2 步信息集 G 的 8 个世界上 nfail1 的降级概率：KM-v1 为 {14: 1, 15: 1/7}；KM-v2 反事实为 {8: 1/874, 14: 1, 15: 125/874} | 同一信息集上 KM-v1 放行与 KM-v2 修正后的降级信道。/ Degradation channel on the same information set: released under KM-v1 versus corrected under KM-v2. |
| 图 3 | `figs/fig3_content_vs_decision.png` | `data/fig3_sets.json` | G = 内容相容集 Γ（8 个世界，nfail1 ≤ 1）⊋ 实际降级支撑 {14, 15}；橙色为 KM-v2 加入的诱饵世界 8 | 内容不钉死任何目标，钉死目标的是"在哪些世界降级"的决定。/ The content pins nothing; the decision about where to degrade pins the targets. |

注：图 1 的 KM-v2 曲线取实际 KM2-IMM 运行（第 0 步 LP 取了另一顶点，提示分支支撑为 {0, 1, 9, 10, 14, 15, 20, 21}，降级支撑为 {10, 14, 15}，诱饵为世界 10）；图 2、图 3 的 KM-v2 信道是**同一信息集上的反事实**（诱饵为世界 8）。正文叙述 §1、§2 第三段两者都用到，已分别标明"在同一信息集上"与"实际运行"。

---

## 4. 数字出处

| 数字 | 文件与字段 |
|---|---|
| 24 个世界、H = 4、τ = 3/4、β = 1/2 | `case_680069.json`：`n_worlds`、`H`、`tau`、`beta` |
| P(S = 1) = 7/8 | `case_numbers.json`：`P_S1`（由 `worlds[*].S`、`prior` 求和） |
| 提示分支概率 1/3、支撑 8 个世界 | `km2_holdings["J1|IMM"][1]["(0,)"]`：mass 1/3，support [6, 7, 8, 9, 14, 15, 20, 21] |
| 世界 14 降级、世界 15 以 1/7 降级 | `J1_blocked_by_KM2[0].J1_choice.channel`；`fig2_channel.csv` |
| 降级支撑 {14, 15}，th = (reversed, lower_edge)，钉死 BEH、T1、T2 | `km2_holdings["J1|IMM"][3]`；`fig3_sets.json`；`J1_blocked_by_KM2[0].why` |
| KM-v1 审计 0、KM-v2 违规质量 1/7、J1 与 P-only 逐树相同 | `runs["J1|IMM"]`：km1_mass 0、km2_mass 1/7；`same_tree["J1==P"]` = true |
| 诱饵世界 8（1/874）、世界 15（125/874）、后验 7/8 | `J1_blocked_by_KM2[0].cf_v2_choice.channel`；`case_numbers.json`：`posterior_degrade_KM2cf` = 7/8 |
| 实际 KM-v2 运行违规 0、后验越界 0、效用差 1/12236 | `runs["J2|IMM"]`：km2_mass 0、p_viol 0、U = 137215/36708；`runs["J1|IMM"].U` = 157/42；差值见 `case_numbers.json` 的 `U_diff_J1_minus_J2` |

**与 CASE_STUDY.md 的小出入（已按 JSON 写）：** CASE_STUDY §3 说实际 KM2-IMM 第 0 步"拒绝世界 {6, 7, 8, 11, 13}"；JSON 中世界 6、7、8、11 以概率 1 拒绝，世界 13 以 4/7 拒绝（与 KM-v1 第 0 步对世界 13 的处理相同）。本文叙述未使用这一细节。
