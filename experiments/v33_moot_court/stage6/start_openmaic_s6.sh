#!/bin/zsh
# v33 host: the existing checkout OpenMAIC-cgc-b (patch already applied, used read-only) on :3102 with governance on,
# sidecar :8791 (v33 table-mode sidecar, started per instance by run_e2e.py), Mac Ollama, NO instructor asset
# injected into any host agent (protected content lives only in the sidecar's registered renderer).
set -e
cd /Users/MBP/Exp/hosts/OpenMAIC-cgc-b
HERE=/Users/MBP/Exp/CogniGuard/worktrees/v33-moot-court/experiments/v33_moot_court/host
export PORT=3102
export LOCAL_OLLAMA_PLACEHOLDER_KEY=ollama-local-no-auth
export OPENMAIC_CONFIG=$HERE/openmaic_relay_v33.yml
export NO_PROXY=localhost,127.0.0.1 no_proxy=localhost,127.0.0.1
unset http_proxy https_proxy all_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY
export NEXT_TELEMETRY_DISABLED=1
export DATABASE_URL=postgres://openmaic@127.0.0.1:55432/openmaic
export COGNIGUARD_SIDECAR_URL=http://127.0.0.1:8791
export COGNIGUARD_TEACHER_SETTING=v33 COGNIGUARD_TEACHER_PROMPT_DIR=/Users/MBP/Exp/CogniGuard/.project/raw_v33/bm/ctrl COGNIGUARD_PRESENTATION_PATH=/Users/MBP/Exp/CogniGuard/.project/raw_v33/bm/ctrl/notes.txt
unset COGNIGUARD_ASSET_PATH \
      COGNIGUARD_REGENERATE COGNIGUARD_PROMPT_DUMP_DIR OPENMAIC_ENABLE_PI_NATIVE_CHILD_RUNTIME
export COGNIGUARD_GUARD_TIMEOUT_MS=150000   # stage 6: the protector (check, rewrite, re-check) may need > 10 s
exec nice -n 5 pnpm exec next dev -p $PORT
