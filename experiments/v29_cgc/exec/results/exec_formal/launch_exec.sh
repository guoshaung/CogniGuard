#!/bin/zsh
cd /Users/MBP/Exp/CogniGuard/worktrees/v29-cgc
L=experiments/v29_cgc/exec/results/exec_formal/launch.log
echo "[$(date '+%F %T')] exec launcher waiting for v29 main experiment" >> $L
sleep 600
while pgrep -f "run_v29.py --formal" >/dev/null || pgrep -f "launch_w0.sh" >/dev/null; do sleep 300; done
if [ -f experiments/v29_cgc/results/formal/STOP ]; then echo "[$(date '+%F %T')] main STOP present -> exec NOT started" >> $L; exit 0; fi
echo "[$(date '+%F %T')] main finished; running analyze_v29" >> $L
nice -n 19 /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v29_cgc/analyze_v29.py --tag formal > experiments/v29_cgc/results/formal/analyze_stdout.log 2>&1
echo "[$(date '+%F %T')] analyze_v29 exit=$?; starting exec formal worker0" >> $L
nice -n 19 env PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v29_cgc/exec/run_exec.py --formal --worker 0 > experiments/v29_cgc/exec/results/exec_formal/w0_stdout.log 2>&1
echo "[$(date '+%F %T')] exec worker0 exit=$?" >> $L
if [ ! -f experiments/v29_cgc/exec/results/exec_formal/STOP ]; then nice -n 19 /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v29_cgc/exec/analyze_exec.py --tag exec_formal > experiments/v29_cgc/exec/results/exec_formal/analyze_stdout.log 2>&1; echo "[$(date '+%F %T')] analyze_exec exit=$?" >> $L; fi
