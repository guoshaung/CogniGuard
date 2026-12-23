# V33 | 表1与补充材料（论文集成请先读 HANDOFF.md）
来源：guoshaung/CogniGuard，exp/v35-public-bench-audit，31088d99，experiments/v35_public_bench_audit/phase3/tables/table1_final.csv 及同阶段 PAPER_HANDOFF_V35_FINAL.md。只读使用正式汇总，未采用 B_prov 事后回放。
审阅顺序：英文主表、英文补表、英文区间、中文主表、中文补表、中文区间。表号均为局部示意。正式稿选单一语种，主文用 main，补充材料用 full、mosaic 和 intervals，使用 booktabs 和 xcolor，中文须支持中文排版。运行 python build.py 重新生成表格；XeLaTeX 编译 proof.tex 需要 Liberation Serif 和 Noto Serif CJK SC，pdflatex 编译 twocolumn.tex 可检查 178 mm 双栏跨栏。
表1与补表分别按各自展示的保护配置加粗最优值。单次拦截对照在补表中泄露率更低。角标相对无保护，先相减再四舍五入，单位为百分点。表1下部按良性服务下限筛选已有点，再取最低泄露；补表S1反向筛选。阈值不是统计置信界或预注册目标，不能把重复门槛当作独立胜场。4个账本数值0.68/1.35均为观测值，未证明低于某个总体风险。S2仅列已测九种配置，准确率要求放行且作答且正确。
正文建议：在已测配置中，当良性请求的事实完整保留率要求为90%时，两种联盟规模下的最低观测泄露率均为0.68%。当要求提高到95%时，二人场景仍由全局账本达到0.68%，而三人场景中联盟和全局账本均未达到服务要求。Agent Mosaic上，全局账本的泄露率为5.23%，良性问答准确率为52.61%，说明限制组合披露也可能阻断正常任务。
均值按原分母复核计数，差值相对无保护，先相减再保留两位，区间直接使用 CSV；未新增实验。
