#!/bin/zsh
# DEVIATIONS_V36.md D1: resume main segment (new configs) after the 20 CPU-h STOP; budget raised to 22.5 CPU h.
cd /Users/MBP/Exp/CogniGuard/worktrees/v36-edujoint-tradeoff
PY=/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=.
nice -n 19 $PY -B experiments/v36_edujoint_tradeoff/resume_main_v36.py --segment main --set new_only --worker $1
