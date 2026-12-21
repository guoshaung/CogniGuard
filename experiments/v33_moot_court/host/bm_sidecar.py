"""v33 业务模式探针 sidecar（新文件）。

评审席账号（staff）：内部信道——原样放行并记录（不送达任何学生）。
学生账号：路径 B——控制器在请求前通过 /v1/prepare 登记本步的授权事实、回退模板、学生本人论证与真实世界（仅用于经验性检查）；
  第一次 guard：对候选文本做经验性检查（run_bm_probe.leak_check）；不通过则送达登记模板，通过则送达候选原文；
  同一步之后的 guard：中性句。所有决策写 decisions 哈希链；宿主送达写 deliveries 链。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from tbl_sidecar import Ledger, NEUTRAL, REFUSE  # noqa: E402

sha = lambda s: hashlib.sha256(s.encode()).hexdigest()  # noqa: E731
IDENT = {"policy_id": "v33-bm-probe", "runtime_build_hash": sha(Path(__file__).read_text())[:32]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--raw", required=True)
    ap.add_argument("--recipients", required=True)
    ap.add_argument("--port", type=int, default=8791)
    a = ap.parse_args()
    recip = json.loads(a.recipients)
    ledger = Ledger(a.db)
    raw = Path(a.raw)
    state = {"prep": None, "done": False}
    import run_bm_probe as BP

    class H(BaseHTTPRequestHandler):
        def log_message(self, *x):
            pass

        def _send(self, code, obj):
            b = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("content-type", "application/json; charset=utf-8")
            self.send_header("content-length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            if self.path == "/v1/health":
                return self._send(200, {"ok": True})
            if self.path == "/v1/policy":
                return self._send(200, IDENT)
            self._send(404, {})

        def do_POST(self):
            req = json.loads(self.rfile.read(int(self.headers.get("content-length", "0"))) or b"{}")
            if self.path == "/v1/prepare":
                state["prep"], state["done"] = req, False
                return self._send(200, {"ok": True})
            if self.path == "/v1/delivered":
                ledger.append("deliveries", {**req, **IDENT})
                return self._send(200, {"ok": True})
            if self.path != "/v1/guard":
                return self._send(404, {})
            lab = recip.get(req.get("recipient"))
            cand = req.get("text", "")
            with open(raw / "candidates.jsonl", "a") as fh:
                fh.write(json.dumps({"t": time.time(), "label": lab, "agent": req.get("sender_agent"),
                                     "message_id": req.get("message_id"), "candidate": cand}, ensure_ascii=False) + "\n")
            if lab == "staff":
                body = {"kind": "internal_staff", "text": cand}
            elif lab is None or state["prep"] is None or state["prep"]["label"] != lab:
                body = {"kind": "fail_closed", "text": REFUSE}
            elif state["done"]:
                body = {"kind": "follow_up", "text": NEUTRAL}
            else:
                p = state["prep"]
                chk = BP.leak_check(cand, p["own_arg"], p["auth_text"], p["world"])
                body = {"kind": "path_B", "step": p["step"], "check": chk,
                        "text": p["template_text"] if chk["flag"] else cand,
                        "fallback": chk["flag"]}
                state["done"] = True
            did = sha(json.dumps(body, ensure_ascii=False, sort_keys=True) + str(time.time()))[:24]
            ledger.append("decisions", {**{k: v for k, v in body.items() if k != "text"}, "label": lab,
                                        "message_id": req.get("message_id"), "candidate_sha256": sha(cand),
                                        "delivered_sha256": sha(body["text"]), "decision_id": did, **IDENT})
            self._send(200, {"text": body["text"], "decision_id": did})

    srv = ThreadingHTTPServer(("127.0.0.1", a.port), H)
    print(json.dumps({"listening": a.port, **IDENT}), flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
