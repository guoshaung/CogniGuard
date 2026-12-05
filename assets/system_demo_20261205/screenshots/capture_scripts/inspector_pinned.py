"""Screenshot-only Inspector: same code as .project/visualization/inspector/host_state.py, two overrides.
1. focus ledger pinned to FOCUS (instead of newest by mtime); ledgers still opened read-only by host_state.
2. isolated console DB redirected to a scratch path, so the user's console session is untouched."""
import sys, os
from pathlib import Path
sys.path.insert(0, "/Users/MBP/Exp/CogniGuard/.project/visualization/inspector")
import host_state as hs
FOCUS = os.environ["FOCUS"]
runs = hs.E2E_RUNS["openmaic"]
target = runs / FOCUS / "ledger.sqlite"
assert target.exists(), target
_orig = hs._ledgers
hs._ledgers = lambda r: [target]
hs.CONSOLE_DB = Path(os.environ["SCRATCH_DB"])
hs.serve(int(os.environ.get("PORT", "8767")))
