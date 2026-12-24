#!/bin/zsh
# PROTOCOL §10 stage 4: main segment, configurations not already in the v29 formal records (+ refuse-all / no-information).
cd /Users/MBP/Exp/CogniGuard/worktrees/v36-edujoint-tradeoff
PY=/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=.
nice -n 19 $PY -B experiments/v36_edujoint_tradeoff/run_v36.py --segment main --set new_only --worker $1
