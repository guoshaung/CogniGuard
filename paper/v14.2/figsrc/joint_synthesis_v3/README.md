# Joint synthesis — Figure V3
Insert the PDF at full text width with figure* in the experimental comparison, before the discussion of multi-round trade-offs. No figure number is hardcoded. Rebuild: Python 3, matplotlib, numpy and Inter Regular/Bold; run python plot.py.
Source: guoshaung/CogniGuard @481d8e53, experiments/v32_algorithm_enhancement/results/formal/QJ_main_table.csv. Use the CSV, not rounded report text.
These are internal ablations, not published external algorithms. All use the same final-channel certification.
- Sep-Cert = SEP-Cert: check the knowledge-only and privacy-only choices in the prescribed fallback order.
- Sep-Select = SEP-Select: choose the highest-utility certified candidate from the pooled menus.
- Sep-Mix = B4mix-same: optimize a certified mixture within each option, including the min-combination candidate. Not B4mix-cross.

Suggested caption:
Joint synthesis versus separate policy design. (a) Immediate utility gain at matched states visited by CG-C. (b) Visit-weighted shares of states where CG-C improves utility or raises it from zero to a positive value. (c–d) Service and inference differences on each policy’s own multi-round trajectories. Differences are CG-C minus baseline, except that refusal reduction reverses the sign. Error bars show 95% intervals; pp denotes percentage points.

中文图注：联合合成与分离策略设计的比较。（a）在 CG-C 访问的相同状态下，即时效用的增量。（b）按访问概率加权，效用提高及从零升至正值的状态占比。（c–d）各方法沿自身交互轨迹运行时的服务与推断差异。除拒绝率降幅按基线减 CG-C 计算外，差值均为 CG-C 减基线。误差线表示 95% 区间，pp 表示百分点。

300 paired seeds; 299 for cumulative task utility. Pooled estimates average the two thresholds per seed. Intervals use conservative one-sided 97.5% endpoints. Versus Sep-Mix, +0.0623 immediate utility; zero-to-positive share 12.3%, not a refusal-rate change. In the multi-round comparison, asset and attribute guessing success also increase. Do not claim universal dominance.
