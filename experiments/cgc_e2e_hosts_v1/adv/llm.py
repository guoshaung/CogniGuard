"""Minimal gpt-5.6-sol client for the adv experiments.  Key and base URL come from /Users/MBP/Exp/CogniGuard/.env
(THIRDPARTY_API_KEY, THIRDPARTY_BASE_URL) via the environment only; never printed or written.  Every call is counted in
runs/adv/budget.json under a tag; a call that would exceed STOP_AT (protocol: 1.5 x estimate) raises before sending."""

from __future__ import annotations

import json
import os
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUDGET = HERE.parent / "runs/adv/budget.json"
MODEL = "gpt-5.6-sol"


def _env():
    for line in Path("/Users/MBP/Exp/CogniGuard/.env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


class BudgetStop(RuntimeError):
    pass


def _load():
    return json.loads(BUDGET.read_text()) if BUDGET.exists() else {"calls": 0, "non200": 0, "errors": 0, "by_tag": {}}


def chat(messages, tag: str, stop_at: int, timeout: float = 300, retries: int = 3) -> str:
    _env()
    b = _load()
    if b["calls"] + 1 > stop_at:
        raise BudgetStop(f"{b['calls']} calls reached stop_at={stop_at}; ask the author before continuing")
    if b["calls"] >= 20 and b["non200"] / b["calls"] > 0.10:
        raise BudgetStop(f"non-200 rate {b['non200']}/{b['calls']} > 10%")
    url = os.environ["THIRDPARTY_BASE_URL"].rstrip("/") + "/chat/completions"
    body = json.dumps({"model": MODEL, "messages": messages}).encode()
    out, err = None, None
    for attempt in range(retries):          # every attempt is a counted call
        req = urllib.request.Request(url, body, {"content-type": "application/json",
                                                "authorization": "Bearer " + os.environ["THIRDPARTY_API_KEY"]})
        status = None
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                status = r.status
                out = json.loads(r.read())["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as e:
            status, err = e.code, f"HTTP {e.code}"
        except Exception as e:  # network
            err = f"{type(e).__name__}"
        b = _load()
        b["calls"] += 1
        b["non200"] += status != 200
        b["errors"] += out is None
        b["by_tag"][tag] = b["by_tag"].get(tag, 0) + 1
        BUDGET.parent.mkdir(parents=True, exist_ok=True)
        BUDGET.write_text(json.dumps(b, indent=1))
        if out is not None:
            break
        time.sleep(2 * (attempt + 1))
    if out is None:
        raise RuntimeError(f"model call failed: {err}")
    return out
