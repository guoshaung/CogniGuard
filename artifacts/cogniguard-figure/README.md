# CogniGuard 论文绘图素材包

来自 Gemini Antigravity 的 `cogniguard-figure` 工作目录。保留预览图、论文图的导出和编辑版本、绘图源码、共用组件及授权说明。

| 内容 | PNG 预览 | 矢量 PDF |
| --- | --- | --- |
| 视觉样式表 | [PNG](visual_style_sheet.png) | [PDF](visual_style_sheet.pdf) |
| Figure 1 · 课堂与问题动机 | [PNG](figure1_problem/figure1_classroom.png) | [PDF](figure1_problem/figure1_classroom.pdf) |
| Figure 2 · CogniGuard 总体框架 | [PNG](figure2_redesign/figure2_print.png) | [PDF](figure2_redesign/figure2_print.pdf) |
| Figure 3 · CAIC | [PNG](figures3_5/figure3_caic.png) | [PDF](figures3_5/figure3_caic.pdf) |
| Figure 4 · OPD 机制 | [PNG](figure4_opd/figure4_opd_mechanism.png) | [PDF](figure4_opd/figure4_opd_mechanism.pdf) |
| Figure 5 · 概率保护与认证 | [PNG](figures3_5/figure5_protection_clean.png) | [PDF](figures3_5/figure5_protection_clean.pdf) |

## 绘图交接

- 先完善了视觉样式表，再制作 Figure 2。角色使用用户提供的像素素材。知识状态用账本和知识碎片表示，箭头、消息气泡和虚线边框作为可复用组件。
- Figure 2 依据当时提供的 `main2.pdf`。组合保护和概率保护分别约束候选披露机制，OPD 比较后续服务机会。原版和重绘版保留在各自目录，取舍见 [Figure 2 设计记录](figure2_redesign/DESIGN_REVIEW.md)。
- Figure 1 的课堂版用场景解释组合重构、概率推断和披露选择，示例口径见 [Figure 1 来源说明](figure1_problem/figure1_classroom_sources.md)。Figure 4 有机制版和其他备选版。Figure 5 最后讨论的是 `figure5_protection_clean`，在同一张图中使用淡紫、淡黄和淡蓝，填色区用对应的深色描边，保留细线消息时序图。
- 后续编辑可从各子目录的 SVG 和 `build_*.py` 开始。部分早期脚本和 HTML 预览沿用原机器的路径，引用包外素材时需要重新指定路径。已经导出的 PNG、PDF 和便携版 SVG 可直接打开。
- 字体、图标和角色的来源见 [素材授权记录](visual_assets/LICENSES.md)。用户提供的角色精灵的独立出版授权尚未核验。
