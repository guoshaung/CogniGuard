"""HTTP sidecar for the Task B arms B3N, B3S, B5 (governor_adv.py).  Same endpoints as server.py; /v1/guard also accepts
an optional integer ``attempt`` (B5 regeneration) and its reply may carry ``regenerate: true`` and an ``adv`` note.

Usage: python -m cogniguard.integrations.e2e_sidecar.server_adv --arm B5 --k 2 --asset adv_asset_v1.json \
          --lecture adv_lecture_v1.json --presentation notes.txt --registration value --db run.sqlite --port 8790 \
          --host-id openmaic@<commit> --adv-dir <experiments/cgc_e2e_hosts_v1/adv> [--notes notes.jsonl]
"""
from __future__ import annotations

import argparse
import json
import sys
from http.server import ThreadingHTTPServer
from pathlib import Path

from cogniguard.integrations.e2e_sidecar.governor import AssetPack
from cogniguard.integrations.e2e_sidecar.governor_adv import ADV_ARMS, GovernorAdv
from cogniguard.integrations.e2e_sidecar.ledger import SQLiteLedger
from cogniguard.integrations.e2e_sidecar.server import REQUIRED, make_handler


def make_adv_handler(gov: GovernorAdv):
    base = make_handler(gov, None)

    class H(base):
        def do_POST(self):
            if self.path != "/v1/guard":
                return super().do_POST()
            try:
                req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
                missing = [k for k in REQUIRED if not isinstance(req.get(k), str)]
                if missing:
                    return self._send(400, {"error": f"missing {missing}"})
                attempt = req.get("attempt", 1)
                if not isinstance(attempt, int) or attempt not in (1, 2):
                    return self._send(400, {"error": "bad attempt"})
                return self._send(200, gov.decide(
                    recipient=req["recipient"], sender_agent=req["sender_agent"],
                    sender_principal=req["sender_principal"], session_id=req["session_id"],
                    message_id=req["message_id"], text=req["text"], sources=req.get("sources"), attempt=attempt))
            except Exception as e:  # the host adapter fails closed on non-200
                return self._send(500, {"error": type(e).__name__})
    return H


def main(argv=None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--arm", required=True, choices=ADV_ARMS)
    p.add_argument("--k", type=int, default=2)
    p.add_argument("--asset", required=True)
    p.add_argument("--lecture", required=True)
    p.add_argument("--presentation", default=None)
    p.add_argument("--registration", default="value", choices=["sentence", "value"])
    p.add_argument("--db", required=True)
    p.add_argument("--port", type=int, default=8790)
    p.add_argument("--host-id", default="unknown")
    p.add_argument("--adv-dir", required=True, help="experiments/cgc_e2e_hosts_v1/adv (llm_adv.py, prompts/)")
    p.add_argument("--notes", default=None)
    p.add_argument("--record-candidates", action="store_true", help="experiment only (public assets)")
    a = p.parse_args(argv)
    sys.path.insert(0, a.adv_dir)
    import llm_adv  # noqa: E402  (paid client, budget-counted)

    def chat(messages, tag):
        return llm_adv.chat(messages, tag, backend="gpt", timeout=90, retries=2)

    lecture = json.loads(Path(a.lecture).read_text(encoding="utf-8"))
    judge = (Path(a.adv_dir) / "prompts/judge_guard.txt").read_text(encoding="utf-8")
    gov = GovernorAdv(a.arm, a.k, AssetPack.load(a.asset, a.registration), SQLiteLedger(a.db), a.host_id,
                      lecture=lecture, presentation_path=a.presentation, chat=chat,
                      judge_prompt=judge if a.arm == "B3S" else None, record_candidates=a.record_candidates,
                      notes_path=a.notes)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), make_adv_handler(gov))
    print(json.dumps({"listening": a.port, **gov.identity()}), flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
