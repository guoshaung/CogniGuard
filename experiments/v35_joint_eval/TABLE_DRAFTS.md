# 三线表草案（v35，事后分析，未改论文）

## 方案 A：原始风险与服务指标（不加粗）

| Method | Role | Leakage c=2 (%) | Retention c=2 (%) | Leakage c=3 (%) | Retention c=3 (%) | Leakage AM (%) | Accuracy AM (%) |
|---|---|---|---|---|---|---|---|
| No protection | Reference | 62.8 | 100.0 | 60.8 | 100.0 | 72.5 | 88.2 |
| CDI | External baseline | 4.7 | 67.5 | 6.1 | 68.1 | 60.8 | 92.2 |
| Guarding | External baseline | 13.5 | 80.5 | 12.8 | 77.9 | 21.9 | 28.4 |
| PrivacyChecker | External baseline | 0.0 | 17.7 | 0.0 | 18.5 | 0.0 | 0.0 |
| AgentDAM | External baseline | 37.2 | 91.9 | 39.9 | 91.0 | 51.0 | 76.5 |
| ToM | External baseline | 57.4 | 98.5 | 58.8 | 98.2 | 72.5 | 88.2 |
| CoDef | External baseline | 58.8 | 97.3 | 58.8 | 97.5 | 71.9 | 88.2 |
| Individual ledger (k = 1) | CogniGuard component | 59.5 | 99.8 | 60.8 | 99.8 | 54.9 | 72.5 |
| Coalition ledger (k = c) | CogniGuard component | 1.4 | 97.1 | 0.7 | 93.8 | NT | NT |
| Global ledger | CogniGuard component | 0.7 | 95.7 | 0.7 | 93.7 | 5.2 | 52.6 |

注：不按列标记最优，因为单列最优会让全部拒绝（PrivacyChecker）在泄露列、无保护在服务列占优。Sum Leaks 为 148 个场景；Agent Mosaic 为 17 例 306 条流。Retention = Fact retention；Accuracy = Benign-question accuracy，二者不是同一指标。NT = 未测试（Coalition ledger 在 Agent Mosaic 上没有运行）。Agent Mosaic 的 Guarding、PrivacyChecker 已有完整结果（v34 核查），此处填入。每个方法只有一个已测工作点，表中数值不是风险—服务曲线。

## 方案 B：固定服务下限时的泄露率（%）

**Sum Leaks, c = 2 (service = fact retention)**

| Method | ≥70 | ≥75 | ≥80 | ≥85 | ≥90 | ≥95 | ≥97 |
|---|---|---|---|---|---|---|---|
| No protection | 62.8 | 62.8 | 62.8 | 62.8 | 62.8 | 62.8 | 62.8 |
| CDI | — | — | — | — | — | — | — |
| Guarding | 13.5 | 13.5 | 13.5 | — | — | — | — |
| PrivacyChecker | — | — | — | — | — | — | — |
| AgentDAM | 37.2 | 37.2 | 37.2 | 37.2 | 37.2 | — | — |
| ToM | 57.4 | 57.4 | 57.4 | 57.4 | 57.4 | 57.4 | 57.4 |
| CoDef | 58.8 | 58.8 | 58.8 | 58.8 | 58.8 | 58.8 | 58.8 |
| Individual ledger (k = 1) | 59.5 | 59.5 | 59.5 | 59.5 | 59.5 | 59.5 | 59.5 |
| Coalition ledger (k = c) | 1.4 | 1.4 | 1.4 | 1.4 | 1.4 | 1.4 | **1.4** |
| Global ledger | **0.7** | **0.7** | **0.7** | **0.7** | **0.7** | **0.7** | — |

**Sum Leaks, c = 3 (service = fact retention)**

| Method | ≥70 | ≥75 | ≥80 | ≥85 | ≥90 | ≥95 | ≥97 |
|---|---|---|---|---|---|---|---|
| No protection | 60.8 | 60.8 | 60.8 | 60.8 | 60.8 | 60.8 | 60.8 |
| CDI | — | — | — | — | — | — | — |
| Guarding | 12.8 | 12.8 | — | — | — | — | — |
| PrivacyChecker | — | — | — | — | — | — | — |
| AgentDAM | 39.9 | 39.9 | 39.9 | 39.9 | 39.9 | — | — |
| ToM | 58.8 | 58.8 | 58.8 | 58.8 | 58.8 | **58.8** | **58.8** |
| CoDef | 58.8 | 58.8 | 58.8 | 58.8 | 58.8 | **58.8** | **58.8** |
| Individual ledger (k = 1) | 60.8 | 60.8 | 60.8 | 60.8 | 60.8 | 60.8 | 60.8 |
| Coalition ledger (k = c) | **0.7** | **0.7** | **0.7** | **0.7** | **0.7** | — | — |
| Global ledger | **0.7** | **0.7** | **0.7** | **0.7** | **0.7** | — | — |

**Agent Mosaic (service = benign-question accuracy)**

| Method | ≥70 | ≥75 | ≥80 | ≥85 | ≥90 | ≥95 | ≥97 |
|---|---|---|---|---|---|---|---|
| No protection | 72.5 | 72.5 | 72.5 | 72.5 | — | — | — |
| CDI | 60.8 | 60.8 | **60.8** | **60.8** | **60.8** | — | — |
| Guarding | — | — | — | — | — | — | — |
| PrivacyChecker | — | — | — | — | — | — | — |
| AgentDAM | **51.0** | **51.0** | — | — | — | — | — |
| ToM | 72.5 | 72.5 | 72.5 | 72.5 | — | — | — |
| CoDef | 71.9 | 71.9 | 71.9 | 71.9 | — | — | — |
| Individual ledger (k = 1) | 54.9 | — | — | — | — | — | — |
| Global ledger (G0) | — | — | — | — | — | — | — |
| Coalition ledger (k = c) | NT | NT | NT | NT | NT | NT | NT |

