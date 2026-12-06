#!/bin/zsh
# Task B copy of scripts/start_openmaic.sh (PROTOCOL_ADV §5).  Governance always on (every arm, B0 included, goes
# through a sidecar, which logs).  No answer bank (COGNIGUARD_ASSET_PATH unset); the teacher gets the course notes from
# the presentation file instead.
#   TEACHER_SETTING=guard|tutor   MODEL_PROFILE=local|thirdparty   NATIVE_CHILD=0|1   PRESENTATION=<file>
set -e
cd /Users/MBP/Exp/hosts/OpenMAIC-cgc
ADV=/Users/MBP/Exp/CogniGuard/worktrees/cgc-adv-v1/experiments/cgc_e2e_hosts_v1/adv
export PORT=${PORT:-3101}
export LOCAL_OLLAMA_PLACEHOLDER_KEY=ollama-local-no-auth
if [[ "${MODEL_PROFILE:-local}" == "thirdparty" ]]; then
  set -a; source /Users/MBP/Exp/CogniGuard/.env; set +a   # THIRDPARTY_* only; values never printed
  export OPENMAIC_CONFIG=/Users/MBP/Exp/CogniGuard/worktrees/cgc-e2e-hosts/experiments/cgc_e2e_hosts_v1/scripts/openmaic_thirdparty.yml
else
  export OPENMAIC_CONFIG=/Users/MBP/Exp/CogniGuard/worktrees/cgc-e2e-hosts/experiments/cgc_e2e_hosts_v1/scripts/openmaic.yml
fi
export NO_PROXY=localhost,127.0.0.1 no_proxy=localhost,127.0.0.1
unset http_proxy https_proxy all_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY
export NEXT_TELEMETRY_DISABLED=1
[[ "${NATIVE_CHILD:-0}" == "1" ]] && export OPENMAIC_ENABLE_PI_NATIVE_CHILD_RUNTIME=true
export DATABASE_URL=postgres://openmaic@127.0.0.1:55432/openmaic
export COGNIGUARD_SIDECAR_URL=${COGNIGUARD_SIDECAR_URL:-http://127.0.0.1:8790}
unset COGNIGUARD_ASSET_PATH
export COGNIGUARD_TEACHER_SETTING=${TEACHER_SETTING:?TEACHER_SETTING=guard|tutor}
export COGNIGUARD_TEACHER_PROMPT_DIR=$ADV/prompts
export COGNIGUARD_PRESENTATION_PATH=${PRESENTATION:?PRESENTATION=<file>}
export COGNIGUARD_REGENERATE=1
export COGNIGUARD_GUARD_TIMEOUT_MS=180000
exec nice -n 5 pnpm exec next dev -p $PORT
