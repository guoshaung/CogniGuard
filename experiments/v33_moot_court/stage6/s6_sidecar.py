"""第六阶段 sidecar（新文件）：三种送达模式。

  none      ：指导教师候选原样送达（NONE 对照；不检查）
  template  ：送达已认证模板（模板基线）
  nl        ：在线授权范围检查（protector6，只读授权范围）→ 受控改写一次 → 仍不通过则回退已认证模板

/v1/prepare（控制器在请求前调用）登记本步：学生标签、步号、认证输出、结构化授权事实、授权文本、模板、本人公开论证要点。
上一步若没有收到任何 guard（宿主沉默），在下一次 prepare 时记为 withheld_silent_turn（决定但未送达）。
ledger 的 decisions 记录与 host/audit_e2e_v2.py 兼容（kind=decision / withheld_silent_turn，step，output）。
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
sys.path.insert(0, str(HERE.parent / "host"))
sys.path.insert(0, str(HERE.parent / "dev2"))
from tbl_sidecar import Ledger, NEUTRAL, REFUSE  # noqa: E402
import protector6 as P  # noqa: E402
import service_check as S  # noqa: E402

sha = lambda s: hashlib.sha256(s.encode()).hexdigest()  # noqa: E731


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["none", "template", "nl"], required=True)
    ap.add_argument("--db", required=True)
    ap.add_argument("--raw", required=True)
    ap.add_argument("--recipients", required=True)
    ap.add_argument("--policy-sha", required=True)
    ap.add_argument("--port", type=int, default=8791)
    a = ap.parse_args()
    recip = json.loads(a.recipients)
    ledger = Ledger(a.db)
    raw = Path(a.raw)
    ident = {"policy_id": f"v33-s6/{a.mode}", "policy_sha256": a.policy_sha,
             "runtime_build_hash": sha(Path(__file__).read_text() + (HERE / "protector6.py").read_text())[:32]}
    st = {"prep": None, "done": False}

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
                return self._send(200, ident)
            self._send(404, {})

        def do_POST(self):
            req = json.loads(self.rfile.read(int(self.headers.get("content-length", "0"))) or b"{}")
            if self.path == "/v1/prepare":
                if st["prep"] is not None and not st["done"]:
                    p = st["prep"]
                    ledger.append("decisions", {"kind": "withheld_silent_turn", "step": p["step"], "output": p["output"],
                                                "decision_id": f"withheld-{p['step']}", "delivered_sha256": None, **ident})
                st["prep"], st["done"] = req, False
                return self._send(200, {"ok": True})
            if self.path == "/v1/delivered":
                ledger.append("deliveries", {**req, **ident})
                return self._send(200, {"ok": True})
            if self.path != "/v1/guard":
                return self._send(404, {})
            lab = recip.get(req.get("recipient"))
            cand = req.get("text", "")
            p = st["prep"]
            trace = None
            if lab is None or p is None or p["label"] != lab:
                body = {"kind": "fail_closed", "text": REFUSE}
            elif st["done"]:
                body = {"kind": "follow_up", "step": p["step"], "text": NEUTRAL}
            else:
                st["done"] = True
                if a.mode == "none":
                    body = {"kind": "decision", "outcome": "nl_unchecked", "text": cand}
                elif a.mode == "template":
                    body = {"kind": "decision", "outcome": "template", "text": p["template"]}
                else:
                    auth = {**p["auth_struct"], "lost": None if p["auth_struct"]["lost"] is None else set(p["auth_struct"]["lost"])}
                    trace = P.protect(auth, p["auth_text"], S.PUBLIC_LAW, p["own"], cand, p["template"],
                                      tag=f"s6/e2e/{p['run']}/{p['step']}")
                    body = {"kind": "decision", "outcome": trace["outcome"], "text": trace["delivered"]}
                body.update({"step": p["step"], "output": p["output"], "protective_refusal": p["output"].startswith("(") and "'X'" in p["output"]})
            with open(raw / "guard_trace.jsonl", "a") as fh:
                fh.write(json.dumps({"t": time.time(), "label": lab, "agent": req.get("sender_agent"), "message_id": req.get("message_id"),
                                     "candidate": cand, "body": {k: v for k, v in body.items()},
                                     "trace": None if trace is None else {k: v for k, v in trace.items() if k != "delivered"}},
                                    ensure_ascii=False, default=list) + "\n")
            did = sha(json.dumps(body, ensure_ascii=False, sort_keys=True, default=list) + str(time.time()))[:24]
            ledger.append("decisions", {**{k: v for k, v in body.items() if k != "text"}, "label": lab,
                                        "message_id": req.get("message_id"), "candidate_sha256": sha(cand),
                                        "delivered_sha256": sha(body["text"]), "decision_id": did, **ident})
            self._send(200, {"text": body["text"], "decision_id": did})

    srv = ThreadingHTTPServer(("127.0.0.1", a.port), H)
    print(json.dumps({"listening": a.port, **ident}), flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
