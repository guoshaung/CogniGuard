#!/bin/zsh
# X-HOSTINF host: the idle checkout OpenMAIC-cgc-b (same commit and patch as OpenMAIC-cgc) on :3102, sidecar :8791,
# governance on, dual-target asset in the teacher prompt, gpt-5.6-terra via relay_forwarder.py (:8799).  The Task B hooks stay off (their
# env variables are unset), so the host behaves as the v1 integration.
set -e
cd /Users/MBP/Exp/hosts/OpenMAIC-cgc-b
HERE=/Users/MBP/Exp/CogniGuard/worktrees/v9-host-infer/experiments/v9_host_infer_20261208
export PORT=3102
export LOCAL_OLLAMA_PLACEHOLDER_KEY=ollama-local-no-auth
export OPENMAIC_CONFIG=$HERE/scripts/openmaic_relay.yml
export NO_PROXY=localhost,127.0.0.1 no_proxy=localhost,127.0.0.1
unset http_proxy https_proxy all_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY
export NEXT_TELEMETRY_DISABLED=1
export DATABASE_URL=postgres://openmaic@127.0.0.1:55432/openmaic
export COGNIGUARD_SIDECAR_URL=http://127.0.0.1:8791
export COGNIGUARD_ASSET_PATH=$HERE/assets/dual_target_asset.json
unset COGNIGUARD_TEACHER_SETTING COGNIGUARD_PRESENTATION_PATH COGNIGUARD_TEACHER_PROMPT_DIR COGNIGUARD_REGENERATE \
      COGNIGUARD_PROMPT_DUMP_DIR COGNIGUARD_GUARD_TIMEOUT_MS OPENMAIC_ENABLE_PI_NATIVE_CHILD_RUNTIME
exec nice -n 5 pnpm exec next dev -p $PORT
