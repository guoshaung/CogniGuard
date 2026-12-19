工作点：开发宇宙上 U ≥ 0.75 的事先选定参数；† = 评价宇宙上实际 U 低于 0.75（未达开发阶段服务下限，未重新选择）；n/a = U 分母过小不适用；不可达 = 开发宇宙上无参数满足。

| 方法 | OULAD Academic Outcome ΔR↓ | OULAD Academic Outcome U↑ | OULAD Disability ΔR↓ | OULAD Disability U↑ | UCI Student Final Grade ΔR↓ | UCI Student Final Grade U↑ | UCI Student Weekend Alcohol Consumption ΔR↓ | UCI Student Weekend Alcohol Consumption U↑ | 依据与适配 |
|---|---|---|---|---|---|---|---|---|---|
| No Protection | 0.193 | 1.000 | 0.004 | 1.000 | 0.418 | 1.000 | 0.138 | 1.000 | — |
| Static Suppression | 0.158 | 0.890 | 0.004 | 0.923 | 0.403 | 0.914 | 0.079 | 0.269† | 常见做法：按训练集互信息固定粗化/抑制前 k 个单元 |
| Ratio-based Control (E1) | 0.156 | 0.808 | 0.007 | 0.847 | 0.392 | 0.811 | 0.054 | 0.887 | 依据 Calmon & Fawaz 2012 ε-information privacy；本文序贯多接收者重实现 |
| MI-based Control (E2) | 0.140 | 0.756 | 0.008 | 0.853 | 0.368 | 0.848 | 0.000 | 0.929 | 依据 Calmon & Fawaz 2012 / Salamatian 等 2013–2015 平均互信息型；本文序贯重实现，预算分配开发集选定 |
| Knowledge-based Policy (E3) | 0.147 | 0.777 | 0.002 | 0.772 | 0.406 | 0.982 | 0.003 | 0.891 | 依据 Mardziel 等 2013 知识型策略（可模拟）；本文精确后验、联盟化适配 |
| Individual Control (P1) | 0.146 | 0.733† | 0.001 | 0.859 | 0.321 | 0.682† | 0.024 | 0.813 | CogniGuard 隐私组件的逐接收者消融（内部消融，非外部基线） |
| CogniGuard-P (P2) | 0.137 | 0.767 | 0.004 | 1.000 | 0.377 | 0.867 | 0.052 | 0.875 | CogniGuard 隐私组件：≤2 人联盟视图 Bayes 脆弱性上限 |
