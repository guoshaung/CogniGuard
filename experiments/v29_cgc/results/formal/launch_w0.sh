#!/bin/zsh
cd /Users/MBP/Exp/CogniGuard/worktrees/v29-cgc
echo "[$(date '+%F %T')] struct formal start" >> experiments/v29_cgc/results/formal/launch.log
nice -n 19 env PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v29_cgc/struct/struct_val.py --formal > experiments/v29_cgc/results/formal/struct_run.log 2>&1
echo "[$(date '+%F %T')] struct formal exit=$?" >> experiments/v29_cgc/results/formal/launch.log
nice -n 19 /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v29_cgc/struct/struct_analyze.py >> experiments/v29_cgc/results/formal/struct_run.log 2>&1
echo "[$(date '+%F %T')] main worker0 start" >> experiments/v29_cgc/results/formal/launch.log
nice -n 19 env PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v29_cgc/run_v29.py --formal --worker 0 > experiments/v29_cgc/results/formal/w0_stdout.log 2>&1
echo "[$(date '+%F %T')] main worker0 exit=$?" >> experiments/v29_cgc/results/formal/launch.log
