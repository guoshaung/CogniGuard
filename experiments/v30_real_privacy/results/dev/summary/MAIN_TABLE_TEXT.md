工作点：开发宇宙上 U ≥ 0.75 的事先选定参数；† = 评价宇宙上实际 U 低于 0.75（未达开发阶段服务下限，未重新选择）；n/a = U 分母过小不适用；不可达 = 开发宇宙上无参数满足。

| 方法 | OULAD Academic Outcome ΔR↓ | OULAD Academic Outcome U↑ | OULAD Disability ΔR↓ | OULAD Disability U↑ | UCI Student Final Grade ΔR↓ | UCI Student Final Grade U↑ | UCI Student Weekend Alcohol Consumption ΔR↓ | UCI Student Weekend Alcohol Consumption U↑ | 依据与适配 |
|---|---|---|---|---|---|---|---|---|---|
| No Protection | 0.201 | 1.000 | 0.003 | 1.000 | 0.431 | 1.000 | 0.174 | 1.000 | — |
| Static Suppression | 0.151 | 0.897 | 0.006 | 0.920 | 0.431 | 0.961 | 0.077 | 0.923 | 常见做法：按训练集互信息固定粗化/抑制前 k 个单元 |
| Ratio-based Control (E1) | 0.167 | 0.874 | 0.000 | 0.879 | 0.367 | 0.853 | 0.073 | 0.844 | 依据 Calmon & Fawaz 2012 ε-information privacy；本文序贯多接收者重实现 |
| MI-based Control (E2) | 0.161 | 0.887 | 0.002 | 0.846 | 0.370 | 0.810 | 0.077 | 0.923 | 依据 Calmon & Fawaz 2012 / Salamatian 等 2013–2015 平均互信息型；本文序贯重实现，预算分配开发集选定 |
| Knowledge-based Policy (E3) | 0.153 | 0.799 | 0.000 | 0.886 | 0.387 | 0.856 | 0.005 | 0.797 | 依据 Mardziel 等 2013 知识型策略（可模拟）；本文精确后验、联盟化适配 |
| Individual Control (P1) | 0.151 | 0.764 | 0.001 | 0.857 | 0.358 | 0.869 | 0.122 | 0.936 | CogniGuard 隐私组件的逐接收者消融（内部消融，非外部基线） |
| CogniGuard-P (P2) | 0.160 | 0.844 | 0.003 | 1.000 | 0.396 | 0.870 | 0.091 | 0.775 | CogniGuard 隐私组件：≤2 人联盟视图 Bayes 脆弱性上限 |
