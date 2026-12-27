# V45 公共历史协调联合披露：最小可行性与统一协议结果

日期：2026-12-27。分支 `exp/v45-public-history`（基于 `exp/v44-local-coordination`），只新增 `experiments/v45_public_history/`；复用 V41/V42/V44 代码与精确认证工具，未修改旧实验、冻结数据或论文；单线程、无付费模型。

## 1. 三类信息集合与两步统一协议

- 发送者 A 私有信息 \(z_A(y)=val_A(y)\)；发送者 B 私有信息 \(z_B(y)=val_B(y)\)；接收者/攻击者观察为每步前缀及最终 transcript；协调器公共历史为第 1 轮实际输出 \(h_1=o_A\)（本独立合成实例显式授权为公共历史）。
- 固定请求序列两步、每轮一个真实回答：第 1 轮 A 输出 \(X\) 或 \(R(u_A,val_A(y))\)；第 2 轮 B 在观察 \(o_A\) 后输出 \(X\) 或 \(R(u_B,val_B(y))\)。不使用单请求多选项混合协议。
- 站点约束：所有 S∈{0,1}、T∈{0,1,2} 取值后验在每个正概率前缀 \(o_A\) 及最终输出对 \((o_A,o_B)\) 上均 ≤3/4；全部策略必须满足真实性。
- 目标 \(U=\frac14\sum_{y}\sum_{t=1}^2 u(o_t)\), \(u(R)=1,u(X)=0\)；报告中的 per-world 值即该 \(U\)，总和为 \(4U\)。

## 2. 四状态严格实例统一协议复核

实例：四世界均匀，A=(0,0,1,0)，B=(0,0,1,1)，S=(1,0,1,0)，T=(2,1,0,0)。`strict_protocol.py` 在统一两步协议上精确求解并核验所有前缀/最终安全约束：

| 方法 | 每世界效用 U | 总效用 4U | 回答率 | 拒绝率 | 协调效用恢复率 | 安全越界 | LP 列/行 | CPU |
|---|---:|---:|---:|---:|---:|---|---:|---:|
| Independent Local | 2/3 | 8/3 | 1/3 | 2/3 | 0 | 0 | — | — |
| Sequential Local Greedy | 4/5 | 16/5 | 2/5 | 3/5 | 2/5 | 0 | — | — |
| Sequential Joint Planning | 4/5 | 16/5 | 2/5 | 3/5 | 2/5 | 0 | 256/60 | 0.054 s |
| Hidden Random Coordination | 4/5 | 16/5 | 2/5 | 3/5 | 2/5 | 0 | 256/60 | — |
| Centralized Planning | 1 | 4 | 1/2 | 1/2 | 1 | 0 | 36/80 | 0.014 s |
| GP-C 同信息对照 | 与各列 CG 相同 | 同左 | — | — | — | 0 | — | — |

- 严格顺序：`Independent Local 8/3 < Sequential Local Greedy = Sequential Joint Planning = Hidden Random Coordination 16/5 < Centralized Planning 4`。  
- 贡献分解：公共历史公开（B 可看第 1 轮实际输出）带来 `8/3→16/5` 的严格增益；在此实例上 Sequential Local Greedy 已达到联合规划上界（256 个确定顺序局部计划精确 LP 值 `16/5`），因此“协调优化/多步规划”的额外增量在本实例为 0；隐藏随机协调也不超过公共历史策略（仅追平）；集中式完全信息带来 `+4/5` 的额外上界。  
- 回答率定义为两轮中 R 的比例；拒绝率为 X 比例；协调效用恢复率统一为 \(=(U_{\rm coord}-U_{\rm ind})/(U_{\rm cent}-U_{\rm ind})\)：Independent 0，Sequential Local Greedy / Sequential Joint Planning / Hidden Random Coordination 为 40%，Centralized 为 100%。  
- 所有方法 `cap_max_excess=0、km2_viol_mass=0、pvr=0、asset_recovery_mass=0`，`check_C_exact(prefix=True)` 与 Centralized LP 前缀约束全部通过；GP-C 在本实例因目标原子 cap<1 蕴含 KM-v2 检查而与 CG-C 同值。  
- 精确证书：`Sequential Joint Planning` 使用 256 个确定顺序局部计划的 Fraction 原始/对偶证书（强对偶，值 4/5 per-world）；`Centralized Planning` 使用 36 变量 transcript LP 的 Fraction 原始/对偶证书（值 1 per-world，含所有前缀约束）；`Independent Local` 附解析上界证明（`verify_math.py` 同样保留四项精确证书）。结果见 `results/strict_protocol_results.json`。

## 3. V29/V32/V38 可用公共历史检查（负面结果）

`audit_public_history.py` 逐个以只读方式载入五个原实例的请求/角色元数据：五个实例均存在多角色选项（如 tutor/teacher/autograder），但**没有显式的跨角色公共广播历史**；输出按请求者地址交付，发送角色不是接收者，原 metadata 也无 public_history/broadcast 声明。因此原数据上不能诚实评估 V45 公共历史协调，也不能把接收者私有输出当作公共历史。  
原五个快照的 V44 no-public-history 结果仍保留为对照：Independent Local 在 V29/703000、703001、V38/738000 相对 Centralized CG-C 损失 `1/14、1/8、1/168`，V32 两例损失 0；Sequential Local 在没有公共广播时等于 Independent Local；不重跑 30 新种子，不修改原数据。若真实业务要产生 V45 收益，需要协议层新增明确的角色间公共消息（如“公开状态/提示”），并重新做权限与攻击者视图建模。

## 4. 计算与实现边界

- 本轮仅做小规模统一协议与精确 LP 证书；没有启动正式大规模扩展、FGNN、隐藏随机处方库扩展或 V43 鲁棒组合。
- `strict_protocol.py` 复用 `v44_local_coordination/verify_math.py` 的精确 LP 求解/证书原语与 `check_C_exact`；对公共历史 \(o_A\) 的 B 策略逐历史条件化，并校验前缀/最终所有输出。
- 原 V44 五快照的受限处方协调仍为负面（无严格增益）；V45 严格收益来自**显式授权的公共历史顺序协议**，而非单请求多选项混合；下一步建议先定义真实业务中的公共消息与角色权限，再接入 V41 执行树做多轮缓存与精确认证。

## 5. 复现

见 `README_V45.md`。
