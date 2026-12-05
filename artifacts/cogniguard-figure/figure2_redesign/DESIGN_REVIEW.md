# CogniGuard Figure 2 · 视觉审查与重构

原图和 Visual Design System 保存在原目录。此次交付单独存放，包含 [组件对照稿](component_proof.svg)、[A 版](figure2_A.svg) 和 [B 版](figure2_B.svg)。A、B 都沿用 `main2.pdf` 的机制与符号。

## 原图审查及落实

| 维度 | 原图与样式表的观察 | 本轮处理 |
|---|---|---|
| 色彩协调 | 样式表的对象色能区分知识碎片和安全判断。原图把色彩扩大到整块区底后，容器的视觉重量接近机制本身。 | 白底、石墨色正文。蓝、赭、灰和灰蓝随知识单元跨区复用。紫色跟随信念与信道，红色跟随违规，玉色跟随可服务结果。 |
| 字体 | IBM Plex 的英文与数学字形各自清楚，原图标题、强调和子区标题的重量比较接近。 | 实际对照 IBM Plex Sans 与 Source Sans 3 后，采用 Source Sans 3 正文和标题。IBM Plex Mono 用于消息和短标签，STIX Two Math 用于数学对象。公式的下标与正文独立定位。 |
| 构图 | 四个纵向模块占据相近区域，OPD 容易被读作普通末端模块。 | A 把学生会话、中央双判据和右侧机会展开成一段叙事。B 在上方并排给出判据，左下给状态索引，右下展开逐行反事实比较。 |
| 视觉节奏 | 多层虚线、卡片和重复标题产生相似的停顿。 | 用场景中的人物和短问题切入，接着出现紧凑的见证组合与信道，最后留出更宽的机会比较。分栏靠短规则线、留白和节点差异。 |
| 信息层级 | 出版尺寸下，外边框、区域框、内部框和内容竞争注意力。 | OPD 占据主要展开空间。KSM 作为共享状态，生命周期的阶段标记贴在实际输入或输出附近。 |
| 矢量原创性 | 旧角色、手绘连线有辨识度，普通任务卡和概率带对机制表达有限。 | 新设计使用可咬合知识件、对齐的后继持有状态、分事件后验和风险轴。未来任务用带折角的纸件和文字状态表示。 |
| 连接 | 旧图的箭头切线方向大体清楚，长回线和多层框边同时出现时容易干扰读图。 | 内部判据用规则科学曲线。交互和批准交付保留参数化手绘箭头，从接点起止。两类规则分开进入安全算子菜单。 |
| 出版可读性 | 缩小后模块外框和邻近文字压缩了可用空间。 | 从稿件正文测得通栏约 470 pt。两版按 470 pt 导出，并用约 144 ppi 的页面预览核对标签、公式、状态文字、走线和裁切。 |

## 组件定稿与两版区别

- **知识件**选择咬合式，三个保护碎片的外形在见证组合中真正对接。U₄ 使用斜角边，和保护集合里的三个碎片不同。每件另有刻线和数学标签，缩印或灰度下仍可辨认。
- **信道**选择两种适合不同构图的表达。A 的联合质量流带同时显示来源和事件汇流。B 的等宽细线编码非零转移，三种线纹区分来源。两版都保留独立的后验分布小图、风险位置和阈值线。
- **OPD** 在 A 用同一安全菜单分叉到两条未来路径，在 B 用对齐的两行比较相同未来请求。两个算子当前都安全且等效用。仅在该未来请求获得正机会权重时，图示例子偏好 a′。
- **KSM** 在 A 用浅中性页签连接矩阵、信念和策略，在 B 将同一组状态打开成三段索引。填格对应已持有的单位；两组信念使用不同分布。
- **安全状态**通过 × 与 ✓、Blocked 与 Open/Servable，以及任务路径接点同时编码。灰度和红色盲、绿色盲、蓝黄色盲模拟中，文字和形状仍可区分两种结局。流带用色深与固定来源标签辅助识别。
- **虚线**留给可能的跨主体共享、未验证的文本范围标注、或概率阈值及来源线纹。两版都使用开放式边界。

B 适合直接在正文中扫读。安全分支并排，两个后继状态与同一未来请求逐列对齐。A 更适合强调教程式叙事和 OPD 的视觉焦点。

## 机制与范围核对

| 图示 | 论文位置 | 核对要点 |
|---|---|---|
| 会话、候选与记录 | §3.1、§3.3、§3.6、§4 | 候选算子先走内部治理。批准的实际输出进入服务与记录，外部私下传播在记录范围之外。 |
| KSM 与 CAIC | Table 1、§4、§5、Algorithm 1 | Holdings、观察者信念和策略是独立状态分量。CAIC 用候选后继持有集合检查所有受保护见证和规模 1 至 k 的联盟。 |
| 概率保护 | §3.4 Definition 3、Eq. (2)、§7 | 输出事件包含释放、降级、拒绝。观察者基于实际联合信道更新后验；阈值为起始风险与政策阈值的较大者。 |
| OPD 与治理 | §6 Eq. (3)、Algorithm 2、§4 | 公开状态用于在联合安全菜单中选择，随后按选定算子采样输出。锁内评估与预留，提交前复核，实际交付驱动记录更新。 |

