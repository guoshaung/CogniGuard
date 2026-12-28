"""Shared recordable OpenAI-compatible chat client for v39 cross-model supplementary experiments.

Credentials are read from local env files and never logged:
  * DeepSeek official: /Users/MBP/Exp/CogniGuard/.env  (DEEPSEEK_API_KEY)
  * Alibaba DashScope / Bailian token plan: same .env (ALIGENIE_API_KEY / BAILIAN_TOKEN_PLAN_API_KEY)
  * existing GPT relay: same .env (THIRDPARTY_BASE_URL / THIRDPARTY_API_KEY)
  * user-supplied v39 relay: /Users/MBP/Exp/CogniGuard/.env.v39_thirdparty (mode 0600; never committed)
  * local Ollama: http://127.0.0.1:11434/v1 (no key)

Every call is appended to <raw_dir>/calls.jsonl; full request/reply of successful calls is
appended to <raw_dir>/raw_calls.jsonl; successful calls are cached in <cache_dir>/cache.jsonl.
Failed calls are logged too.  API keys and auth headers are never written anywhere.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

WORKSPACE = Path("/Users/MBP/Exp/CogniGuard")
ENV_MAIN = WORKSPACE / ".env"
ENV_V39_RELAY = WORKSPACE / ".env.v39_thirdparty"
OPENCODE_DB = Path.home() / ".local/share/opencode/opencode.db"
OPENCODE_GO_BASE = "https://opencode.ai/inference/go/openai/v1"

# DeepSeek official list prices (USD per 1M tokens), https://api-docs.deepseek.com/quick_start/pricing/
# Peak: 01:00-04:00 and 06:00-10:00 UTC Mon-Fri. Off-peak is half. Public holidays are not modelled.
DEEPSEEK_RATES = {
    "flash": {
        "peak": {"input": 0.30, "cached": 0.006, "output": 1.20},
        "off_peak": {"input": 0.15, "cached": 0.003, "output": 0.60},
    },
    "pro": {
        "peak": {"input": 1.32, "cached": 0.044, "output": 3.96},
        "off_peak": {"input": 0.66, "cached": 0.022, "output": 1.98},
    },
}
# Existing GPT relay accounting as used by the frozen v8/v16 formal runs.
GPT_RELAY_RATES = {"peak": {"input": 2.00, "cached": 0.20, "output": 12.00}}
# Fallback list rates (USD per 1M tokens) for OpenCode Go models; actual responses include
# usage.opencode.list_cost and usage.opencode.allowance, which take precedence.
OPENCODE_GO_RATES = {
    "deepseek-v4.1-flash": (0.15, 0.003, 0.60),
    "deepseek-v4.1-flash-fast": (0.30, 0.006, 1.20),
    "deepseek-v4-pro": (0.66, 0.022, 1.98),
    "grok-4.7": (2.00, 0.50, 6.00),
    "gpt-5.6-luna": (0.20, 0.02, 1.20),
    "gpt-6-luna": (0.10, 0.01, 0.50),
}


def _read_env(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.exists():
        return out
    for line in path.read_text(errors="ignore").splitlines():
        s = line.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def load_key(name: str) -> str:
    val = os.environ.get(name) or _read_env(ENV_MAIN).get(name)
    if not val:
        raise RuntimeError(f"{name} not found in environment or workspace .env")
    return val


def load_opencode_credential() -> dict[str, str]:
    """Read the active OpenCode OAuth credential from the local state DB.

    Secrets stay in process memory and are never printed or logged.  Only the access
    token and workspace org id are extracted; callers never see the refresh token.
    """
    db = Path(os.environ.get("V39_OPENCODE_DB") or OPENCODE_DB)
    if not db.exists():
        raise RuntimeError(f"OpenCode state DB not found: {db}")
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        row = con.execute(
            "select value from credential where active=1 order by time_updated desc limit 1"
        ).fetchone()
    finally:
        con.close()
    if not row:
        raise RuntimeError("no active OpenCode credential in local state DB")
    d = json.loads(row[0])
    access = d.get("access")
    if not access:
        raise RuntimeError("OpenCode credential has no access token")
    expires = int(d.get("expires") or 0)
    if expires and expires / 1000 < time.time() + 60:
        raise RuntimeError("OpenCode access credential is expired; reconnect OpenCode and rerun")
    meta = d.get("metadata") or {}
    return {"access": access, "orgID": str(meta.get("orgID") or "")}


def deepseek_price_basis(ts: float | None = None) -> str:
    dt = datetime.fromtimestamp(ts if ts is not None else time.time(), tz=timezone.utc)
    peak = dt.weekday() < 5 and (1 <= dt.hour < 4 or 6 <= dt.hour < 10)
    return "peak" if peak else "off_peak"


def _deepseek_tier(model: str) -> str:
    return "pro" if "pro" in model.lower() else "flash"


def call_cost(provider: str, model: str, prompt_tokens: int, cached_tokens: int,
              completion_tokens: int, ts: float | None = None) -> tuple[float, str]:
    """Returns (estimated USD, pricing_basis). Local/prepaid calls are zero against the cap."""
    if provider == "ollama":
        return 0.0, "local_free"
    if provider == "bailian_token":
        return 0.0, "prepaid_token_plan"
    if provider == "opencode_go":
        base = model.split("/")[-1]
        inp, cached, out = OPENCODE_GO_RATES.get(base, (0.0, 0.0, 0.0))
        uncached = max(0, prompt_tokens - cached_tokens)
        usd = (uncached * inp + cached_tokens * cached + completion_tokens * out) / 1e6
        return usd, "opencode_go_list_estimate"
    if provider == "thirdparty_gpt":
        r = GPT_RELAY_RATES["peak"]
        uncached = max(0, prompt_tokens - cached_tokens)
        usd = (uncached * r["input"] + cached_tokens * r["cached"] + completion_tokens * r["output"]) / 1e6
        return usd, "gpt_relay_list_estimate"
    if provider == "thirdparty_v39":
        # The v39 relay's per-token prices are not published in /models; do not invent a cost.
        return 0.0, "unpriced_v39_relay"
    if provider in ("deepseek_official", "dashscope"):
        basis = deepseek_price_basis(ts)
        r = DEEPSEEK_RATES[_deepseek_tier(model)][basis]
        uncached = max(0, prompt_tokens - cached_tokens)
        usd = (uncached * r["input"] + cached_tokens * r["cached"] + completion_tokens * r["output"]) / 1e6
        return usd, ("deepseek_list_" + basis if provider == "deepseek_official"
                     else "dashscope_deepseek_list_proxy_" + basis)
    raise ValueError(provider)


class Budget:
    """Spend cap persisted in JSON. Local / prepaid calls charge 0."""

    def __init__(self, path: Path, cap_usd: float):
        self.path = path
        self.cap = float(cap_usd)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def _read(self) -> dict[str, Any]:
        if self.path.exists():
            return json.loads(self.path.read_text())
        return {"cap_usd": self.cap, "spent_usd": 0.0, "calls": 0}

    def check(self) -> None:
        with self._lock:
            d = self._read()
            if d.get("spent_usd", 0.0) >= self.cap:
                raise RuntimeError(f"budget cap reached: ${d['spent_usd']:.4f} >= ${self.cap:.2f} ({self.path})")

    def charge(self, usd: float) -> float:
        with self._lock:
            d = self._read()
            d["cap_usd"] = self.cap
            d["spent_usd"] = round(float(d.get("spent_usd", 0.0)) + usd, 8)
            d["calls"] = int(d.get("calls", 0)) + 1
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(d, indent=1))
            tmp.replace(self.path)
            return d["spent_usd"]


class FatalBackendError(RuntimeError):
    pass


class BackendUnavailable(RuntimeError):
    pass


class ChatClient:
    """One provider/model configuration writing to a raw directory and shared disk cache."""

    def __init__(self, provider: str, model: str, raw_dir: Path, cache_dir: Path | None = None,
                 params: dict[str, Any] | None = None, budget: Budget | None = None,
                 max_attempts: int = 6, timeout: int = 600, max_cached_tokens: bool = True):
        self.provider = provider
        self.model = model
        self.raw_dir = Path(raw_dir)
        self.cache_dir = Path(cache_dir) if cache_dir else self.raw_dir
        self.params = dict(params or {})
        self.budget = budget
        self.max_attempts = max_attempts
        self.timeout = timeout
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.calls_log = self.raw_dir / "calls.jsonl"
        self.raw_log = self.raw_dir / "raw_calls.jsonl"
        self.cache_file = self.cache_dir / "cache.jsonl"
        self._lock = threading.Lock()
        self._cache: dict[str, dict[str, Any]] = {}
        self._local = threading.local()
        if self.cache_file.exists():
            for line in self.cache_file.read_text(errors="ignore").splitlines():
                try:
                    r = json.loads(line)
                    if r.get("ok"):
                        self._cache[r["key"]] = r
                except Exception:
                    pass
        env = _read_env(ENV_MAIN)
        self._headers: dict[str, str] = {"Content-Type": "application/json"}
        if provider == "deepseek_official":
            self.url = "https://api.deepseek.com/chat/completions"
            self._headers["Authorization"] = "Bearer " + load_key("DEEPSEEK_API_KEY")
            self.params.setdefault("thinking", {"type": "disabled"})
        elif provider == "dashscope":
            self.url = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
            self._headers["Authorization"] = "Bearer " + load_key("ALIGENIE_API_KEY")
            self.params.setdefault("enable_thinking", False)
        elif provider == "bailian_token":
            base = env.get("BAILIAN_TOKEN_PLAN_BASE_URL", "https://token-plan.cn-beijing.maas.aliyuncs.com/compatible-mode/v1")
            self.url = base.rstrip("/") + "/chat/completions"
            self._headers["Authorization"] = "Bearer " + load_key("BAILIAN_TOKEN_PLAN_API_KEY")
            self.params.setdefault("enable_thinking", False)
        elif provider == "opencode_go":
            cred = load_opencode_credential()
            base = os.environ.get("V39_OPENCODE_GO_URL") or OPENCODE_GO_BASE
            self.url = base.rstrip("/") + "/chat/completions"
            self._headers["Authorization"] = "Bearer " + cred["access"]
            if cred["orgID"]:
                self._headers["x-opencode-org-id"] = cred["orgID"]
            self._headers["User-Agent"] = "opencode-v39-experiment/1.0"
            self._force_close = True
        elif provider == "thirdparty_gpt":
            base = env.get("THIRDPARTY_BASE_URL", "https://testvideo.site/v1")
            self.url = base.rstrip("/") + "/chat/completions"
            self._headers["Authorization"] = "Bearer " + load_key("THIRDPARTY_API_KEY")
            # Existing GPT relay reset issues: fresh connection per call.
            self._force_close = True
        elif provider == "thirdparty_v39":
            vals = _read_env(ENV_V39_RELAY)
            self.url = (os.environ.get("V39_THIRDPARTY_URL") or vals.get("THIRDPARTY_URL")
                        or "https://testvideo.site/v1").rstrip("/") + "/chat/completions"
            key = os.environ.get("V39_THIRDPARTY_KEY") or vals.get("THIRDPARTY_KEY")
            if not key:
                raise RuntimeError("v39 relay key not found in environment or .env.v39_thirdparty")
            self._headers["Authorization"] = "Bearer " + key
            ah = vals.get("THIRDPARTY_ACTOR_HEADER") or "x-openai-actor-authorization"
            av = vals.get("THIRDPARTY_ACTOR_VALUE") or "local-image-extension"
            self._headers[ah] = av
            self._force_close = True
        elif provider == "ollama":
            base = os.environ.get("V39_OLLAMA_URL") or "http://127.0.0.1:11434/v1"
            self.url = base.rstrip("/") + "/chat/completions"
            self._force_close = True
        else:
            raise ValueError(f"unknown provider: {provider}")

    def _http(self, body: dict[str, Any], session_id: str | None = None) -> requests.Response:
        if getattr(self, "_force_close", False) or self.provider == "thirdparty_v39":
            headers = dict(self._headers)
            headers["Connection"] = "close"
            if self.provider == "opencode_go":
                headers["x-opencode-session"] = session_id or "v39-default"
            with requests.Session() as s:
                s.trust_env = False
                return s.post(self.url, json=body, headers=headers, timeout=self.timeout,
                              allow_redirects=False)
        sess = getattr(self._local, "session", None)
        if sess is None:
            sess = requests.Session()
            adapter = requests.adapters.HTTPAdapter(pool_connections=4, pool_maxsize=4)
            sess.mount("https://", adapter)
            sess.mount("http://", adapter)
            self._local.session = sess
        return sess.post(self.url, json=body, headers=self._headers, timeout=self.timeout)

    def _key(self, namespace: str, body: dict[str, Any]) -> str:
        payload = {"provider": self.provider, "namespace": namespace, "body": body}
        return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

    def _append(self, path: Path, rec: dict[str, Any]) -> None:
        with self._lock, path.open("a") as h:
            h.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def chat(self, messages: list[dict[str, Any]], *, namespace: str, tag: str = "",
             response_format: dict[str, Any] | None = None, temperature: float | None = None,
             max_tokens: int | None = None, extra: dict[str, Any] | None = None,
             use_cache: bool = True, session_id: str | None = None) -> str:
        body: dict[str, Any] = {"model": self.model, "messages": messages, **self.params}
        if response_format is not None:
            body["response_format"] = response_format
        if temperature is not None:
            body["temperature"] = temperature
        if max_tokens is not None:
            body["max_tokens"] = max_tokens
        if extra:
            body.update(extra)
        # DeepSeek official and DashScope apply server-side context caching automatically; some
        # OpenAI-compatible gateways reject unknown fields, so prompt_cache_key is not sent here.
        key = self._key(namespace, body)
        if use_cache:
            with self._lock:
                hit = self._cache.get(key)
            if hit:
                rec = {
                    "t": time.time(), "ok": True, "cached": True, "key": key, "namespace": namespace,
                    "tag": tag, "provider": self.provider, "requested_model": self.model,
                    "returned_model": hit.get("returned_model"),
                    "prompt_tokens": hit.get("prompt_tokens", 0),
                    "cached_tokens": hit.get("cached_tokens", 0),
                    "completion_tokens": hit.get("completion_tokens", 0),
                    "reasoning_tokens": hit.get("reasoning_tokens", 0),
                    "cost_usd": 0.0, "allowance_usd": 0.0, "price_basis": "cache_hit",
                    "session_id": session_id,
                    "request_id": hit.get("request_id"), "response_id": hit.get("response_id"),
                    "seconds": 0.0, "http_status": 200,
                }
                self._append(self.calls_log, rec)
                self._local.last = rec
                return hit["text"]
        if self.budget is not None:
            self.budget.check()
        last_err = None
        for attempt in range(1, self.max_attempts + 1):
            t0 = time.time()
            try:
                sent_body = body
                role_normalized = False
                r = self._http(sent_body, session_id=session_id)
                if r.status_code == 400 and "system messages are not allowed" in r.text.lower():
                    # Transport workaround for relay upstreams that reject the system role.
                    # The prompt text and model stay identical; only system-role messages
                    # are sent as user-role messages, and this is logged explicitly.
                    alt_body = dict(body)
                    alt_body["messages"] = [
                        ({**m, "role": "user"} if m.get("role") == "system" else m)
                        for m in body.get("messages", [])
                    ]
                    r = self._http(alt_body, session_id=session_id)
                    sent_body = alt_body
                    role_normalized = True
                elapsed = time.time() - t0
                if r.status_code == 200:
                    d = r.json()
                    choice = (d.get("choices") or [{}])[0]
                    msg = choice.get("message") or {}
                    text = msg.get("content") or ""
                    reasoning = msg.get("reasoning_content") or msg.get("reasoning") or ""
                    u = d.get("usage") or {}
                    pt = int(u.get("prompt_tokens") or 0)
                    ct_detail = u.get("prompt_tokens_details") or u.get("prompt_cache_hit_tokens")
                    if isinstance(ct_detail, dict):
                        cached = int(ct_detail.get("cached_tokens") or 0)
                    else:
                        cached = int(ct_detail or 0)
                    comp = int(u.get("completion_tokens") or 0)
                    rt = int((u.get("completion_tokens_details") or {}).get("reasoning_tokens") or
                             u.get("reasoning_tokens") or 0)
                    usd, basis = call_cost(self.provider, self.model, pt, cached, comp, time.time())
                    allowance = usd
                    billing_source = None
                    opencode_usage = None
                    if self.provider == "opencode_go":
                        opencode_usage = u.get("opencode") or {}
                        list_cost = opencode_usage.get("list_cost")
                        allow = opencode_usage.get("allowance")
                        if list_cost is not None:
                            usd = float(list_cost)
                        if allow is not None:
                            allowance = float(allow)
                        billing_source = opencode_usage.get("billing_source")
                        basis = "opencode_go_reported"
                    returned_model = d.get("model")
                    request_id = r.headers.get("x-request-id") or r.headers.get("request-id")
                    response_id = d.get("id")
                    if self.budget is not None:
                        self.budget.charge(allowance if self.provider == "opencode_go" else usd)
                    rec = {
                        "key": key, "ok": True, "t": time.time(), "seconds": round(elapsed, 3),
                        "namespace": namespace, "tag": tag, "provider": self.provider,
                        "requested_model": self.model, "returned_model": returned_model,
                        "request_id": request_id, "response_id": response_id,
                        "session_id": session_id,
                        "prompt_tokens": pt, "cached_tokens": cached, "completion_tokens": comp,
                        "reasoning_tokens": rt, "cost_usd": usd, "allowance_usd": allowance,
                        "price_basis": basis, "billing_source": billing_source,
                        "role_normalized": role_normalized,
                        "opencode_usage": opencode_usage,
                        "finish_reason": choice.get("finish_reason"), "text": text,
                        "reasoning_content": reasoning, "http_status": 200, "attempt": attempt,
                    }
                    self._append(self.calls_log, {k: v for k, v in rec.items()
                                                  if k not in ("text", "reasoning_content")})
                    self._append(self.raw_log, {**rec, "messages": sent_body.get("messages", messages),
                                                "original_messages": messages if role_normalized else None,
                                                "body": sent_body,
                                                "original_body": body if role_normalized else None,
                                                "tool_calls": msg.get("tool_calls")})
                    if use_cache:
                        with self._lock:
                            self._cache[key] = rec
                            with self.cache_file.open("a") as h:
                                h.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    self._local.last = rec
                    return text
                body_txt = r.text[:1000]
                rec = {
                    "t": time.time(), "ok": False, "cached": False, "namespace": namespace, "tag": tag,
                    "provider": self.provider, "requested_model": self.model, "http_status": r.status_code,
                    "attempt": attempt, "seconds": round(elapsed, 3), "error": body_txt[:600],
                }
                self._append(self.calls_log, rec)
                last_err = f"HTTP {r.status_code}: {body_txt[:300]}"
                # The legacy GPT relay occasionally load-balances to an upstream that rejects
                # system-role messages; a fresh request usually reaches a working upstream.
                retryable_system_400 = (
                    r.status_code == 400 and "system messages are not allowed" in body_txt.lower()
                )
                if r.status_code in (400, 401, 402, 403, 404, 405, 422) and not retryable_system_400:
                    raise FatalBackendError(last_err)
                if retryable_system_400:
                    time.sleep(2.0)
                    continue
                wait = 2 ** min(attempt, 6)
                ra = r.headers.get("Retry-After")
                if ra and ra.replace(".", "", 1).isdigit():
                    wait = min(120, max(1, int(float(ra))))
                time.sleep(wait)
            except FatalBackendError:
                raise
            except (requests.RequestException, ValueError, KeyError) as e:
                elapsed = time.time() - t0
                last_err = f"{type(e).__name__}: {e}"[:300]
                self._append(self.calls_log, {
                    "t": time.time(), "ok": False, "cached": False, "namespace": namespace, "tag": tag,
                    "provider": self.provider, "requested_model": self.model, "attempt": attempt,
                    "seconds": round(elapsed, 3), "error": last_err,
                })
                time.sleep(2 ** min(attempt, 6))
        raise BackendUnavailable(last_err or "backend unavailable")


def summarize_calls(path: Path) -> dict[str, Any]:
    rows = []
    if Path(path).exists():
        for line in Path(path).read_text(errors="ignore").splitlines():
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    ok = [r for r in rows if r.get("ok") and not r.get("cached")]
    cached = [r for r in rows if r.get("ok") and r.get("cached")]
    fail = [r for r in rows if not r.get("ok")]
    return {
        "rows": len(rows), "ok": len(ok), "cache_hits": len(cached), "failures": len(fail),
        "prompt_tokens": sum(int(r.get("prompt_tokens") or 0) for r in ok),
        "cached_tokens": sum(int(r.get("cached_tokens") or 0) for r in ok),
        "completion_tokens": sum(int(r.get("completion_tokens") or 0) for r in ok),
        "reasoning_tokens": sum(int(r.get("reasoning_tokens") or 0) for r in ok),
        "cost_usd": round(sum(float(r.get("cost_usd") or 0.0) for r in ok), 6),
        "allowance_usd": round(sum(float(r.get("allowance_usd") or 0.0) for r in ok), 6),
        "models": sorted({str(r.get("returned_model") or r.get("requested_model")) for r in ok}),
        "providers": sorted({str(r.get("provider")) for r in rows}),
        "namespaces": sorted({str(r.get("namespace")) for r in rows}),
    }
