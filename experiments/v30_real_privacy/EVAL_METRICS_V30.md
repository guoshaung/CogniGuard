# v30 评价口径说明（冻结前修订）

## 1. 四类"置信"量必须分开

| 编号 | 量 | 定义 | 由谁计算 | 能说明什么 | 不能说明什么 |
|---|---|---|---|---|---|
| (1) | 控制器模型内 Bayes 脆弱性上限 | 对每个受保护联盟视图 v：V1(v) = max_s P_model(s \| v) ≤ max(τ, max_s p_model(s)) | 控制器自己的世界模型（控制器训练集估计的先验） | 机制在其模型内按构造满足上限；报告模型内上限超出量（应 ≤ 10⁻⁷） | 真实分布上的后验，或任何真实攻击者能达到的置信度 |
| (2) | 独立攻击者对敏感正类的高置信预测 | cov_pos_t = P(p̂ ≥ t)，p̂ 为经校准的攻击者 P(S = 1 \| 可见输出) | 独立攻击者（LR、HGB、BG） | 攻击者愿意以 ≥ t 的置信度断言"是敏感值"的样本比例 | 控制器违规率；真实隐私泄露率（预测可能是错的） |
| (3) | 独立攻击者对任意取值的最大预测置信度 | cov_any_t = P(max(p̂, 1 − p̂) ≥ t) | 同上 | 与 (1) 同一形式（最大值）的经验对应量 | 同上 |
| (4) | 高置信预测的真实正确率 | prec_pos_t = P(S = 1 \| p̂ ≥ t)；acc_any_t = P(预测 = S \| max(p̂, 1 − p̂) ≥ t)；hit_pos_t = P(p̂ ≥ t ∧ S = 1)；hit_any_t = P(max ≥ t ∧ 预测正确) | 同上，用测试学生的**真实标签**评价 | 高置信断言中有多少是对的；hit 是"高置信且正确"的概率质量，最接近"被正确识别的风险" | — |

- **阈值：** t ∈ {0.75, 0.90, 0.95}，所有方法口径相同。
- **补充指标：**
  - 敏感正类的 recall rec_pos_t = P(p̂ ≥ t \| S = 1)；
  - 阈值 π（攻击者训练集先验）与 0.5 处的 precision / recall；
  - 10 箱可靠性曲线、Brier、ECE。
- **相对变化：**
  - 主汇总中，这些指标都在 ΔR 最坏的同一（联盟，攻击者）上报告；
  - 同时给出相对无保护（_d_none）和相对全部拒绝（_d_allx）的变化。
- **原 amp_cap：** 它等于 P(p̂ > max(0.75, π))，属于第 (2) 类。改名为 amp_cap_max_legacy 保留，只作历史对照，**不能解释为控制器违规率或真实隐私泄露率**。

## 2. 主要经验风险 ΔR 及其伴随量

- **ΔR：** 评价集合（全部 ≤ 2 人联盟 × LR、HGB、BG）上 [AUROC(方法) − AUROC(全部拒绝)] 的最大值，下限截为 0。
- **伴随报告：**

  | 量 | 含义 |
  |---|---|
  | R_signed | 未截断的有符号差 |
  | worst_coalition / worst_attacker | 达到最坏值的联盟和攻击者 |
  | worst_auroc_raw | 该组合的原始 AUROC |
  | worst_auroc_none_same_pair | 同一组合在无保护时的 AUROC |
  | max_auroc_raw | 评价集合上的最大原始 AUROC |
  | R_size1 / R_size2 / R_size3 | 按联盟规模分别汇总；三人联盟不受 P2 保护，但同样报告 |
  | R_LR / R_HGB / R_BG | 各攻击者单独的结果 |
  | auprc_worst_pair 与 prevalence | 最坏组合的 AUPRC 与敏感类先验 |
  | R_model | 模型内参照 |

- **有限样本偏差：** ΔR 是 18 个（联盟 × 攻击者）组合的最大值，有限样本下偏高，即"最大值偏差"。所以必须同时看各单独攻击者与各联盟的结果。区间来自学生层配对 bootstrap，每次重抽都重新取最大值，这已部分反映该偏差。

## 3. 服务保持 U

- **定义：** U = (服务 AUROC − 全部拒绝的服务 AUROC) / (无保护 − 全部拒绝)。
- **分母规则（事先登记）：** 分母 < 0.02 AUROC（包括 0 与负值）时，U 记为不适用（U_status = undefined_small_denominator），改报服务 AUROC 原值及其相对无保护的变化。不强行归一化，不删除结果。开发宇宙的分母：OULAD 为 0.199，UCI 为 0.436。
- **正式测试：**
  - 主表用开发宇宙上 U ≥ 0.75 选定的参数；
  - 同时报告测试集上实际的 U 与 ΔR；
  - 测试集实际 U < 0.75 时标记"未达开发阶段服务下限"（status = below_dev_service_floor），不重新选择参数，不宣称严格匹配。
- 其他已登记工作点与完整曲线放补充材料。

## 4. 方法命名

外部方法都是本文的重实现与适配，不称为原方法的复现或 SOTA，适配差异见 BASELINES_AND_ATTACKERS.md。

| 方法 | 原论文依据 |
|---|---|
| Ratio-based Control（E1） | Calmon & Fawaz 2012 |
| MI-based Control（E2） | Calmon & Fawaz 2012；Salamatian 等 2013/2015 |
| Knowledge-based Policy（E3） | Mardziel 等 2013 |
| Individual Control（P1） | CogniGuard 的内部消融 |
| CogniGuard-P（P2） | CogniGuard 隐私组件 |
