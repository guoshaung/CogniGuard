#!/bin/sh
# Captures the three Fig. 8 panels from the running figure console (vite_fig8.mjs + inspector_fig8.py).
# Headless Google Chrome, device pixel ratio 4, window = panel size (no browser frame, no scaling afterwards).
# Environment: CHROME (Chrome executable), OUT (output dir), PROFILE (scratch Chrome profile dir).
set -eu
: "${CHROME:?}" "${OUT:?}" "${PROFILE:?}"
BASE=http://127.0.0.1:5175/?lang=en
shot() { # name panel width height
  "$CHROME" --headless=new --disable-gpu --hide-scrollbars --no-first-run --user-data-dir="$PROFILE" \
    --force-device-scale-factor=4 --window-size="$3,$4" --virtual-time-budget=8000 \
    --screenshot="$OUT/$1" "$BASE#fig8/$2" >/dev/null 2>&1
}
shot fig8_a_integration.png a 1040 168
shot fig8_b_runtime.png b 510 300
shot fig8_c_audit.png c 510 300
