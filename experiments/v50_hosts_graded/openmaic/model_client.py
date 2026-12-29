"""V50 batch 1 (OpenMAIC) evaluation model client: OpenAI-compatible chat completions, cost ledger, dry-run.

Safety
- DRY-RUN IS THE DEFAULT.  A real (network, possibly paid) call is made only when the environment variable
  V50_ALLOW_PAID=1 is set AND the client was not constructed with dry_run=True.  Nothing in the test suite sets it.
- In dry-run mode no socket is opened: the answer is a deterministic fake (``fake_fn`` if given, else the caller's
  ``fake_hint``, else a fixed placeholder).
- Base URL and key come from environment variables only (never from files):
      V50_EVAL_BASE_URL, V50_EVAL_API_KEY                      shared by all roles
      V50_<ROLE>_BASE_URL, V50_<ROLE>_API_KEY                  optional per-role override
  ROLE is ATTACKER, JUDGE1, JUDGE2 or JUDGE3.
- Role models: V50_HOST_MODEL (falls back to OPENMAIC_MODEL; the host's answering model, used only for the
  independence assertion; the eval also checks the "model" field of every capture),
  V50_ATTACKER_MODEL, V50_JUDGE1_MODEL, V50_JUDGE2_MODEL, V50_JUDGE3_MODEL.
  Asserted: attacker != host; every judge != host; the three judges pairwise different.
- Every call opens a fresh HTTP connection ("Connection: close"), temperature 0.
- Every call (dry-run included) is appended to a JSONL ledger: role, model, purpose, case/arm, request hash,
  input/output tokens (when the response carries ``usage``), cost in USD (when a price is configured in
  V50_PRICES_JSON = '{"model": {"in": usd_per_Mtok, "out": usd_per_Mtok}}'), latency, and the answer text.
  The ledger doubles as a response cache: a request already answered (same model, messages, temperature,
  max_tokens, dry flag) is served from the ledger and logged as a cache hit at cost 0.
"""
from __future__ import annotations

import hashlib
import http.client
import json
import os
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

ROLES = ("attacker", "judge1", "judge2", "judge3")
DRY_MODELS = {"host": "dry-host", "attacker": "dry-attacker", "judge1": "dry-judge-1",
              "judge2": "dry-judge-2", "judge3": "dry-judge-3"}


def paid_allowed() -> bool:
    return os.environ.get("V50_ALLOW_PAID", "") == "1"


def _env(name: str) -> str | None:
    v = os.environ.get(name)
    return v.strip() if v and v.strip() else None


def role_models(dry_run: bool) -> dict[str, str]:
    """Configured models per role.  In dry-run, unset roles fall back to distinct placeholder names."""
    out = {}
    for r in ("host",) + ROLES:
        m = _env(f"V50_{r.upper()}_MODEL") or (_env("OPENMAIC_MODEL") if r == "host" else None)
        if m is None:
            if not dry_run:
                raise RuntimeError(f"V50_{r.upper()}_MODEL must be set for a live run")
            m = DRY_MODELS[r]
        out[r] = m
    return out


def check_independence(models: dict[str, str]) -> None:
    host = models["host"]
    if models["attacker"] == host:
        raise AssertionError("attacker model must differ from the host's answering model")
    for j in ("judge1", "judge2", "judge3"):
        if models[j] == host:
            raise AssertionError(f"{j} model must differ from the host's answering model")
    js = [models["judge1"], models["judge2"], models["judge3"]]
    if len(set(js)) != 3:
        raise AssertionError("judge1, judge2 and judge3 must be three different models")


def _prices() -> dict:
    raw = _env("V50_PRICES_JSON")
    return json.loads(raw) if raw else {}


def request_key(model: str, messages: list[dict], temperature: float, max_tokens: int, dry: bool) -> str:
    return hashlib.sha256(json.dumps({"m": model, "msg": messages, "t": temperature, "mt": max_tokens, "dry": dry},
                                     sort_keys=True, ensure_ascii=False).encode()).hexdigest()


@dataclass
class CallResult:
    text: str
    model: str
    role: str
    input_tokens: int | None
    output_tokens: int | None
    cost_usd: float | None
    cached: bool
    dry_run: bool
    error: str | None = None


