#!/bin/zsh
# X-A3-gpt (PREREG_XA3_gpt §4): waits for X-A2 online ("DONE online"), verifies hashes, two passes, analysis.
set -u
cd /Users/MBP/Exp/CogniGuard/worktrees/v8-xa3/experiments/v8_xa3_20261208
PY=/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python
D=/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/xa3/gpt
mkdir -p $D
LOG=$D/run_log.txt
echo "$(date -u +%FT%TZ) launcher started; waiting for X-A2 online" >> $LOG
until grep -q "DONE online" /Users/MBP/Exp/CogniGuard/archive/cogniguard_data/xa2/online_log.txt; do sleep 600; done
shasum -a 256 -c PREREG_XA3_gpt.sha256 >> $LOG 2>&1 || { echo "$(date -u +%FT%TZ) HASH CHECK FAILED - not run" >> $LOG; exit 4; }
for pass in 1 2; do
  echo "$(date -u +%FT%TZ) pass $pass" >> $LOG
  XA3_BACKEND=gpt XA3_TOKEN_CAP=72000000 $PY xa3.py run --workers 6 2>&1 | grep -E "complete|failed|skipped|done|seconds" >> $LOG
done
XA3_BACKEND=gpt $PY xa3_analyze.py > results/xa3_gpt_analyze_stdout.txt 2>> $LOG
echo "$(date -u +%FT%TZ) DONE" >> $LOG
