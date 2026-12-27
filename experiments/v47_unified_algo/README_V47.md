# V47 unified algorithm — reproduction

Working tree: `/Users/MBP/Exp/CogniGuard/worktrees/v41-core-engine` (branch `exp/v47-unified`). No frozen files changed.

```bash
PY=/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python
cd /Users/MBP/Exp/CogniGuard/worktrees/v41-core-engine
export PYTHONPATH=.
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
$PY -B experiments/v47_unified_algo/run_v47.py
# writes results/case_*.json, results/v47_summary.csv, results/v47_results.json
```
Expected single-thread runtime ~1–2 minutes (V38 robust/H=2 dominates). Each case can be run separately:
`$PY -B experiments/v47_unified_algo/worker_v47.py v29 703001 /tmp/case.json`

Files:
- `algorithms_v47.py`: LocalPlanningEngine (H=2 receding-horizon local), finite-prior RobustLocalEngine, perturb_priors.
- `worker_v47.py`: old snapshot adapter + 8 methods + finite-prior/out-of-set robust audit.
- `run_v47.py`: five-snapshot runner/CSV/JSON.
- `REPORT_V47.md`, `INSTANCE_INTERFACE_V47.md`, `results/`.

## 30-seed pre-registered V38 pilot (739000-739029)
```bash
$PY -B experiments/v47_unified_algo/run_pilot30.py
$PY -B experiments/v47_unified_algo/analyze_pilot30.py
$PY -B experiments/v47_unified_algo/audit_local_planner.py v29 703001
$PY -B experiments/v47_unified_algo/audit_local_planner.py v38 738000
# writes results/pilot30/*, results/pilot30_summary.json, results/pilot30_rows.csv, results/planner_local_audit.json
```
