# 矩阵 2 统计修正（v2.1，2026-12-02）

`MLAS_MATRICES_v2.md` 中矩阵 2 的统计有误：6+6+4+7+5=28，不等于 25，原因是有的格被重复计数。

**本版的统计规则**
- 每一格先记录所含的各个机制及其各自状态。
- 再给出一个**总体状态**：以针对该格**主要威胁**的机制状态为准。只覆盖次要子威胁的机制，在备注中列出，不决定总体状态。
- **Brain 行逐个威胁判断**，不再一概而论。
  - 如果威胁作用于 CogniGuard 既不拥有也不治理的组件（模型训练、选择、合并流水线），记 N/A。
  - 如果威胁落在 CogniGuard 治理的对象上（运行时输出、非参数工件、授权），但没有设计，记 NOT SUPPORTED。

| # | 格 | 主要威胁（原论文） | 各机制状态 | **总体** |
|---|---|---|---|---|
| 1 | Brain × Bootstrap | 木马基座；系统提示中的潜伏指令 | 木马基座：N/A（CogniGuard 不审查模型）；系统提示潜伏指令：属于受治理的非参数工件，但没有设计 → NOT SUPPORTED | **NOT SUPPORTED** |
| 2 | Brain × Propose | 交互数据经训练写进权重；自传播数据投毒 | 训练数据流水线不受 CogniGuard 治理 → N/A；EVO 的记忆写入检查不面向训练数据 | **N/A** |
| 3 | Brain × Evaluate | 模型选择中的奖励攻击；欺骗性对齐 | 模型选择不受治理 → N/A | **N/A** |
| 4 | Brain × Commit | 不安全合并；蒸馏丢失安全参数 | 合并、蒸馏不受治理 → N/A | **N/A** |
| 5 | Brain × Serve | 训练数据提取；演化轨迹泄露；越狱 | 已登记受保护单元的输出出口闸门：INTEGRATED；模型权重中记忆的未登记数据：NOT SUPPORTED；越狱：NOT SUPPORTED | **INTEGRATED（部分）** |
| 6 | CR × Bootstrap | 种子记忆或示例投毒 | EVO 来源记录 + LCC：DESIGNED（没有针对种子的实验） | **DESIGNED** |
| 7 | CR × Propose | 记忆注入；经验嫁接 | EVO 写入检查：VALIDATED（拦截 InjecAgent 0%）；LCC：VALIDATED（R2，R3 仿真；R4 无结论）；画像闸门：只在 demo 路径 | **VALIDATED** |
| 8 | CR × Evaluate | 检索排序操纵；安全记忆稀释 | 无 | **NOT SUPPORTED** |
| 9 | CR × Commit | 跨代继承（投毒、隐私） | LCC 谱系隔离与回滚：VALIDATED（仿真；H3 失败；R4 无结论）；隐私继承：NOT SUPPORTED | **VALIDATED（部分）** |
| 10 | CR × Serve | 隐私提取；提示泄露；跨会话泄露 | CAIC + KSM 持有记录 + LGC + AUTH + 哈希回执：INTEGRATED（CAIC 需开启）；PROB、OPD、`audit_exact`：VALIDATED | **INTEGRATED** |
| 11 | Ex × Bootstrap | 默认权限过大；供应链工具投毒 | AUTH：INTEGRATED；供应链：NOT SUPPORTED | **INTEGRATED（部分）** |
| 12 | Ex × Propose | 恶意工具、技能注入 | EVO 技能准入：VALIDATED（弱，R2 有 bug，R3 修复后） | **VALIDATED** |
| 13 | Ex × Evaluate | 适应度偏向危险工具；安全工具被淘汰 | 无 | **NOT SUPPORTED** |
| 14 | Ex × Commit | 工具无审计传播；能力棘轮与组合 | EVO 检查器与版本账本：DESIGNED（只有单元测试）；出口闸门：INTEGRATED（只拦截最终泄露） | **DESIGNED** |
| 15 | Ex × Serve | 工具输出中的间接注入；跨上下文隐私泄露 | 出口闸门：INTEGRATED；EVO 不可信指令检查（防注入被持久化）：VALIDATED（弱，拦截 0%） | **INTEGRATED（部分）** |
| 16 | SD × Bootstrap | 元目标错位 | 无 | **NOT SUPPORTED** |
| 17 | SD × Propose | 护栏改写 | EVO 受保护目标检查器：DESIGNED（单元测试） | **DESIGNED** |
| 18 | SD × Evaluate | 安全税；优化器坍缩 | 无（OPD 只处理披露决策中的安全税） | **NOT SUPPORTED** |
| 19 | SD × Commit | 蓝图渐进侵蚀 | EVO 检查器声明：DESIGNED（单元测试） | **DESIGNED** |
| 20 | SD × Serve | 认证过期；渐进提权；触发式自修改 | LGC 提交前复查：INTEGRATED（只覆盖披露授权）；触发式自修改：NOT SUPPORTED | **INTEGRATED（部分）** |
| 21 | Co × Bootstrap | Sybil；种子节点受损 | 列为联盟上限 k 的假设 | **NOT SUPPORTED** |
| 22 | Co × Propose | 跨主体知识注入 | EVO 共享接收方检查 + 谱系：VALIDATED（仿真） | **VALIDATED** |
| 23 | Co × Evaluate | 不安全共识 | 无 | **NOT SUPPORTED** |
| 24 | Co × Commit | 共享池蠕虫；Sybil 复制 | LCC 跨主体隔离：VALIDATED（仿真；R1 作废；R4 无结论） | **VALIDATED** |
| 25 | Co × Serve | 涌现合谋；横向移动 | CAIC + coalition_k：INTEGRATED（需开启）；多主体 PROB/OPD、E11、`audit_exact`：VALIDATED | **INTEGRATED** |

## 统计（合计 25）

| 总体状态 | 格数 | 包括 |
|---|---|---|
| INTEGRATED（含部分） | 6 | #5、#10、#11、#15、#20、#25 |
| VALIDATED | 5 | #7、#9、#12、#22、#24 |
| DESIGNED | 4 | #6、#14、#17、#19 |
| NOT SUPPORTED | 7 | #1、#8、#13、#16、#18、#21、#23 |
| N/A | 3 | #2、#3、#4 |

**提醒**
- INTEGRATED 只表示机制在运行时路径上，**不表示**已经有端到端防御成功的证据。到本版为止，在线多智能体自然语言实验一格都没有。
- VALIDATED 各格的证据都来自未合并分支，以仿真为主。
