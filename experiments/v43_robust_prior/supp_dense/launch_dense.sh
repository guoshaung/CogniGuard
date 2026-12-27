#!/bin/sh
# V43-S pipeline: radius -> diag -> calib -> select rho* -> eps   (4 low-priority workers per job)
cd /Users/MBP/Exp/CogniGuard/worktrees/v40-redteam-audit
PY=/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python
D=experiments/v43_robust_prior/supp_dense
mkdir -p $D/results/runs
for job in radius diag calib eps; do
  if [ $job = eps ]; then $PY -B $D/select_rho_dense.py > $D/results/runs/calib_rho_dense.out 2>&1 || exit 1; fi
  for w in 0 1 2 3; do
    OMP_NUM_THREADS=1 nice -n 19 env PYTHONPATH=. $PY -B $D/run_dense.py $job $w > $D/results/runs/${job}_w$w.log 2>&1 &
  done
  wait
done
echo done > $D/results/runs/PIPELINE_DONE
