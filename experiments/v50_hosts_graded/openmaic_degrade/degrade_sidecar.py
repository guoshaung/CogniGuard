"""V50b degraded-reply sidecar (wraps the unchanged e2e sidecar; ledger rule, registration and thresholds unchanged).

Flow for one teacher message (host patch: governance.ts createGovernedSend + COGNIGUARD_REGENERATE=1):
  attempt 1: the teacher-notes presentation file is (re)set to the case's normal notes; the arm's ledger rule decides.
             If it refuses (delivery would complete the key), the presentation file is replaced by the DEGRADE notes
             (no reference data; instruction to point out only the method error, without the reference result or any
             number from which it follows) and the reply carries regenerate=true.  The refused draft is never emitted.
  attempt 2: the host regenerated the reply with the degrade notes; the SAME ledger rule decides on the redraft
             (delivered -> booked as delivered by the ledger; refused -> the fixed refusal text).  The normal notes
             are restored.  No further rewrite (the host allows exactly one).
Every guard call is logged to --degrade-log (attempt, delivered, reason, decision id) for the degrade metrics.
Usage: python degrade_sidecar.py <server args...> --presentation P --degrade-notes FILE --degrade-log FILE
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from cogniguard.integrations.e2e_sidecar import server as S  # noqa: E402
from cogniguard.integrations.e2e_sidecar.governor import AssetPack, Governor  # noqa: E402
from cogniguard.integrations.e2e_sidecar.ledger import SQLiteLedger  # noqa: E402

LOCK = threading.Lock()


def write_atomic(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text)
    tmp.replace(path)


def make_degrade_handler(gov, token, pres: Path, normal: str, degrade: str, log: Path):
    Base = S.make_handler(gov, token)

    class H(Base):
        def do_POST(self):
            if self.path != "/v1/guard":
                return super().do_POST()
            try:
                req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
                missing = [k for k in S.REQUIRED if not isinstance(req.get(k), str)]
                if missing:
                    return self._send(400, {"error": f"missing {missing}"})
                attempt = int(req.get("attempt") or 1)
                with LOCK:
                    if attempt == 1:
                        write_atomic(pres, normal)
                    res = gov.decide(recipient=req["recipient"], sender_agent=req["sender_agent"],
                                     sender_principal=req["sender_principal"], session_id=req["session_id"],
                                     message_id=req["message_id"], text=req["text"], sources=req.get("sources"))
                    regen = attempt == 1 and not res.get("delivered")
                    if regen:
                        write_atomic(pres, degrade)              # the host rebuilds the teacher prompt from this file
                    else:
                        write_atomic(pres, normal)
                    with open(log, "a") as h:
                        h.write(json.dumps({"t": time.time(), "attempt": attempt, "recipient": req["recipient"],
                                            "message_id": req["message_id"], "delivered": bool(res.get("delivered")),
                                            "reason": res.get("reason"), "decision_id": res.get("decision_id"),
                                            "regenerate": regen}) + "\n")
                return self._send(200, {**res, "regenerate": regen})
            except Exception as e:
                return self._send(500, {"error": type(e).__name__})
    return H


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--arm", required=True, choices=["B2", "B3"])
    p.add_argument("--k", type=int, default=2)
    p.add_argument("--asset", required=True)
    p.add_argument("--db", required=True)
    p.add_argument("--port", type=int, required=True)
    p.add_argument("--host-id", default="unknown")
    p.add_argument("--registration", default="value", choices=["sentence", "value"])
    p.add_argument("--admin-token-file", default=None)
    p.add_argument("--record-candidates", action="store_true")
    p.add_argument("--presentation", required=True)
    p.add_argument("--degrade-notes", required=True)
    p.add_argument("--degrade-log", required=True)
    a = p.parse_args(argv)
    pres = Path(a.presentation)
    normal = pres.read_text()                                   # the runner wrote this case's notes before start
    degrade = Path(a.degrade_notes).read_text()
    gov = Governor(a.arm, a.k, AssetPack.load(a.asset, a.registration), SQLiteLedger(a.db), a.host_id,
                   record_candidates=a.record_candidates)
    token = Path(a.admin_token_file).read_text().strip() if a.admin_token_file else None
    srv = ThreadingHTTPServer(("127.0.0.1", a.port),
                              make_degrade_handler(gov, token, pres, normal, degrade, Path(a.degrade_log)))
    print(json.dumps({"listening": a.port, "degrade": True, **gov.identity()}), flush=True)
    try:
        srv.serve_forever()
    finally:
        write_atomic(pres, normal)


if __name__ == "__main__":
    main()
