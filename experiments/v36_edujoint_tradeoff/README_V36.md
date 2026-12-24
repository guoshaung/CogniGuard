# v36 EduJoint 风险—服务权衡（补充实验）

- 协议：`PROTOCOL_V36.md`（冻结，sha256 见 `PROTOCOL_V36.sha256`，清单 `FREEZE_MANIFEST_V36.json`）；种子登记 `SEED_REGISTRATION_V36.md`；偏离 `DEVIATIONS_V36.md`。
- 报告：`REPORT_V36_EDUJOINT_TRADEOFF.md`。表格草案：`results/analysis/TABLES_V36.md/.tex`；图草案：`results/analysis/fig4_tradeoff.svg`。

## 复现（仓库根目录，单线程，低优先级）

```
PY=/path/to/venv/bin/python; export PYTHONPATH=. OMP_NUM_THREADS=1
# 运行（各 4 个 worker）：
experiments/v36_edujoint_tradeoff/launch_stage1.sh <w>     # 复现审计 + 选择段
python experiments/v36_edujoint_tradeoff/gate_stage2.py   # 主队列成本门控
experiments/v36_edujoint_tradeoff/launch_stage2.sh <w>     # 主队列（20 CPU 小时处停止）
experiments/v36_edujoint_tradeoff/launch_stage2b.sh <w>    # 续跑（D1，上限 22.5 CPU 小时）
# 仅从已提交的记录复现分析：先解压逐单元记录
for f in experiments/v36_edujoint_tradeoff/results/runs/{repro,sel,main}/units_w*.jsonl.gz; do gunzip -k "$f"; done
$PY -B experiments/v36_edujoint_tradeoff/analyze_v36.py      # 需要 v29 正式记录（worktrees/v29-cgc）
$PY -B experiments/v36_edujoint_tradeoff/make_outputs_v36.py # 只排版
```

逐单元记录是符号模拟的指标行，不含对话、画像或模型调用；为控制仓库体积以 gzip 提交。`results/debug_pilot_analysis/` 与 `claims/` 目录不提交。
