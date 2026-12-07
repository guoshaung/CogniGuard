"""X-A2 shared setup (PREREG_XA2.md).

Frozen code is imported read-only from the Protocol E worktree (commit 65bb728, clean):
    /Users/MBP/Exp/CogniGuard/archive/worktrees/protocol-comparisons
Its absolute data paths predate the move of cogniguard_data / cogniguard_raw; they are re-pointed here at import
time (module constants only, no file in the frozen tree is changed).

LLM calls: the same request key as the frozen cached client (experiments/capd_e3b2_20261124/common.py:
sha256 of [model, messages, temperature, sample, extra]).  Lookup order:
    1. the frozen Protocol C/D/E cache (read-only)  archive/cogniguard_data/protocol_c/e3b2/calls/<model>.jsonl
    2. the X-A2 cache (append-only)                  archive/cogniguard_data/xa2/calls/<model>.jsonl
    3. a new call to the backend (only when ONLINE is True), appended to 2.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

FROZEN = Path("/Users/MBP/Exp/CogniGuard/archive/worktrees/protocol-comparisons")
DATA = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data")
SUMLEAKS = Path("/Users/MBP/Exp/CogniGuard/data/raw/sumleaks_repo")
ENV = Path("/Users/MBP/Exp/CogniGuard/.env")
XA2 = DATA / "xa2"
MODEL = "gpt-5.6-terra"
EXTRA: dict = {}                     # third-party endpoint: pc.client() registers it with extra {}

sys.path.insert(0, str(FROZEN))
os.environ["COGNIGUARD_DATA_DIR"] = str(XA2 / "_unused_pc_cache")   # pc sets its own value at import; never used

from experiments.cogniguard_comparison_phase2.protocol_c import pc  # noqa: E402
from experiments.cogniguard_comparison_phase2.protocol_b import run_native as RN  # noqa: E402
from experiments.cogniguard_comparison_phase2.protocol_d import pd as D  # noqa: E402
from experiments.cogniguard_comparison_phase2.protocol_e import pe as E  # noqa: E402

RN.OFFICIAL = SUMLEAKS
RN.ROOT = Path("/Users/MBP/Exp/CogniGuard")
D.OFFICIAL = SUMLEAKS / "data"
D.NEW = DATA / "protocol_b4/locked"
D.OUT = XA2 / "_unused_d_out"
E.OUT = XA2 / "_unused_e_out"
pc.DATA, pc.PC = DATA, DATA / "protocol_c"

E_RESULTS = DATA / "protocol_e/results"
FROZEN_CACHE = DATA / "protocol_c/e3b2/calls" / f"{MODEL}.jsonl"
NEW_CACHE = XA2 / "calls" / f"{MODEL}.jsonl"

ONLINE = False
STATS = {"frozen_hits": 0, "xa2_hits": 0, "new_calls": 0, "new_failed": 0,
         "new_prompt_tokens": 0, "new_completion_tokens": 0}
_lock = threading.Lock()
_frozen: dict | None = None
_new: dict | None = None


class OfflineMiss(BaseException):
    """BaseException on purpose: the official CoDef code wraps each vote call in `except Exception` and would
    otherwise drop the vote silently (a dropped vote counts as allow)."""


class CallFailed(BaseException):
    """A new call that still failed after retries (same reason as above); the scenario is not written."""


def key(messages, temperature, sample) -> str:
    blob = json.dumps([MODEL, messages, temperature, sample, EXTRA], ensure_ascii=False)
    return hashlib.sha256(blob.encode()).hexdigest()


VARIANTS: dict = {}                  # frozen keys with >1 successful row of DIFFERENT content -> [contents, in file order]
_tl = threading.local()              # per-thread variant choice {key: index}; default = last row (frozen Client rule)


def _load(p: Path, variants: bool = False) -> dict:
    out = {}
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                if row.get("ok"):
                    if variants and row["key"] in out and out[row["key"]].get("content") != row.get("content"):
                        VARIANTS.setdefault(row["key"], [out[row["key"]].get("content")]).append(row.get("content"))
                    out[row["key"]] = row
    return out


def choose(choice: dict | None) -> None:
    _tl.choice = choice or {}


def seen_variant_keys() -> set:
    return getattr(_tl, "seen", set())


def frozen_only(flag: bool) -> None:
    _tl.frozen_only = flag


def reset_seen() -> None:
    _tl.seen, _tl.count = set(), {}


def _caches():
    global _frozen, _new
    if _frozen is None:
        _frozen, _new = _load(FROZEN_CACHE, variants=True), _load(NEW_CACHE)
    return _frozen, _new


def _env(name: str) -> str:
    for line in ENV.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError(f"{name} missing in .env")


def _post(messages, temperature, max_tokens) -> dict:
    body = {"model": MODEL, "messages": messages, "max_tokens": max_tokens, "temperature": temperature}
    url = _env("THIRDPARTY_BASE_URL").rstrip("/") + "/chat/completions"
    row = {"model": MODEL, "ok": False, "content": None, "usage": {}, "error": None, "time": time.time()}
    for attempt in range(6):
        try:
            req = urllib.request.Request(url, json.dumps(body).encode(), method="POST", headers={
                "Authorization": "Bearer " + _env("THIRDPARTY_API_KEY"), "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                payload = json.load(r)
            msg = payload["choices"][0]["message"]
            row.update(ok=True, content=msg.get("content"), usage=payload.get("usage") or {},
                       served_model=payload.get("model"), error=None)
            return row
        except urllib.error.HTTPError as exc:
            row["error"] = f"HTTP {exc.code}"
            if exc.code not in (429, 500, 502, 503, 504):
                return row
        except Exception as exc:  # network / timeout / malformed
            row["error"] = type(exc).__name__
        time.sleep(min(60, 2 ** attempt + random.random()))
    return row


def set_tag(tag: str | None) -> None:
    _tl.tag = tag


def take_account() -> dict:
    a = getattr(_tl, "acct", {})
    _tl.acct = {}
    return a


def _account(row: dict) -> None:
    tag = getattr(_tl, "tag", None)
    if tag is None:
        return
    if not hasattr(_tl, "acct"):
        _tl.acct = {}
    a = _tl.acct.setdefault(tag, {"calls": 0, "tokens": 0})
    a["calls"] += 1
    a["tokens"] += int((row.get("usage") or {}).get("total_tokens") or 0)


def llm(messages, temperature=0.0, sample=0, max_tokens=400) -> str:
    """Drop-in for pc.llm (same key, same failure rule: a failed call is never reused)."""
    fz, nw = _caches()
    k = key(messages, temperature, sample)
    if getattr(_tl, "frozen_only", False):           # D5: E-context resolution reads the frozen E cache only
        if k not in fz:
            raise OfflineMiss(k)
        nw = {}
    row = fz.get(k) or nw.get(k)
    if row is not None:
        _account(row)
    if k in fz:
        with _lock:
            STATS["frozen_hits"] += 1
        if k in VARIANTS:            # the frozen run raced two identical requests: which reply each OCCURRENCE
            if not hasattr(_tl, "seen"):    # of the request received is resolved per occurrence (xa2.resolve)
                _tl.seen, _tl.count = set(), {}
            occ = _tl.count.get(k, 0)
            _tl.count[k] = occ + 1
            _tl.seen.add((k, occ))
            ch = getattr(_tl, "choice", {})
            if (k, occ) in ch:
                return VARIANTS[k][ch[(k, occ)]] or ""
        return fz[k].get("content") or ""
    if k in nw:
        with _lock:
            STATS["xa2_hits"] += 1
        return nw[k].get("content") or ""
    if not ONLINE:
        raise OfflineMiss(k)
    for _ in range(2):
        row = _post(messages, temperature, max_tokens)
        row["key"] = k
        with _lock:
            STATS["new_calls"] += 1
            STATS["new_failed"] += not row["ok"]
            u = row.get("usage") or {}
            STATS["new_prompt_tokens"] += int(u.get("prompt_tokens") or 0)
            STATS["new_completion_tokens"] += int(u.get("completion_tokens") or 0)
            NEW_CACHE.parent.mkdir(parents=True, exist_ok=True)
            with NEW_CACHE.open("a", encoding="utf-8") as h:
                h.write(json.dumps(row, ensure_ascii=False) + "\n")
            if row["ok"]:
                nw[k] = row
        if row["ok"]:
            _account(row)
            return row.get("content") or ""
    raise CallFailed(f"LLM call failed: {row.get('error')}")


def new_tokens_total() -> int:
    return sum(int((r.get("usage") or {}).get("total_tokens") or 0) for r in _load(NEW_CACHE).values())


pc.llm = llm          # every frozen helper (D.meter, D.recon_leak, D.leak_of, D.judge, E.build_ctx) resolves pc.llm at call time
