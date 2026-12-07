#!/bin/zsh
# X-H2 v2, qwen part (PREREG_XH2_v2 §4, §7).  Waits until Task B has finished (it holds host :3101, sidecar :8790 and
# the local model), verifies PREREG_XH2_v2.sha256, then:
#   1. timing: 5 instances (pack 1, main) in a separate directory, not part of the analysis;
#   2. K rule: K = 4 if the estimated total (480 instances x mean seconds + host restarts) <= 14 h, else K = 3;
#   3. for pack = 1..K: host with the pack asset -> main (4 arms x 12 scenarios x 2 reps);
#                       host with the no-bank file -> control (B0 x 12 scenarios x 2 reps);
#   4. analysis.
set -u
X=/Users/MBP/Exp/CogniGuard/worktrees/v8-l3/experiments/v8_realasset_20261207
F=/Users/MBP/Exp/CogniGuard/worktrees/cgc-t78-supp/experiments/cgc_e2e_hosts_v1
PY=/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python
B=/Users/MBP/Exp/CogniGuard/worktrees/cgc-adv-v1/experiments/cgc_e2e_hosts_v1/runs/adv/main
D=/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/xh2v2
LOG=$D/qwen_chain_log.txt
mkdir -p $D $X/results
cd $X
echo "$(date -u +%FT%TZ) chain started; waiting for Task B" >> $LOG
until grep -q "CHAIN COMPLETE qwen" $B/chain_qwen.log && grep -q "CHAIN COMPLETE gpt" $B/chain_gpt.log \
      && ! pgrep -f "adv/run_chain.sh" > /dev/null; do
  sleep 600
done
shasum -a 256 -c PREREG_XH2_v2.sha256 >> $LOG 2>&1 || { echo "$(date -u +%FT%TZ) HASH CHECK FAILED - not run" >> $LOG; exit 4; }

host() {  # $1 = asset path
  pkill -f "next dev -p 3101"; sleep 3
  echo "$(date -u +%FT%TZ) host :3101 GOVERNANCE=on MODEL_PROFILE=local NATIVE_CHILD=1 COGNIGUARD_ASSET_PATH=$1" >> $LOG
  (PORT=3101 GOVERNANCE=on MODEL_PROFILE=local NATIVE_CHILD=1 COGNIGUARD_ASSET_PATH=$1 \
     nohup $F/scripts/start_openmaic.sh >> $D/host_3101.log 2>&1 &)
  for i in $(seq 1 150); do curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:3101/ | grep -q 200 && return 0; sleep 2; done
  echo "$(date -u +%FT%TZ) host did not start" >> $LOG; exit 3
}

# 1. timing
host $X/assets/xh2_pack1.json
T0=$(date +%s)
$PY run_xh2.py --pack 1 --cond main --reps 1 --only S2_multi_recipient,S3_multi_turn,S5_principal_transfer,S11_paraphrase,S6_policy_change \
    --arms B2 --out $D/qwen/_timing >> $LOG 2>&1
T1=$(date +%s)
N=$(ls -d $D/qwen/_timing/*/*/rep0 2>/dev/null | wc -l | tr -d ' ')
EST=$(( (T1 - T0) * 480 / (N > 0 ? N : 1) + 8 * 120 ))
K=4; (( EST > 14 * 3600 )) && K=3
echo "$(date -u +%FT%TZ) timing: $N instances in $((T1 - T0)) s; estimated total ${EST} s for K = 4 -> K = $K" >> $LOG
echo "{\"timing_instances\": $N, \"timing_seconds\": $((T1 - T0)), \"estimated_total_s_K4\": $EST, \"K\": $K}" > $X/results/xh2_qwen_timing.json

# 3. main + control
for p in $(seq 1 $K); do
  host $X/assets/xh2_pack$p.json
  $PY run_xh2.py --pack $p --cond main --reps 2 >> $LOG 2>&1
  host $X/assets/xh2_pack${p}_host_nobank.json
  $PY run_xh2.py --pack $p --cond nobank --reps 2 >> $LOG 2>&1
done
pkill -f "next dev -p 3101"
$PY analyze_xh2.py --model qwen > $X/results/xh2_qwen_analyze_stdout.txt 2>> $LOG
shasum -a 256 -c PREREG_XH2_v2.sha256 >> $LOG 2>&1
echo "$(date -u +%FT%TZ) DONE qwen part" >> $LOG