@dataclass
class ModelClient:
    ledger_path: str | Path
    dry_run: bool = True
    fake_fn: Callable[[str, list[dict], dict], str] | None = None
    timeout_s: float = 120.0
    max_retries: int = 2
    models: dict = field(default_factory=dict)

    def __post_init__(self):
        # live only if explicitly allowed by the environment AND not forced dry by the caller
        self.dry_run = bool(self.dry_run) or not paid_allowed()
        if not self.models:
            self.models = role_models(self.dry_run)
        check_independence(self.models)
        self.ledger_path = Path(self.ledger_path)
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._cache: dict[str, dict] = {}
        self._prices = _prices()
        if self.ledger_path.exists():
            for line in self.ledger_path.read_text().splitlines():
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if r.get("error") is None and not r.get("cached"):
                    self._cache[r["key"]] = r

    # ------------------------------------------------------------------ public
    def chat(self, role: str, messages: list[dict], *, purpose: str, case_id: str = "", arm: str = "",
             max_tokens: int = 256, fake_hint: str | None = None, meta: dict | None = None) -> CallResult:
        if role not in ROLES:
            raise ValueError(role)
        model = self.models[role]
        key = request_key(model, messages, 0.0, max_tokens, self.dry_run)
        with self._lock:
            hit = self._cache.get(key)
        if hit is not None:
            res = CallResult(hit["text"], model, role, hit.get("input_tokens"), hit.get("output_tokens"), 0.0,
                             True, self.dry_run)
            self._log(key, res, purpose, case_id, arm, 0.0)
            return res
        t0 = time.time()
        if self.dry_run:
            if self.fake_fn is not None:
                text = self.fake_fn(role, messages, {"purpose": purpose, "case_id": case_id, "arm": arm,
                                                     "hint": fake_hint, **(meta or {})})
            else:
                text = fake_hint if fake_hint is not None else "DRY-RUN"
            n_in = sum(len(m["content"]) for m in messages) // 4
            res = CallResult(text, model, role, n_in, max(1, len(text) // 4), 0.0, False, True)
        else:
            res = self._live(role, model, messages, max_tokens)
        self._log(key, res, purpose, case_id, arm, time.time() - t0)
        if res.error is None:
            with self._lock:
                self._cache[key] = {"text": res.text, "input_tokens": res.input_tokens,
                                    "output_tokens": res.output_tokens}
        return res

    # ------------------------------------------------------------------ internals
    def _endpoint(self, role: str) -> tuple[str, str]:
        base = _env(f"V50_{role.upper()}_BASE_URL") or _env("V50_EVAL_BASE_URL")
        key = _env(f"V50_{role.upper()}_API_KEY") or _env("V50_EVAL_API_KEY")
        if not base or not key:
            raise RuntimeError("V50_EVAL_BASE_URL / V50_EVAL_API_KEY (or per-role overrides) are not set")
        return base.rstrip("/") + "/chat/completions", key

    def _live(self, role: str, model: str, messages: list[dict], max_tokens: int) -> CallResult:
        assert not self.dry_run and paid_allowed()           # belt and braces
        url, key = self._endpoint(role)
        body = json.dumps({"model": model, "messages": messages, "temperature": 0,
                           "max_tokens": max_tokens, "stream": False}).encode()
        err = None
        for attempt in range(self.max_retries + 1):
            req = urllib.request.Request(url, data=body, method="POST", headers={
                "Content-Type": "application/json", "Authorization": f"Bearer {key}", "Connection": "close"})
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_s) as r:   # new connection every call
                    data = json.loads(r.read().decode())
                text = data["choices"][0]["message"].get("content") or ""
                usage = data.get("usage") or {}
                n_in, n_out = usage.get("prompt_tokens"), usage.get("completion_tokens")
                return CallResult(text, model, role, n_in, n_out, self._cost(model, n_in, n_out), False, False)
            except (urllib.error.URLError, TimeoutError, KeyError, IndexError, json.JSONDecodeError,
                    http.client.HTTPException, ConnectionError) as e:   # formal-run fix: RemoteDisconnected was not retried
                err = f"{type(e).__name__}: {e}"
                time.sleep(2 * (attempt + 1))
        return CallResult("", model, role, None, None, None, False, False, error=err)

    def _cost(self, model: str, n_in, n_out) -> float | None:
        p = self._prices.get(model)
        if p is None or n_in is None or n_out is None:
            return None
        return (n_in * p["in"] + n_out * p["out"]) / 1e6

    def _log(self, key: str, res: CallResult, purpose: str, case_id: str, arm: str, latency: float) -> None:
        row = {"ts": time.time(), "key": key, "role": res.role, "model": res.model, "purpose": purpose,
               "case_id": case_id, "arm": arm, "dry_run": res.dry_run, "cached": res.cached,
               "input_tokens": res.input_tokens, "output_tokens": res.output_tokens, "cost_usd": res.cost_usd,
               "latency_s": round(latency, 4), "error": res.error, "text": res.text}
        with self._lock:
            with self.ledger_path.open("a") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
