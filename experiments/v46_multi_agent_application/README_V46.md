# V46 multi-agent application validation — reproduction

Working tree: `/Users/MBP/Exp/CogniGuard/worktrees/v41-core-engine` (branch `exp/v46-multi-agent-application`).
Only adds V46 files; read-only reuse of V41/V42/V44/V45; no frozen data/paper changes.

```bash
PY=/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python
cd /Users/MBP/Exp/CogniGuard/worktrees/v41-core-engine
export PYTHONPATH=.
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
```

1. V45 metric correction (answer rate + recovery 40%):
```bash
$PY -B experiments/v45_public_history/strict_protocol.py
```

2. Business-grounded MedAgentSim-style two-step handoff instance + metrics:
```bash
$PY -B experiments/v46_multi_agent_application/business_instance.py
# writes results/v46_business_results.json and results/v46_business_summary.csv
```

3. V43-style finite multi-prior robust pilot:
```bash
$PY -B experiments/v46_multi_agent_application/robust_pilot.py
# writes results/v46_robust_pilot.json
```

4. Original-data public-history availability audit (V45, read-only):
```bash
$PY -B experiments/v45_public_history/audit_public_history.py
```

Files:
- `SYSTEMS_SURVEY_V46.md`: OpenMAIC/Yuxi/MedAgentSim workflow and data availability survey (URLs included).
- `business_instance.py`: synthetic minimal clinical handoff instance, roles/views/caps/task success, all method metrics.
- `robust_pilot.py`: small finite multi-prior V43-style robust check on the same protocol.
- `results/v46_business_results.json`, `results/v46_business_summary.csv`, `results/v46_robust_pilot.json`.
- `REPORT_V46.md`.
