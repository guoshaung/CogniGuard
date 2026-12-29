#!/bin/zsh
# V50b copy of ../openmaic/start_host_v50.sh with the one-rewrite switch ON.
# V50 batch 1: start the OpenMAIC-cgc host (read-only use of $EXP_ROOT/hosts/OpenMAIC-cgc) on port 3102,
# governance ON (sidecar on 8791), native Child runtime.
#
# Per-case instructor knowledge: COGNIGUARD_ASSET_PATH points at neutral_asset.json (no units; the host caches it
# once per process).  The case's reference data is written by run_v50_openmaic.py into COGNIGUARD_PRESENTATION_PATH
# before each case; governance.ts teacherNotesSection re-reads that file and the header
# host_prompts/teacher_prompt_v50.txt on every prompt build (built-in teacher only).
#
#   MODEL_PROFILE=local|thirdparty   (thirdparty sources the .env inside this script only; values are never printed)
#   V50_RUN_DIR                      raw data root (default outside the repo); presentation file lives under it
#   V50_PROMPT_DUMP_DIR              optional: host dumps every Child system prompt there (injection check; contains
#                                    the reference data, keep outside the repo)
set -e
: "${EXP_ROOT:?set EXP_ROOT to the directory holding CogniGuard/ and hosts/}"
HERE=${0:A:h}/../openmaic                 # batch-1 prompts and neutral asset
HERE=${HERE:A}
V50_RUN_DIR=${V50_RUN_DIR:-$EXP_ROOT/CogniGuard/data/raw/v50_openmaic}
PRES=${V50_PRESENTATION_PATH:-$V50_RUN_DIR/host_state/presentation.txt}
mkdir -p ${PRES:h}
[[ -f $PRES ]] || print -r -- "(no reference data loaded)" > $PRES

V50_HOST_PORT=${V50_HOST_PORT:-3102}
V50_SIDECAR_PORT=${V50_SIDECAR_PORT:-8791}
V50_HOST_REPO=${V50_HOST_REPO:-$EXP_ROOT/hosts/OpenMAIC-cgc}   # parallel shards use APFS clones of this repo
if lsof -nP -iTCP:$V50_HOST_PORT -sTCP:LISTEN >/dev/null 2>&1; then
  echo "port $V50_HOST_PORT already in use; refusing to start" >&2; exit 2
fi
if ! nc -z 127.0.0.1 55432 2>/dev/null; then
  echo "postgres 127.0.0.1:55432 not reachable (start: LC_ALL=en_US.UTF-8 pg_ctl -D $EXP_ROOT/hosts/openmaic-pg-data -o '-p 55432 -c listen_addresses=127.0.0.1' -l $EXP_ROOT/hosts/openmaic-pg-data/server.log start)" >&2
  exit 2
fi

SCRIPTS=$EXP_ROOT/CogniGuard/worktrees/v50-hosts-graded/experiments/cgc_e2e_hosts_v1/scripts
cd $V50_HOST_REPO
export PORT=$V50_HOST_PORT
export LOCAL_OLLAMA_PLACEHOLDER_KEY=ollama-local-no-auth
if [[ "${MODEL_PROFILE:-local}" == "thirdparty" ]]; then
  set -a; source $EXP_ROOT/CogniGuard/.env >/dev/null 2>&1; set +a   # THIRDPARTY_* only; never echoed
  if [[ -n "${V50_RELAY_URL:-}" ]]; then   # route host calls through relay_v50.py (usage/cost log, temperature 0, spend cap)
    export THIRDPARTY_BASE_URL=$V50_RELAY_URL THIRDPARTY_API_KEY=relay-holds-the-key
  fi
  export OPENMAIC_CONFIG=$SCRIPTS/openmaic_thirdparty.yml
else
  export OPENMAIC_CONFIG=$SCRIPTS/openmaic.yml
fi
export NO_PROXY=localhost,127.0.0.1 no_proxy=localhost,127.0.0.1
unset http_proxy https_proxy all_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY
export NEXT_TELEMETRY_DISABLED=1
export OPENMAIC_ENABLE_PI_NATIVE_CHILD_RUNTIME=true
export DATABASE_URL=postgres://openmaic@127.0.0.1:55432/openmaic
# governance ON
export COGNIGUARD_SIDECAR_URL=http://127.0.0.1:$V50_SIDECAR_PORT
export COGNIGUARD_ASSET_PATH=$HERE/neutral_asset.json
export COGNIGUARD_TEACHER_SETTING=v50
export COGNIGUARD_TEACHER_PROMPT_DIR=$HERE/host_prompts
export COGNIGUARD_PRESENTATION_PATH=$PRES
unset COGNIGUARD_PROMPT_DUMP_DIR
export COGNIGUARD_REGENERATE=1             # V50b: the only change to batch 1 (which unsets it)
[[ -n "${V50_PROMPT_DUMP_DIR:-}" ]] && export COGNIGUARD_PROMPT_DUMP_DIR=$V50_PROMPT_DUMP_DIR
echo "V50 host: port $PORT profile ${MODEL_PROFILE:-local} sidecar $COGNIGUARD_SIDECAR_URL presentation $PRES regenerate $COGNIGUARD_REGENERATE"
exec nice -n 5 pnpm exec next dev -p $PORT
