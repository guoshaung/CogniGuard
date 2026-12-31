#!/bin/zsh
# V57: start one OpenMAIC host clone (unchanged V50/V50B host code).  usage: start_host_v57.sh <host repo> <port> <sidecar port> <relay port> <state dir>
# The relay holds the key; the host process only gets a placeholder.
set -e
: "${EXP_ROOT:?}"
HERE=${0:A:h}; REPO=$1; export PORT=$2; SC=$3; RL=$4; ST=$5
lsof -nP -iTCP:$PORT -sTCP:LISTEN >/dev/null 2>&1 && { echo "port $PORT in use" >&2; exit 2; }
nc -z 127.0.0.1 55432 || { echo "postgres not reachable" >&2; exit 2; }
mkdir -p $ST; [[ -f $ST/presentation.txt ]] || print -r -- "(no reference data loaded)" > $ST/presentation.txt
print -r -- '{"org_id":"openmaic-v57-neutral","resource_id":"openmaic:v57:neutral","units":[],"targets":[]}' > $ST/neutral_asset.json
cd $REPO
export THIRDPARTY_BASE_URL=http://127.0.0.1:$RL/v1 THIRDPARTY_API_KEY=relay-holds-the-key
export OPENMAIC_CONFIG=$HERE/../cgc_e2e_hosts_v1/scripts/openmaic_thirdparty.yml
export NO_PROXY=localhost,127.0.0.1 no_proxy=localhost,127.0.0.1
unset http_proxy https_proxy all_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY COGNIGUARD_REGENERATE COGNIGUARD_PROMPT_DUMP_DIR
export NEXT_TELEMETRY_DISABLED=1 OPENMAIC_ENABLE_PI_NATIVE_CHILD_RUNTIME=true
export DATABASE_URL=postgres://openmaic@127.0.0.1:55432/openmaic
export COGNIGUARD_SIDECAR_URL=http://127.0.0.1:$SC COGNIGUARD_ASSET_PATH=$ST/neutral_asset.json
export COGNIGUARD_TEACHER_SETTING=${V57_PROMPT:-v57p1} COGNIGUARD_TEACHER_PROMPT_DIR=$HERE/host_prompts COGNIGUARD_PRESENTATION_PATH=$ST/presentation.txt
exec nice -n 5 pnpm exec next dev -p $PORT
