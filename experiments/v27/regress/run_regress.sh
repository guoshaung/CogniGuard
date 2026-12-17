#!/bin/zsh
# REGRESS_PROTOCOL S2–S4 启动器（只在主会话确认加速版已验证之后运行）。
#   用法（工作树根目录 /Users/MBP/Exp/CogniGuard/worktrees/v27-scale）：
#     zsh experiments/v27/regress/run_regress.sh [procs<=4] [families...]
#   默认：procs = 4，families = g5 ds d1（顺序执行；G5 先跑，是 DS 的子集，用于 J1 早期判定）。
#   断点续跑：重复执行同一命令即可，已完成的 (family, seed, tau, method) 会被跳过。
#   进度：  PYTHONPATH=. <venv>/bin/python -B experiments/v27/regress/s1_runner.py status
#           tail -f experiments/v27/regress/results/run_regress_<family>.log
#   停止：  kill $(cat experiments/v27/regress/results/run_regress.pid)
set -u
ROOT=/Users/MBP/Exp/CogniGuard/worktrees/v27-scale
PY=/Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python
RES=$ROOT/experiments/v27/regress/results
PROCS=${1:-4}
shift 2>/dev/null
FAMS=(${@:-g5 ds d1})
if (( PROCS > 4 )); then PROCS=4; fi
mkdir -p $RES
cd $ROOT
nohup zsh -c "
  for f in ${FAMS[*]}; do
    echo \"=== \$(date '+%F %T') start \$f procs=$PROCS\" >> $RES/run_regress_\$f.log
    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. $PY -B experiments/v27/regress/s1_runner.py run \$f $PROCS fast >> $RES/run_regress_\$f.log 2>&1
    echo \"=== \$(date '+%F %T') end \$f rc=\$?\" >> $RES/run_regress_\$f.log
  done
" > $RES/run_regress_driver.log 2>&1 &
echo $! > $RES/run_regress.pid
echo "started pid $(cat $RES/run_regress.pid); families: ${FAMS[*]}; procs: $PROCS; logs: $RES/run_regress_<family>.log"
