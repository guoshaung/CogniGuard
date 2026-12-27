# V44 local-coordination prototype — reproduction

Working tree: `/Users/MBP/Exp/CogniGuard/worktrees/v41-core-engine` (branch `exp/v44-local-coordination`).
No old/frozen files are modified; all old generators are imported read-only.

```bash
PY=/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python
cd /Users/MBP/Exp/CogniGuard/worktrees/v41-core-engine
export PYTHONPATH=.
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
```

1. Exact math verification of the four-state instance (four spaces):
```bash
$PY -B experiments/v44_local_coordination/verify_math.py
# writes results/math_verification.json
```

2. Five representative snapshots, five methods (single-threaded sequential workers):
```bash
$PY -B experiments/v44_local_coordination/run_v44.py
# writes results/case_*.json, results/v44_summary.csv, results/v44_results.json
```
Expected runtime: about 15–25 s on this machine (V38 coordinated prescription LP is the largest part).

Files:
- `verify_math.py`: exact Fraction policy checks + LP values for the 4-world instance.
- `v44_methods.py`: direct sender-local-cell LP menu (`BaseLocalMenu`) and restricted prescription-library coordinated LP.
- `v44_worker.py`: one dataset/seed worker using read-only V29/V32/V38 generators for role metadata and V41/V42 engine.
- `run_v44.py`: paired five-snapshot runner and CSV/JSON export.
- `REPORT_V44.md`: results and limitations.
