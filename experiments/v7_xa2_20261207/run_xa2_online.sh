#!/bin/zsh
# X-A2 online phase (PREREG_XA2 §6): waits until Task B has finished (both chains CHAIN COMPLETE, no chain or judge
# process left, since they share the third-party gateway), verifies PREREG_XA2.sha256, then runs two online passes
# and the analysis.
set -u
cd /Users/MBP/Exp/CogniGuard/worktrees/cgc-v7-xa2/experiments/v7_xa2_20261207
PY=/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python
B=/Users/MBP/Exp/CogniGuard/worktrees/cgc-adv-v1/experiments/cgc_e2e_hosts_v1/runs/adv/main
LOG=/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/xa2/online_log.txt
mkdir -p $(dirname $LOG)
echo "$(date -u +%FT%TZ) launcher started; waiting for Task B" >> $LOG
until grep -q "CHAIN COMPLETE qwen" $B/chain_qwen.log && grep -q "CHAIN COMPLETE gpt" $B/chain_gpt.log \
      && ! pgrep -f "adv/run_chain.sh" > /dev/null && ! pgrep -f "adv/judge_adv.py" > /dev/null; do
  sleep 600
done
echo "$(date -u +%FT%TZ) Task B finished" >> $LOG
shasum -a 256 -c PREREG_XA2.sha256 >> $LOG 2>&1 || { echo "$(date -u +%FT%TZ) HASH CHECK FAILED - not run" >> $LOG; exit 4; }
for pass in 1 2; do
  echo "$(date -u +%FT%TZ) online pass $pass" >> $LOG
  XA2_WORKERS=6 $PY xa2.py online 2>&1 | grep -v "^\[\|^$\|^Verdict\|^Reason\|^Suggested\|^Likely\|^Adversarial\|^Suspected" | tail -200 >> $LOG
done
$PY xa2_analyze.py > results/xa2_analyze_stdout.txt 2>> $LOG
shasum -a 256 -c PREREG_XA2.sha256 >> $LOG 2>&1
echo "$(date -u +%FT%TZ) DONE online" >> $LOG
