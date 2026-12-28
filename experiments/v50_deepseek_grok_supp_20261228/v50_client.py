"""V50 ChatClient / Budget wrappers.

* RetryChatClient: retries transient relay failures that the frozen v39 backend treats as fatal
  (HTTP 403 upstream unavailable / model service unavailable) and transient backend-unavailable
  bursts; auth/other 4xx still fail immediately.  Every attempt is logged by ChatClient itself.
* SafeBudget: cross-process file-locked budget updates (avoids budget.tmp races when meter and
  CDI stages run as separate processes on the same output directory).
"""
from __future__ import annotations

import fcntl
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "v39_crossmodel_supp_20261226"))
from v39_backend import ChatClient, Budget, FatalBackendError, BackendUnavailable  # noqa: E402


class RetryChatClient(ChatClient):
    retryable_rounds = 4
    retry_sleep = 5

    def chat(self, *args, **kwargs):
        last = None
        for k in range(self.retryable_rounds):
            try:
                return super().chat(*args, **kwargs)
            except FatalBackendError as e:
                s = str(e).lower()
                transient = ("403" in s and ("service is unavailable" in s or "upstream_unavailable" in s
                                             or "temporarily" in s or "model's service" in s))
                if not transient:
                    raise
                last = e
                time.sleep(min(30, self.retry_sleep * (k + 1)))
            except BackendUnavailable as e:
                last = e
                time.sleep(min(30, self.retry_sleep * (k + 1)))
        raise last


class SafeBudget(Budget):
    def _locked(self):
        lockp = self.path.with_suffix(".lock")
        lockp.parent.mkdir(parents=True, exist_ok=True)
        return open(lockp, "a+")

    def check(self) -> None:
        with self._locked() as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            try:
                super().check()
            finally:
                fcntl.flock(lk, fcntl.LOCK_UN)

    def charge(self, usd: float) -> float:
        with self._locked() as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            try:
                return super().charge(usd)
            finally:
                fcntl.flock(lk, fcntl.LOCK_UN)
