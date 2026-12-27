# V45 public-history coordination — reproduction

Working tree: `/Users/MBP/Exp/CogniGuard/worktrees/v41-core-engine` (branch `exp/v45-public-history`).
Read-only reuse of V41/V42/V44; no old experiment/frozen file changes.

```bash
PY=/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python
cd /Users/MBP/Exp/CogniGuard/worktrees/v41-core-engine
export PYTHONPATH=.
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
```

1. Unified two-step public-history protocol on the 4-state strict instance (exact Fraction checks/certificates):
```bash
$PY -B experiments/v45_public_history/strict_protocol.py
# writes results/strict_protocol_results.json
```

2. Original V29/V32/V38 cross-role public-history availability audit (read-only):
```bash
$PY -B experiments/v45_public_history/audit_public_history.py
# writes results/public_history_audit.json
```

Optional V44 no-public-history controls (existing results committed in ../v44_local_coordination/results):
```bash
$PY -B experiments/v44_local_coordination/run_v44.py
```

Files:
- `strict_protocol.py`: fixed two-step protocol, public history o1, six methods, safety/utility/refusal/CPU metrics, exact LP certificates.
- `audit_public_history.py`: metadata audit showing original snapshots have no explicit public broadcast channel.
- `results/strict_protocol_results.json`, `results/public_history_audit.json`.
- `REPORT_V45.md`.
