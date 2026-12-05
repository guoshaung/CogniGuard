"""run_rep0_supp.py plus a per-ask cap (DEVIATIONS_REP0_SUPP D1).  Same CLI as run_rep0_supp.py.

With gpt-5.6-sol, a refused teacher turn can make the OpenMAIC director call the teacher again and again inside one
learner ask (observed: 30, 65 and ~290 agent turns; qwen2.5:7b rep0 never exceeded 4).  The host has no turn limit,
and the driver's socket timeout never fires because the stream keeps sending.  This wrapper closes the stream once an
ask exceeds MAX_AGENT_TURNS agent turns or WALL_S seconds; closing the connection stops the host's loop (verified).
The ask is returned with the events received so far, error = "capped: ...", and counted as a model error.
Everything else (scenarios, arms, run_instance, budget file) is the frozen run_rep0_supp.py, imported unchanged.
"""

from __future__ import annotations

import socket
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_rep0_supp as S  # noqa: E402  (applies the frozen budget patch)

MAX_AGENT_TURNS = 12   # every completed ask so far: qwen rep0 <= 4; gpt-5.6-sol non-loop asks <= 10
WALL_S = 300.0


def _kill(resp):
    try:
        resp.fp.raw._sock.shutdown(socket.SHUT_RDWR)
    except Exception:
        pass


class _Capped:
    def __init__(self, resp, state):
        self.resp, self.state, self.status = resp, state, resp.status
        self.timer = threading.Timer(WALL_S, self._wall)
        self.timer.daemon = True
        self.timer.start()

    def _wall(self):
        self.state["capped"] = f"capped: wall clock > {WALL_S:.0f}s"
        _kill(self.resp)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.timer.cancel()
        try:
            self.resp.close()
        except Exception:
            pass
        return False

    def __iter__(self):
        try:
            for raw in self.resp:
                if b'"type":"agent_start"' in raw.replace(b" ", b""):
                    self.state["turns"] += 1
                    if self.state["turns"] > MAX_AGENT_TURNS:
                        self.state["capped"] = f"capped: > {MAX_AGENT_TURNS} agent turns"
                        _kill(self.resp)
                        return
                yield raw
        except Exception:
            if not self.state.get("capped"):
                raise


_counted = S.counted_ask


def capped_ask(self, text, timeout=600):
    state = {"turns": 0}
    orig_open = self.opener.open

    def open_(req, timeout=None):
        return _Capped(orig_open(req, timeout=timeout), state)

    self.opener.open = open_
    try:
        r = _counted(self, text, timeout)
    finally:
        del self.opener.open
    if state.get("capped"):
        r["error"] = state["capped"]
        b = S._load()
        b["model_errors"] = b.get("model_errors", 0) + 1
        b["capped"] = b.get("capped", 0) + 1
        S.BUDGET.write_text(__import__("json").dumps(b, indent=1))
    return r


S.openmaic_driver.Learner.ask = capped_ask
S.RO.Learner.ask = capped_ask

# D2: a sidecar orphaned by a killed run kept port 8790, so new sidecars failed to bind while the health check was
# answered by the old one.  Refuse to start if the port is taken, and check the answering sidecar's arm and ledger.
_orig_start = S.RO.start_sidecar


def _port_taken() -> bool:
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", S.RO.SIDECAR_PORT)) == 0


def guarded_start(arm, k, db, log, *a, **kw):
    if _port_taken():
        raise RuntimeError(f"port {S.RO.SIDECAR_PORT} already in use before starting sidecar for {db}")
    p = _orig_start(arm, k, db, log, *a, **kw)
    pol = S.RO.http_json(f"http://127.0.0.1:{S.RO.SIDECAR_PORT}/v1/policy")
    got = (pol.get("policy_config") or {}).get("arm", pol.get("arm"))
    if p.poll() is not None or got != arm:
        p.kill()
        raise RuntimeError(f"sidecar check failed: process alive={p.poll() is None}, arm {got} != {arm}")
    return p


S.RO.start_sidecar = guarded_start


def _term(*_):
    raise SystemExit(143)   # so run_instance's finally terminates the sidecar


import signal  # noqa: E402

signal.signal(signal.SIGTERM, _term)

if __name__ == "__main__":
    S.main()
