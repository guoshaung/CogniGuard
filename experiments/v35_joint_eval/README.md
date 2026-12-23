# v35 风险—服务联合评价与公平比较（事后、只读）

- 报告：`REPORT_V35_JOINT_EVAL.md`（r2 修订版）
- 三线表草案：`TABLE_DRAFTS.md`、`TABLE_DRAFTS.tex`
- 机器可读结果：`results/`（CSV/JSON，均为汇总或逐比较结果，不含原始轨迹）
- 脚本：`scripts/joint_eval.py`（全部计算）、`scripts/make_tables.py`（生成表格草案）

## 输入（只读）

| 来源 | 路径 |
|---|---|
| Sum Leaks、Agent Mosaic | 通过 `../v34_pareto_check/scripts/sumleaks_pareto.py`、`mosaic_pareto.py` 的加载函数读取本地原始判定记录 |
| EduJoint（v29） | `worktrees/v29-cgc/experiments/v29_cgc/results/formal/analysis/per_unit.csv` |
| 真实数据（v30） | `worktrees/v30-real-privacy/experiments/v30_real_privacy/results/formal/summary/MAIN_TABLE_FULL_v2.csv` 及 `<cell>_curve.csv` |
| Sep-Cert（v32） | `worktrees/v32-algorithm-enhancement/experiments/v32_algorithm_enhancement/PAPER_FINAL_V32/data/table1_joint_vs_separated.csv` |

## 复现

```bash
cd experiments/v35_joint_eval
OMP_NUM_THREADS=1 nice -n 19 ~/miniconda3/envs/bfcl/bin/python -B scripts/joint_eval.py
~/miniconda3/envs/bfcl/bin/python -B scripts/make_tables.py
```

- 无模型调用，无网络，约 1 分钟单线程。
- bootstrap：B = 10,000，随机种子 20261223。
- 全部阈值为事后敏感性分析；配对检验的地位与多重比较见报告 §2.3、§3.6、§9。
