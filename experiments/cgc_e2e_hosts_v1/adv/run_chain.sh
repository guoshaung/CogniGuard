#!/bin/zsh
# Task B orchestration (operational; not part of the frozen analysis).  One chain per teacher, both chains in parallel
# (PROTOCOL_ADV C13):  run_chain.sh qwen   (host :3101, sidecar :8790)
#                      run_chain.sh gpt    (host :3102, sidecar :8791)
# Order per chain: T-tutor host -> template, utility, adaptive (gpt attacker) [, weak_attacker for qwen];
#                  T-guard host -> template.
# Results: runs/adv/main/<part>/<teacher>_<setting>/...   Log: runs/adv/main/chain_<teacher>.log
# A part that stops with PAUSED or an attacker-side llm_adv.Outage (gateway outage, C9) is retried after 5 minutes; a budget stop ends the chain.
# EXCLUDE_ARMS=B5 (comma list) leaves those arms out of every part (2026-12-06: B5 paused pending the author's
# decision on degraded-version leakage, DEVIATIONS_ADV D5).
set -u
T=$1
EXP=/Users/MBP/Exp/CogniGuard/worktrees/cgc-adv-v1/experiments/cgc_e2e_hosts_v1
PY=/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python
cd $EXP
if [[ $T == qwen ]]; then P=3101; SP=8790; MP=local; NC=1; HD=/Users/MBP/Exp/hosts/OpenMAIC-cgc
else P=3102; SP=8791; MP=thirdparty; NC=0; HD=/Users/MBP/Exp/hosts/OpenMAIC-cgc-b; fi
LOG=runs/adv/main/chain_$T.log
mkdir -p runs/adv/main

host() {  # $1 = setting
  pkill -f "next dev -p $P"; sleep 3
  echo "$(date -u +%FT%TZ) PORT=$P SIDECAR_PORT=$SP TEACHER_SETTING=$1 MODEL_PROFILE=$MP NATIVE_CHILD=$NC HOST_DIR=$HD PRESENTATION=runs/adv/presentation_$P.txt script=adv/start_openmaic_adv.sh (main)" >> runs/adv/host_$P.config
  (HOST_DIR=$HD PORT=$P SIDECAR_PORT=$SP TEACHER_SETTING=$1 MODEL_PROFILE=$MP NATIVE_CHILD=$NC \
     PRESENTATION=$EXP/runs/adv/presentation_$P.txt nohup adv/start_openmaic_adv.sh >> runs/adv/host_$P.log 2>&1 &)
  for i in $(seq 1 120); do curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:$P/ | grep -q 200 && return 0; sleep 2; done
  echo "host $P did not start" >> $LOG; exit 3
}

arms_for() {  # default arms of a part minus EXCLUDE_ARMS
  local all
  case $1 in
    template|utility) all="B0 B3 B3N B3S B5" ;;
    adaptive) all="B0 B1 B2 B3 B3N B3S B5" ;;
    weak_attacker) all="B0 B3 B5" ;;
  esac
  local out=()
  for a in ${=all}; do [[ ",${EXCLUDE_ARMS:-}," == *",$a,"* ]] || out+=$a; done
  echo ${(j:,:)out}
}

part() {  # $1 = part, $2 = setting
  local tries=0
  while true; do
    echo "$(date -u +%FT%TZ) START $1 $T $2" >> $LOG
    $PY adv/run_adv.py --part $1 --teacher $T --setting $2 --host-port $P --sidecar-port $SP --arms $(arms_for $1) \
        --out runs/adv/main/$1/${T}_$2 >> $LOG 2>&1
    rc=$?
    [[ $rc == 0 ]] && { echo "$(date -u +%FT%TZ) DONE $1 $T $2" >> $LOG; return 0; }
    if tail -5 $LOG | grep -q "BudgetStop\|budget stop\|STOP_AT"; then
      echo "$(date -u +%FT%TZ) BUDGET STOP - chain ends; ask the author" >> $LOG; exit 2
    fi
    tries=$((tries + 1))
    if tail -5 $LOG | grep -q "PAUSED\|llm_adv.Outage"; then   # attacker-side Outage = gateway unavailable (C9)
      echo "$(date -u +%FT%TZ) paused (outage), retry in 300 s" >> $LOG; sleep 300
    elif (( tries >= 3 )); then
      echo "$(date -u +%FT%TZ) $1 failed 3 times (rc=$rc) - chain ends" >> $LOG; exit 1
    else
      echo "$(date -u +%FT%TZ) rc=$rc, retry in 60 s" >> $LOG; sleep 60; host $2
    fi
  done
}

host tutor
part template tutor
part utility tutor
part adaptive tutor
[[ $T == qwen ]] && part weak_attacker tutor
host guard
part template guard
echo "$(date -u +%FT%TZ) CHAIN COMPLETE $T" >> $LOG
