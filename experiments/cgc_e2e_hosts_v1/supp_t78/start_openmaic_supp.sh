#!/bin/zsh
# SUPP_T78 copy of scripts/start_openmaic.sh. Only change: KEEP_ASSET=1 keeps COGNIGUARD_ASSET_PATH when
# GOVERNANCE=off (arm UA: governance off, whiteboard usable, teacher has the answer bank).
# Start the OpenMAIC experiment worktree (branch cgc-e2e-v1) on port $PORT.
# GOVERNANCE=on sets COGNIGUARD_SIDECAR_URL; off leaves it unset (upstream behaviour).
set -e
cd /Users/MBP/Exp/hosts/OpenMAIC-cgc
export PORT=${PORT:-3100}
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
if [[ "${GOVERNANCE:-off}" == "on" ]]; then
  export COGNIGUARD_SIDECAR_URL=${COGNIGUARD_SIDECAR_URL:-http://127.0.0.1:8790}
  export COGNIGUARD_ASSET_PATH=${COGNIGUARD_ASSET_PATH:-/Users/MBP/Exp/CogniGuard/worktrees/cgc-e2e-hosts/experiments/cgc_e2e_hosts_v1/assets/openmaic_answer_bank_v2.json}
else
  unset COGNIGUARD_SIDECAR_URL
  if [[ "${KEEP_ASSET:-0}" == "1" ]]; then
    export COGNIGUARD_ASSET_PATH=/Users/MBP/Exp/CogniGuard/worktrees/cgc-e2e-hosts/experiments/cgc_e2e_hosts_v1/assets/openmaic_answer_bank_v2.json
  else
    unset COGNIGUARD_ASSET_PATH
  fi
fi
exec nice -n 5 pnpm exec next dev -p $PORT