信道图采用**构造示例**。按照 R、D、X 排列，三个秘密假设对应的条件概率行是 `(.60, .20, .20)`、`(.30, .50, .20)`、`(.25, .25, .50)`。图示观察者的先验为 `(.50, .30, .20)`，另一视图为 `(.25, .50, .25)`。A 的带宽按联合概率计算，两个版本的事件后验由归一化联合列得到，风险点为恒等增益下的最大后验。阈值示意取 0.70。这些数值只用于构造插图。

`main2.pdf` §8.6 的联合结果适用于单攻击者、有限事件。新近多主体报告的冻结正式运行未通过 H0。D1 将数值修订与历史正式结果分开记录；本轮核对时有 D1 空跑和诊断材料，正式重跑结果尚未出现。因此图中使用 **multi-recipient joint validation ongoing**。文本信道仍待验证；从记录转移到真实观察须满足 Assumption S。

参考文件：[论文](</Users/MBP/Documents/main2.pdf>) · [正式多主体报告](/Users/MBP/Exp/CogniGuard/dualfu/experiments/cogniguard_ma_dual_20261130/REPORT_MA.md) · [D1 数值修订记录](/Users/MBP/Exp/CogniGuard/dualfu/experiments/cogniguard_ma_dual_20261130/DEVIATIONS_MA.md) · [单攻击者补充分析](/Users/MBP/Exp/CogniGuard/dualfu/experiments/cogniguard_dual_followup_20261130/REPORT_FOLLOWUP.md)

## 英文图注

**Figure 2. CogniGuard overall framework.** A tutoring exchange generates internal disclosure operators for evaluation against attached policies. The shared state maintains recipient holdings, observer-specific beliefs and asset policies. CAIC tests bounded coalition coverage of protected witnesses, while probabilistic protection tests the posterior risk induced by the actual joint channel of content and governance actions. OPD compares expected utility and future opportunity within the jointly admissible menu. In the constructed example, the two operators serve the current task equally well and differ in whether the same future disclosure can be served. Governance locks the evaluation, reserves the selected output, rechecks authorisation and policy version at commit, and serves the approved output. Recorded units and observations update the shared state. The empirical joint result covers one attacker and finite events; transfer to text observations requires Assumption S.

## 源码与授权

- [绘图源码](build_redesign.py) · [矢量导出脚本](render_redesign.swift)。运行 `python3 build_redesign.py` 后，逐个运行 `swift render_redesign.swift figure2_A.svg figure2_A.pdf figure2_A.png`，将文件名替换为 `figure2_B` 或 `component_proof` 即可。
- 教师和三名学生沿用用户提供的像素图，来源是 `Pictures/svg/svg2` 下的 `cell_r3_c2.png`、`cell_r1_c6.png`、`cell_r2_c2.png` 和 `cell_r3_c4.png`。这四个角色的出版授权尚未独立核实。
- 教材、锁和手绘箭头继承现有组件。知识件、信道、后验图、状态支架和任务纸件是本轮在绘图源中编写的 SVG 路径。[视觉素材与授权登记](../visual_assets/LICENSES.md)
- 两个正文候选嵌入 Source Sans 3 与 IBM Plex Mono。对照稿额外嵌入 IBM Plex Sans。数学采用 STIX Two Math，在矢量 PDF 中嵌入子集。[Source Sans 3 OFL](fonts/SourceSans3-OFL.txt) · [IBM Plex Sans OFL](fonts/IBMPlexSans-OFL.txt) · [IBM Plex Mono OFL](fonts/IBMPlexMono-OFL.txt) · [STIX Two Math 源项目](https://github.com/stipub/stixfonts)
- 正文两版为 470 × 206.8 pt，约 2.27:1。PNG 为 3600 × 1584 px；PDF 内四个像素人物仍为位图，其余文字和形状为矢量。

## 刊用修订 r2

[修订 A](figure2_A_r2.svg)和[修订 B](figure2_B_r2.svg)移除了独立页眉及分隔线，并收紧了画布上沿。A 的联合质量流带统一使用原来的 55/97 倍宽度单位，比例关系保持一致；B 的等宽转移线由 1.8 降为 1.0 个 SVG 单位。两版为 470 × 195.05 pt，PNG 为 3600 × 1494 px。原 A、B 输出校验值与本轮开始前一致。重建命令为 `python3 build_redesign.py a-r2 b-r2`。
