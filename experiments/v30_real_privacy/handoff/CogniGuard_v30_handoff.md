# CogniGuard｜v30 交稿前核对与分工

审查基于 guoshaung/CogniGuard，v30 冻结 bfd1b215、结果 a7b72c04；v29 主实验和可执行补充实验报告取自 93bde1a。核对的是冻结选点、源代码、汇总表与配对文件，不是学生级记录复算。本清单不替换冻结文件或正式结果。

## 给实验端 Claude｜一次性收尾指令

只做以下审计和派生导出。保留全部冻结文件、原始输出和旧表，单列勘误、验证脚本、修订表与差异清单。禁止重选参数、改数据划分、删除小概率视图、重启其他任务或启动全网格。若影响主结论，先报告受影响的行及原因。

1. **按同一目标连接配对结果。** 在 experiments/v30_real_privacy 下，main_table.py 第 45、67–69 行固定取开发 U≥0.75 的 p2_main，导致其他目标比较错位。按 (cell, target) 在冻结的 results/dev/summary/*_matched.csv 找 P2 参数，同时校验 SELECTED_POINTS.json；按 (cell, P2 参数, 对照方法, 对照参数, stat) 在 results/formal/summary/*_paired.csv 唯一连接。任一方不可达则配对值与区间全部留空，明确原因。不要使用 formal 下重选的 matched 文件。原始差值和两端区间都要重取，不对区间做减法。
2. **核验配对导出。** 正文四个任务、六个对照共 24 行应保持原配对值。七个有配对文件的单元、六个目标、六个对照合计 252 行。按同一目标核查后，184 行双方可达，68 行无配对。对照附件独立清单；同时检查开发选点在测试上是否仍达标，服务下限和风险上限两类均需标注，不因失配换点。
3. **核对两种点估计。** 同一目标的 paired 文件与曲线点直接相减不总相同。正文 OULAD 残障 P2−E3 的 U：paired 为 +0.22624，曲线相减为 +0.22808。用已保存预测核对 boot_v30.py 的分数取整、并列分数、逐学生与分组权重、分母判据；区别全样本点估计和重抽区间。原因未确定前不要归因于抽样波动。核对曲线分母 <0.02 与 bootstrap 仅检查绝对值 >1e−12 的实际影响。
4. **隔离 MODEL 参照。** rp/evalx.py 第 392–405 行的全局 _POST_CACHE 以 id(pols[inst]) 作为键的一部分，存在对象标识重用风险。UCI 期末 P2 在 τ=0.50/0.55/0.60 的 ΔR、U 相同，但 R_model 为 0.10533/0.09047/0.09602。只做小型诊断：比较策略哈希、不同遍历顺序、禁用或按配置清空缓存、合并浮点近似并列后的 MODEL 得分，区分缓存与排序误差。先不要入稿 R_model。主 ΔR 只使用独立攻击者；该缓存并非计算主 ΔR 的直接输入。
5. **更正两处解释，不改冻结文本。** curves.py 第 37 行与 rp/evalx.py 第 364 行对应的主风险集合是 3 个单人 × 2 个攻击者 + 3 个双人 × 3 个攻击者 = 15。含三人联盟的扩展分析才是 18，若引用其中位数请标明范围。另请从训练集平滑世界模型导出真实先验，不用 UCI 测试集的 0.16 反推模型上限。对二分类，若多数类模型先验 m≥τ，所有正概率视图的多数类后验都 ≤m，按模型加权平均又必须为 m，所以精确约束下每个视图的后验都等于先验。降低 τ 不再收紧，不是少数类能从 9% 升至 91%。该论证仅限同一模型内受约束视图，不限制真实分布上的独立攻击者。
6. **数值例外单列。** DEVIATIONS_V30.md 的 D1 位于 OULAD 残障第二折 BBB-2013J，联盟 {B,C}，8 个设置同一罕见视图。保留超限 0.0146、模型质量 7.5×10⁻¹⁵ 和实际发现时间。先做局部残差与高精度后验检查，并核查测试权重。若现有记录不足，说明缺口。概率小不等于逐视图合规，也不能证明所有经验指标变化小于 10⁻¹⁴。说明事后发现与冻结协议“异常暂停并报告”的差异。其余 CPU 记账、敏感性选点等处理按偏离文件列出。

验收：返回一张差异表和简短结论，标明哪些主表数字保持不变、哪些仅附表更改、哪些仍不能引用。无需开展新方向。

## 如何读随附的配对核查 CSV

一个记录是一个单元 × 开发目标 × 非 P2 对照。方向始终为 P2 减对照；ΔR 负值有利，U 正值有利。table=body 对应四个主任务在开发 U≥0.75 的配对，其他为 supplement。

| pair_status | 正文 | 其他 | 处理 |
|---|---:|---:|---|
| matched | 24 | 58 | 原导出与同目标配对一致 |
| mispaired | 0 | 102 | 原导出采用其他目标的 P2 参数，重取差值与区间 |
| P2_unreachable | 0 | 16 | 对照可达，P2 不可达，原配对须撤下 |
| baseline_unreachable | 0 | 52 | 对照不可达，不配对；含双方均不可达 |

exported_* 为旧导出；same_target_* 为按冻结目标从原 paired 文件提取的差值和区间；grid_diff_* 只是曲线点直接相减，供排查估计口径。此 CSV 不含学生数据，不替代最终正式表。例如 OULAD 学业结果、开发 ΔR≤0.05、对照 E2：P2 应取 0.55 而非 0.70，风险差从误配的 +0.10812 改为 −0.00331 [−0.01290, +0.00745]，不能宣称存在优势或劣势。

## 给写作端 Claude｜可以同步进行

- 保留保护框架定位。正文用应用问题、机制、证据和限制组织段落；不要写成实验日志，不要用 RQ/H 编号代替行文。知识侧表仍按真实宿主版本标注；隐私表写 CogniGuard-P，不写成完整 CG-C 在真实多智能体系统上的双目标验证。
- 隐私表行：无保护、静态、E1、E2、E3、逐接收者 P1、联盟控制 P2。列：OULAD 学业结果、残障标记、UCI 期末成绩、周末饮酒，每个任务分 ΔR↓ 和 U↑。参数在开发集按 U≥0.75 选定，测试未达者标 †。这不是等效用比较。不要引用待核的附表差值、MODEL 参照或声称全网格零违规。
- OULAD 学业结果：最坏组合相对拒绝基线的 AUROC 增量由 0.193 降至 0.137，配对差 −0.056 [−0.063, −0.048]。预测下一次作业是否达到 40 分的服务 AUROC 由 0.811 降到 0.769。U=0.767 是相对全部拒绝保留的服务 AUROC 增量比例，不是 76.7% 正确率。与 E2、E3 的配对区间含 0，不写成统计等价。OULAD 残障只说明反馈带来的额外信号弱。UCI 周末饮酒的选定工作点 E2 两项均更好；E2 的 ΔR=0 不代表不能凭背景推断。
- 联合主图分别画保护收益与服务代价。EduJoint 主段 CG-C 相比 J2：资产猜中率 −11.2 个百分点，信息可得性 −4.6 个百分点，SSU-risk +3.6 个百分点。可执行补充实验：资产猜中率 −11.5 个百分点，修复后通过率 −2.4 个百分点；条件修复成功率 CG-C 0.768、J2 0.808、无反馈 0.424、无保护 0.820。补充实验是理想贝叶斯学习者模拟，代码执行提供真值。IVR 87% 是事后量。SSU-risk 不单独排名，保留无反馈对照。不要把 v30 的 AUROC 增量与 v29 的猜中率合成一个数。

### 证据入口

- [v30 冻结协议](https://github.com/guoshaung/CogniGuard/blob/bfd1b215/experiments/v30_real_privacy/PREREG_V30.md) · [主表导出](https://github.com/guoshaung/CogniGuard/blob/a7b72c04/experiments/v30_real_privacy/main_table.py) · [原始汇总目录](https://github.com/guoshaung/CogniGuard/tree/a7b72c04/experiments/v30_real_privacy/results/formal/summary)
- [v30 结果](https://github.com/guoshaung/CogniGuard/blob/a7b72c04/experiments/v30_real_privacy/V30_FORMAL_RESULTS.md) · [偏离记录](https://github.com/guoshaung/CogniGuard/blob/a7b72c04/experiments/v30_real_privacy/DEVIATIONS_V30.md)
- [v29 主实验](https://github.com/guoshaung/CogniGuard/blob/93bde1a/experiments/v29_cgc/V29_FORMAL_RESULTS.md) · [可执行补充实验](https://github.com/guoshaung/CogniGuard/blob/93bde1a/experiments/v29_cgc/exec/EXEC_FORMAL_RESULTS.md)
