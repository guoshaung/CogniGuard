#!/usr/bin/env python3
"""Resume Grok Agent Mosaic (B) using the frozen V39 runner, with transient relay 403 retries."""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
V39 = HERE.parent / "v39_crossmodel_supp_20261226"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(V39))
import run_am_xmodel as R  # noqa: E402
from v50_client import RetryChatClient, SafeBudget  # noqa: E402

R.ChatClient = RetryChatClient
R.Budget = SafeBudget

if __name__ == "__main__":
    R.main()
