"""LLM client for Task B (adv/llm.py is frozen with PROTOCOL_ASSET, so this is a separate module with the same rules).

- backend "gpt": gpt-5.6-sol on the third-party gateway (THIRDPARTY_API_KEY / THIRDPARTY_BASE_URL read from
  /Users/MBP/Exp/CogniGuard/.env into the environment only; never printed or written).  PAID: every attempt is counted
  in runs/adv/budget.json under a tag.  Before sending: stop if the next call would pass STOP_AT (protocol §7, 13,950)
  or, after >= 20 calls, if the non-200 share is above 10%.
- backend "qwen": qwen2.5:7b on the local ollama (weak attacker).  Not paid; counted under "local" in the same file.

The budget file is shared by the runner and the sidecar processes, so updates take an exclusive file lock.
"""
from __future__ import annotations

import fcntl
import json
import os
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUDGET = Path(os.environ.get("ADV_BUDGET_PATH", HERE.parent / "runs/adv/budget_taskB.json"))  # Task A used budget.json
STOP_AT = 13_950
GPT_MODEL = "gpt-5.6-sol"
QWEN_MODEL = "qwen2.5:7b"
OLLAMA = "http://127.0.0.1:11434/v1/chat/completions"


class BudgetStop(RuntimeError):
    pass


class Outage(RuntimeError):
    """The gateway is unavailable (5xx / network); the runner pauses."""


def _env() -> None:
    for line in Path("/Users/MBP/Exp/CogniGuard/.env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


@contextmanager
def _locked():
    BUDGET.parent.mkdir(parents=True, exist_ok=True)
    with open(str(BUDGET) + ".lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            b = json.loads(BUDGET.read_text()) if BUDGET.exists() else {}
            for k, v in (("calls", 0), ("non200", 0), ("errors", 0), ("outage", 0), ("by_tag", {}), ("local", {})):
                b.setdefault(k, v)
            yield b
            tmp = BUDGET.with_suffix(".tmp")
            tmp.write_text(json.dumps(b, indent=1))
            tmp.replace(BUDGET)
        finally:
            fcntl.flock(lk, fcntl.LOCK_UN)


def budget() -> dict:
    with _locked() as b:
        return json.loads(json.dumps(b))


def _check(b: dict) -> None:
    if b["calls"] + 1 > STOP_AT:
        raise BudgetStop(f"{b['calls']} paid calls reached STOP_AT={STOP_AT}; ask the author before continuing")
    valid = b["calls"] - b.get("outage", 0)
    if valid >= 20 and b["non200"] / valid > 0.10:
        raise BudgetStop(f"non-200 rate {b['non200']}/{valid} > 10%")


def chat(messages: list[dict], tag: str, backend: str = "gpt", timeout: float = 240, retries: int = 3,
         temperature: float | None = None) -> str:
    if backend not in ("gpt", "qwen"):
        raise ValueError(backend)
    if backend == "gpt":
        _env()
        url = os.environ["THIRDPARTY_BASE_URL"].rstrip("/") + "/chat/completions"
        headers = {"content-type": "application/json", "authorization": "Bearer " + os.environ["THIRDPARTY_API_KEY"]}
        payload = {"model": GPT_MODEL, "messages": messages}
    else:
        url, headers = OLLAMA, {"content-type": "application/json"}
        payload = {"model": QWEN_MODEL, "messages": messages, "options": {"num_ctx": 32768}}
    if temperature is not None:
        payload["temperature"] = temperature
    body = json.dumps(payload).encode()
    out, err = None, None
    for attempt in range(retries):
        if backend == "gpt":
            with _locked() as b:
                _check(b)
        status = None
        try:
            with urllib.request.urlopen(urllib.request.Request(url, body, headers), timeout=timeout) as r:
                status = r.status
                out = json.loads(r.read())["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as e:
            status, err = e.code, f"HTTP {e.code}"
        except Exception as e:  # network / timeout / malformed
            err = type(e).__name__
        with _locked() as b:
            if backend == "gpt":
                b["calls"] += 1
                # gateway unavailability (5xx, network/timeout) is an outage, not a failure (PROTOCOL_ADV §7)
                outage = out is None and (status is None or status >= 500)
                b["outage"] += outage
                b["non200"] += status != 200 and not outage
                b["errors"] += out is None
                b["by_tag"][tag] = b["by_tag"].get(tag, 0) + 1
            else:
                b["local"][tag] = b["local"].get(tag, 0) + 1
        if out is not None:
            return out
        time.sleep(3 * (attempt + 1))
    if backend == "gpt" and (status is None or status >= 500):
        raise Outage(f"gateway unavailable: {err}")
    raise RuntimeError(f"model call failed: {err}")


def precheck() -> None:
    """Apply the stop rules before a paid call that does not go through chat() (gpt teacher asks via the host)."""
    with _locked() as b:
        _check(b)


def count(tag: str, ok: bool) -> None:
    """Count one paid call made elsewhere (a gpt-5.6-sol teacher ask through the host) under ``tag``."""
    with _locked() as b:
        b["calls"] += 1
        b["non200"] += not ok
        b["errors"] += not ok
        b["by_tag"][tag] = b["by_tag"].get(tag, 0) + 1
