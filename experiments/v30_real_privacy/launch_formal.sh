#!/bin/zsh
# v30 正式运行（作者批准后）。单个低优先级进程、单线程；CPU 预算由 run_v30.py 的账本强制（5 CPU 小时）。
cd /Users/MBP/Exp/CogniGuard/worktrees/v30-real-privacy
PY=/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python
V=experiments/v30_real_privacy
R=$V/results/formal
mkdir -p $R
L=/Users/MBP/Exp/CogniGuard/.project/raw_v30/formal_run.log
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
log() { echo "[$(date '+%F %T')] $*" >> $L; }
log "formal launch"
nice -n 19 $PY -B $V/freeze_v30.py --check >> $L 2>&1 || { log "manifest check failed"; echo "manifest mismatch" > $R/STOP; exit 2; }
nice -n 19 $PY -B -m pytest -q -p no:cacheprovider $V/tests/test_leakage.py >> $L 2>&1 || { log "tests failed"; echo "tests failed" > $R/STOP; exit 2; }
log "tests ok; full grid"
nice -n 19 $PY -B $V/run_v30.py --universe formal >> $L 2>&1 || { log "grid exit=$?"; exit 3; }
log "grid done; selected points"
nice -n 19 $PY -B $V/run_v30.py --universe formal --cells oulad:S1:main,oulad:S2:main,uci:S1:main,uci:S2:main,oulad:S1:no_withdrawn,oulad:S1:lag28,oulad:S1:svc_submitted --points $V/SELECTED_POINTS.json >> $L 2>&1 || { log "points exit=$?"; exit 3; }
for c in oulad_S1_main oulad_S2_main uci_S1_main uci_S2_main oulad_S1_no_withdrawn oulad_S1_lag28 oulad_S1_svc_submitted; do
  nice -n 19 $PY -B $V/boot_v30.py --universe formal --cell $c --B 1000 >> $L 2>&1 || log "boot $c failed"
done
nice -n 19 $PY -B $V/curves.py --universe formal >> $L 2>&1
nice -n 19 $PY -B $V/main_table.py --universe formal >> $L 2>&1
log "formal finished"
