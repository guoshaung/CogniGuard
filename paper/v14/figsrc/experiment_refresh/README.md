# CogniGuard | 实验图表替换与组稿说明

以当前最新论文为准。仅提取本目录，不要合并整条分支或用 V14 覆盖新稿。review.pdf 为 8 页英文审阅样张，前三页由 preview.py 从表格抽取绘制，不是正文编译稿。直接使用三份独立的中文 LaTeX 浮动表（需 booktabs）和英文矢量图 PDF。英文稿同步翻译表头、表注，不要把预览截图贴进论文。

## 给论文编辑的指令

1. 先核对当前版本与下列数据源，如有更新或不一致，列出差异，保留最新经验证数据，不要静默覆盖。重组第五章为实验设置 → 知识重构 → 个人属性推断 → 联合保护及任务表现 → 联合合成收益 → 风险转移 → 计算开销。不要重新加 RQ 清单。先讲发现和比较，再用必要数字解释，不逐柱复述。调整段落、图表定义与首次引用的顺序，不只换编号。
2. 三张表按 table1.tex（文本重构，tab:reconstruction）、table2.tex（真实记录隐私，tab:privacy）、table3.tex（EduJoint 联合保护，tab:joint）替换原浮动环境，勿嵌套 table*。表1 NT=未测试，不是零，也不要补值；表3破折号=未报告该项配对差。表1后3行只是账本检查，表2只验证隐私组件。表3差值按未舍入配对数据，保留符号和区间。
3. 正文按顺序使用下列四图，宽度为双栏通栏。图号与表号分别由 LaTeX 自动生成，沿用原 label 或全局替换所有引用，子图用 (a)–(d)。不要把旧图的整段图注照搬；尤其修订原 (e)(f) 为 (a)(b)，删掉不存在的须线说明。总图号不烙进 PDF。对照组中文名称与表格统一。将原六联图前四面板移到补充材料，使用 cohorts.pdf。页数仍紧则将 runtime 全图移补充、正文保留一句定量结论。不要改动正式数据、模型、证明或重跑实验。
4. 对照名称仅首次括注代号：Knowledge only=K2，Privacy only=P，Independent=MOD，Label control=J1，Reconstruction control（图中 Reconstr. control）=J2，Probability control=GP-C，Absolute cap=CG-A，Relative cap=CG-B，CogniGuard=CG-C。J2 仍保护隐私，资产侧只阻止精确重构；绝对/相对上限均指资产侧。Main=A，No full result=A-NF（排除完整结果请求，非无反馈）。Overall 合并两个固定隐私阈值，pp 为百分点。
5. 中文、英文稿分别编译并检查最终 PDF：图表编号、引用、跨页、表宽、字体及补充材料链接。提供新页数、修改前后差异和需要核对的条目。未经授权不推送论文分支。

## 图注要点（精简后写入）

- repair.pdf：200 个仿真程序修复实例，各测两个阈值。资产猜中率与置信度由低于 90% 升至至少 90% 的概率；修复后通过率与初始失败程序的条件修复成功率。无反馈组未记录资产猜中率。仿真学习者不是真实学生。
- synthesis.pdf：CogniGuard 相对三种自建分离式对照的差值，共用最终认证。Separate choices=Sep-Cert（分别求解再认证），Candidate selection=Sep-Select（汇总候选择优），Candidate mixing=Sep-Mix/B4mix-same（同一选项内优化混合）。300 个种子，误差线为源表区间端点。(a,b) 在 CogniGuard 访问的相同状态比较即时效用，状态占比按访问概率加权；与同选项混合相比平均提高 0.062，12.3% 从零效用变正。(c,d) 各自多轮轨迹的描述性差异，拒绝减少按对照减本文，其余按本文减对照。多轮服务增加伴随猜中率上升，不得推断所有分离法均劣或多轮必优。
- transfer.pdf：(a) 以重构级联合控制为参照，资产猜中率降幅按参照减本文，属性猜中增益升幅按本文减参照，分别为 11.24 和 0.80 个百分点，非取绝对值。(b) 仅在资产猜中率下降的配对中统计属性变化。(c) 简化观察与完整输出。(d) 仅知识保护与无保护的独立比较，横轴为超过隐私界限的幅度，各阈值嵌套。猜中率增加不等于越界。
- runtime.pdf：每个种子及隐私阈值下一次完整策略运行的 CPU 秒数，不含下游评估，不是每轮在线延迟。主样本与无完整结果请求组在 12/24 个世界下各为 187/813、95/405 个种子。仿真修复 48/72/96 个世界各 37/155/8 个种子。† 仅 8 个种子，尾部仅供描述。两任务不可当成同一条扩展曲线。
- cohorts.pdf（补充）：主样本 1,000 个种子与独立对照样本 500 个种子，各运行两个阈值。依次为资产猜中率、属性猜中增益、信息可得性、安全服务效用乘 100；绿色情况只标识本文方法，非最优标记。

## 来源与生成
三表取自 guoshaung/CogniGuard 的 paper/eswa-v14 @ df24616，cn/sec5.tex 和 eswa-assets/export/tab_{reconstruction,privacy}.tex。联合合成 CSV 来自 v32 @ 481d8e53 的 results/formal/QJ_main_table.csv。其余四个 CSV 来自已有图包 CogniGuard_figures_handoff.zip、CogniGuard_Fig45_source.zip，非重新实验。用 Python 3、NumPy、Matplotlib、Inter 和 Liberation Serif，依次执行：

    python draw.py
    python synthesis.py
    python preview.py
    pdfunite tables.pdf repair.pdf synthesis.pdf transfer.pdf runtime.pdf cohorts.pdf review.pdf

SVG/PNG 可由脚本生成。图件为独立 PDF；本目录不是论文主工程。
