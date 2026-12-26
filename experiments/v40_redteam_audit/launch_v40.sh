#!/bin/zsh
# PROTOCOL_V40.md: one low-priority worker; jobs in order (each exits when its tasks are claimed or its budget is hit).
cd /Users/MBP/Exp/CogniGuard/worktrees/v40-redteam-audit
PY=/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=.
for job in beta_repro misspec beta nu; do
  nice -n 19 $PY -B experiments/v40_redteam_audit/run_v40.py --job $job --worker $1
done
