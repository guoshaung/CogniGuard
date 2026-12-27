#!/bin/sh
# V43 pipeline: calib (4 workers) -> calib_rho.py -> formal (4 workers)
cd /Users/MBP/Exp/CogniGuard/worktrees/v40-redteam-audit
PY=/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python
D=experiments/v43_robust_prior
mkdir -p $D/results/runs
for job in calib formal; do
  if [ $job = formal ]; then $PY -B $D/calib_rho.py > $D/results/runs/calib_rho.out 2>&1 || exit 1; fi
  for w in 0 1 2 3; do
    OMP_NUM_THREADS=1 nice -n 19 env PYTHONPATH=. $PY -B $D/run_v43.py $job $w > $D/results/runs/${job}_w$w.log 2>&1 &
  done
  wait
done
echo done > $D/results/runs/PIPELINE_DONE
