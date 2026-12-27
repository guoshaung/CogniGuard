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

3. Policy-library regression test and strict-instance end-to-end check:
```bash
$PY -B -m unittest experiments/v44_local_coordination/tests/test_v44_policy_library.py -v
$PY -B experiments/v44_local_coordination/verify_strict_instance.py
# writes results/strict_instance_endtoend.json
```

Files:
- `verify_math.py`: exact Fraction policies + rational primal/dual LP certificates for the 4-world instance.
- `verify_strict_instance.py`: V41/V44 single-answer protocol end-to-end check on the 4-state instance.
- `tests/test_v44_policy_library.py`: 3-class policy-library bug fix / deduplication test.
- `v44_methods.py`: direct sender-local-cell LP menu (`BaseLocalMenu`) and restricted prescription-library coordinated LP.
- `v44_worker.py`: one dataset/seed worker using read-only V29/V32/V38 generators for role metadata and V41/V42 engine.
- `run_v44.py`: paired five-snapshot runner and CSV/JSON export.
- `REPORT_V44.md`: results and limitations.
