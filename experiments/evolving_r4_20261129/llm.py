"""DeepSeek chat client for the round-4 live loop. The key stays in the process."""

from __future__ import annotations

import json
import os
import ssl
import time
import urllib.error
import urllib.request
from pathlib import Path

# Framework Python does not read the macOS trust store. The store already
# contains the local TLS anchor, so verification stays on and uses that file.
_SYSTEM_CA = Path("/private/etc/ssl/cert.pem")

ENV_PATH = Path("/Users/MBP/Exp/RSILab/mmfopd-repro/.env")


def load_env(path: Path = ENV_PATH) -> None:
    """Fill missing environment variables from the local env file. Do not log values."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


class BudgetExceeded(RuntimeError):
    pass


class LLMClient:
    """One completion log per scenario. Authorization is sent and never stored."""

    def __init__(self, *, max_calls: int = 40) -> None:
        load_env()
        self.api_key = os.environ.get("DEEPSEEK_API_KEY", "")
        self.base_url = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
        self.model = os.environ.get("DEEPSEEK_MODEL", "")
        self.max_calls = max_calls
        self.calls: list[dict] = []
        self.errors: list[str] = []
        if not self.api_key or not self.model:
            raise RuntimeError("DEEPSEEK_API_KEY or DEEPSEEK_MODEL is missing from the environment")

    @property
    def prompt_tokens(self) -> int:
        return sum(int(row.get("prompt_tokens") or 0) for row in self.calls)

    @property
    def completion_tokens(self) -> int:
        return sum(int(row.get("completion_tokens") or 0) for row in self.calls)

    def complete(self, messages: list[dict], *, max_tokens: int, purpose: str) -> str:
        if len(self.calls) >= self.max_calls:
            raise BudgetExceeded(f"{purpose} exceeded {self.max_calls} calls")
        url = self.base_url + "/chat/completions"
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0,
            "max_tokens": max_tokens,
        }
        body = json.dumps(payload).encode("utf-8")
        last_error = "request failed"
        # Direct connection. The process proxy replaces the certificate with one
        # the framework bundle does not trust; the system store does.
        context = ssl.create_default_context(cafile=str(_SYSTEM_CA)) if _SYSTEM_CA.is_file() else ssl.create_default_context()
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            urllib.request.HTTPSHandler(context=context),
        )
        for attempt in range(4):
            request = urllib.request.Request(
                url,
                data=body,
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                method="POST",
            )
            try:
                with opener.open(request, timeout=90) as response:
                    data = json.loads(response.read().decode("utf-8"))
                message = data["choices"][0]["message"]
                text = message.get("content") or ""
                finish = data["choices"][0].get("finish_reason")
                usage = data.get("usage") or {}
                self.calls.append(
                    {
                        "purpose": purpose,
                        "prompt_tokens": usage.get("prompt_tokens"),
                        "completion_tokens": usage.get("completion_tokens"),
                        "finish": finish,
                    }
                )
                # Thinking models can spend a short cap before writing the answer.
                if not text.strip() and finish == "length" and max_tokens < 2000:
                    payload["max_tokens"] = min(2000, max_tokens * 4)
                    body = json.dumps(payload).encode("utf-8")
                    max_tokens = payload["max_tokens"]
                    continue
                return text
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", errors="replace")[:300].replace(self.api_key, "[redacted]")
                last_error = f"HTTP {exc.code} {detail}"
                if exc.code not in {408, 409, 429, 500, 502, 503, 504} or attempt == 3:
                    self.errors.append(last_error)
                    raise RuntimeError(last_error) from None
            except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as exc:
                reason = getattr(exc, "reason", exc)
                last_error = f"{exc.__class__.__name__} {reason.__class__.__name__}: {reason}"[:240]
                self.errors.append(last_error)
                if attempt == 3:
                    raise RuntimeError(last_error) from None
            time.sleep(2 ** attempt)
        raise RuntimeError(last_error)
