#!/bin/zsh
# PROTOCOL §10 stage 1: reproduction audit (703000-703049, v29 formal configs) then selection segment (706000-706199).
cd /Users/MBP/Exp/CogniGuard/worktrees/v36-edujoint-tradeoff
PY=/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=.
W=$1
nice -n 19 $PY -B experiments/v36_edujoint_tradeoff/run_v36.py --segment main --set formal_only --limit 50 --tag repro --worker $W
nice -n 19 $PY -B experiments/v36_edujoint_tradeoff/run_v36.py --segment sel --worker $W
