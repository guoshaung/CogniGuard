"""Read-only Inspector for the Fig. 8 capture (2026-12-27).

Imports the console's own inspector/host_state.py unchanged and overrides three things only:
1. the experiment tree (code + this one recorded run) is a temporary extract of commit 6df96b0 (prepare_record.sh),
   so the recorded ledger is opened from a copy, never from a checked-out worktree;
2. the OpenMAIC focus ledger is pinned to that run instead of "newest by mtime";
3. the console-session DB points to a scratch path.
Environment: CONSOLE_DIR (console source with inspector/), WORK (scratch dir used by prepare_record.sh), PORT."""
import os
import sys
from pathlib import Path

WORK = Path(os.environ["WORK"]).resolve()
os.environ["COGNIGUARD_E2E_WORKTREE"] = str(WORK / "e2e")
sys.path.insert(0, str(Path(os.environ["CONSOLE_DIR"]).resolve() / "inspector"))
import host_state as hs  # noqa: E402

FOCUS = "main/main/S2_multi_recipient/B3_k2/rep0"
target = hs.E2E_RUNS["openmaic"] / FOCUS / "ledger.sqlite"
assert target.exists(), "run prepare_record.sh first"
hs._ledgers = lambda runs: [target]
hs.CONSOLE_DB = WORK / "console_session_scratch.sqlite"
hs.serve(int(os.environ.get("PORT", "8768")))