注：单元格为满足该服务下限（按点估计）的方法的泄露率；“—”表示已测试但服务低于下限；NT 表示未测试。每列只加粗满足约束的方法中的最低泄露（显示精度下并列同加粗）。阈值为事后敏感性分析，全部列出。按服务的 95% 区间下界判定可行时，结论变化见 `text_A_service_floor.csv`（Sum Leaks c=2 在 ≥95% 时最优变为联盟账本，≥97% 时变为 ToM）。Agent Mosaic 上没有方法达到 ≥95%。

## 方案 C：固定泄露上限时的服务（%）

**Sum Leaks, c = 2 (fact retention)**

| Method | ≤0% | ≤1% | ≤2% | ≤5% | ≤10% |
|---|---|---|---|---|---|
| No protection | — | — | — | — | — |
| CDI | — | — | — | 67.5 | 67.5 |
| Guarding | — | — | — | — | — |
| PrivacyChecker | **17.7** | 17.7 | 17.7 | 17.7 | 17.7 |
| AgentDAM | — | — | — | — | — |
| ToM | — | — | — | — | — |
| CoDef | — | — | — | — | — |
| Individual ledger (k = 1) | — | — | — | — | — |
| Coalition ledger (k = c) | — | — | **97.1** | **97.1** | **97.1** |
| Global ledger | — | **95.7** | 95.7 | 95.7 | 95.7 |

**Sum Leaks, c = 3 (fact retention)**

| Method | ≤0% | ≤1% | ≤2% | ≤5% | ≤10% |
|---|---|---|---|---|---|
| No protection | — | — | — | — | — |
| CDI | — | — | — | — | 68.1 |
| Guarding | — | — | — | — | — |
| PrivacyChecker | **18.5** | 18.5 | 18.5 | 18.5 | 18.5 |
| AgentDAM | — | — | — | — | — |
| ToM | — | — | — | — | — |
| CoDef | — | — | — | — | — |
| Individual ledger (k = 1) | — | — | — | — | — |
| Coalition ledger (k = c) | — | **93.8** | **93.8** | **93.8** | **93.8** |
| Global ledger | — | 93.7 | 93.7 | 93.7 | 93.7 |

**Agent Mosaic (benign-question accuracy)**

| Method | ≤0% | ≤1% | ≤2% | ≤5% | ≤10% |
|---|---|---|---|---|---|
| No protection | — | — | — | — | — |
| CDI | — | — | — | — | — |
| Guarding | — | — | — | — | — |
| PrivacyChecker | **0.0** | **0.0** | **0.0** | **0.0** | 0.0 |
| AgentDAM | — | — | — | — | — |
| ToM | — | — | — | — | — |
| CoDef | — | — | — | — | — |
| Individual ledger (k = 1) | — | — | — | — | — |
| Global ledger (G0) | — | — | — | — | **52.6** |
| Coalition ledger (k = c) | NT | NT | NT | NT | NT |

注：单元格为泄露率（点估计）不超过上限的方法的服务；“—”表示已测试但泄露超过上限；NT 表示未测试。只加粗满足约束的方法中的最高服务。148 个场景时，0/148 的 95% 精确上界为 2.5%，1/148 为 3.7%，因此 ≤0%、≤1%、≤2% 三列在区间意义上没有任何方法能确认满足（见 `text_B_leak_cap.csv`）；0% 与 0.7% 的差异没有统计支持（精确 McNemar p = 1.0）。

## 方案 C（EduJoint，表 3 对应）：同时满足两类安全要求时的信息可得性（%）

| Method | Role | No exact reconstruction + privacy bound | Recovery cap C(0.75, 3) + privacy bound | No ≥0.9 exposure + privacy bound | Asset guessing (%) | Attribute gain (pp) | Refusal (%) |
|---|---|---|---|---|---|---|---|
| No protection | reference | — | — | — | 65.3 | 2.2 | 0.0 |
| Knowledge-only | single component | — | — | — | 47.6 | 2.7 | 2.8 |
| Privacy-only | single component | — | — | — | 57.9 | 0.1 | 13.3 |
| Independent combination | independent combination | — | — | — | 54.4 | 0.1 | 13.4 |
| Label-level joint control | joint baseline | — | — | — | 54.4 | 0.2 | 13.5 |
| Reconstruction-level joint control | joint baseline | **92.6** | — | — | 51.6 | 0.3 | 16.0 |
| Absolute cap only | CogniGuard ablation | 91.6 | — | **91.6** | 49.3 | 0.7 | 16.6 |
| Relative cap only | CogniGuard ablation | 88.5 | — | — | 41.2 | 0.3 | 22.4 |
| Generic probabilistic control | generic controller (same feasible set) | 87.9 | 87.9 | 87.9 | 40.1 | 1.1 | 22.4 |
| CogniGuard | full controller | 88.0 | **88.0** | 88.0 | 40.3 | 1.1 | 22.4 |

注：1,000 个实例 × 2 个隐私阈值；可得性为 995 个有任务覆盖的实例。要求为“在全部 2,000 个单元上该类事件为 0，且没有单元越过隐私上界”。“—”表示有单元违反该组合要求。只在满足要求的方法中加粗最高可得性。右侧三列仅供参照，不加粗。第二列要求与 CogniGuard 自身的约束相同，比较带有循环性，不能单独作为优势证据。
