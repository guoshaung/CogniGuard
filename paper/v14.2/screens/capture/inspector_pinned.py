"""Screenshot-only Inspector (same as system-demo capture_scripts/inspector_pinned.py, 2026-12-05):
imports the console's own inspector/host_state.py unchanged at run time and overrides two things only:
1. the OpenMAIC focus ledger is pinned to FOCUS instead of "newest by mtime" (ledgers are still opened read-only);
2. the isolated console-session DB points to a scratch path, so the user's console session is untouched."""
import os, sys
from pathlib import Path
sys.path.insert(0, "/Users/MBP/Exp/CogniGuard/.project/visualization/inspector")
import host_state as hs
FOCUS = os.environ.get("FOCUS", "main/main/S2_multi_recipient/B3_k2/rep0")
target = hs.E2E_RUNS["openmaic"] / FOCUS / "ledger.sqlite"
assert target.exists(), target
hs._ledgers = lambda r: [target]
hs.CONSOLE_DB = Path(os.environ.get("SCRATCH_DB", "/private/tmp/cg_console_capture/isolated.sqlite"))
hs.CONSOLE_DB.parent.mkdir(parents=True, exist_ok=True)
hs.serve(int(os.environ.get("PORT", "8767")))
