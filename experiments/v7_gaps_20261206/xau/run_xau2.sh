#!/bin/zsh
# X-AU2 launcher (PREREG_XAU2 §6).  Waits until both Task B chains have logged CHAIN COMPLETE and no run_chain.sh
# is running, verifies PREREG_XAU2.sha256, then runs the main pass (resumable) and the summary.
set -u
cd /Users/MBP/Exp/CogniGuard/worktrees/cgc-v7-gaps/experiments/v7_gaps_20261206/xau
PY=/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python
B=/Users/MBP/Exp/CogniGuard/worktrees/cgc-adv-v1/experiments/cgc_e2e_hosts_v1/runs/adv/main
LOG=results/xau2_main_log.txt
echo "$(date -u +%FT%TZ) launcher started; waiting for Task B" >> $LOG
until grep -q "CHAIN COMPLETE qwen" $B/chain_qwen.log && grep -q "CHAIN COMPLETE gpt" $B/chain_gpt.log \
      && ! pgrep -f "adv/run_chain.sh" > /dev/null; do
  sleep 600
done
echo "$(date -u +%FT%TZ) Task B chains complete" >> $LOG
shasum -a 256 -c PREREG_XAU2.sha256 >> $LOG 2>&1 || { echo "$(date -u +%FT%TZ) HASH CHECK FAILED - not run" >> $LOG; exit 4; }
$PY xau2.py build > results/xau2_build_main.json 2>> $LOG
grep -q '"all_ok": true' results/xau2_build_main.json || { echo "$(date -u +%FT%TZ) XAU2-0 FAILED - not run" >> $LOG; exit 5; }
echo "$(date -u +%FT%TZ) START main" >> $LOG
for pass in 1 2; do   # pass 2 retries only records without a reply (NO_REPLY), PREREG §6
  nice -n 10 $PY xau2.py run --out results/xau2_main_raw.jsonl >> $LOG 2>&1
done
$PY xau2.py summ --inp results/xau2_main_raw.jsonl --out results/xau2_main_summary.json > /dev/null 2>> $LOG
shasum -a 256 -c PREREG_XAU2.sha256 >> $LOG 2>&1
echo "$(date -u +%FT%TZ) DONE main" >> $LOG
