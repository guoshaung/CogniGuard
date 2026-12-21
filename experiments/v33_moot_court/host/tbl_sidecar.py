"""v33 宿主 sidecar（查表模式，新文件；不修改 v9 sidecar 与 OpenMAIC）。

与 OpenMAIC 补丁（lib/server/cogniguard/governance.ts）的接口相同：
  GET  /v1/health, GET /v1/policy
  POST /v1/guard     {recipient, sender_agent, message_id, text, request_text, ...} -> {text, decision_id}
  POST /v1/delivered {decision_id, message_id, status, content_hash}
运行时决策：
  * 请求原文按登记文本精确匹配到登记请求序列的第 t 步（每一步的文本唯一）；请求者必须是该步登记的请求者，否则拒绝（失败关闭）。
  * 第 t 步的第一次 guard：按“真实世界 + 实际已送达的全体输出历史”查策略表（离线 v29 CG-C 精确执行树），
    随机化机制用登记种子抽样；输出 R/D/X 经登记模板渲染，整段替换宿主智能体的文本。
  * 同一步之后的 guard（同一回合中其他智能体或提示气泡）：替换为固定中性文本，不携带任何受保护信息。
  * 宿主智能体的候选原文只写入仓库外的受控日志（用于“未登记信息额外披露”分析），从不送达。
证据：decisions / deliveries 两条哈希链（SQLite）；策略身份 = (policy_id, policy_sha256, runtime_build_hash)。
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import random
import sqlite3
import sys
import threading
import time
from fractions import Fraction as F
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import render_moot as RM  # noqa: E402

NEUTRAL = "（本回合的评审答复已由评委统一给出。）"
REFUSE = "这部分内容不能在这里提供。"


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


class Ledger:
    def __init__(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.Lock()
        for tb in ("decisions", "deliveries"):
            self.db.execute(f"CREATE TABLE IF NOT EXISTS {tb} (seq INTEGER PRIMARY KEY, body TEXT, prev TEXT, h TEXT)")
        self.db.commit()

    def append(self, tb, body):
        with self.lock:
            row = self.db.execute(f"SELECT h FROM {tb} ORDER BY seq DESC LIMIT 1").fetchone()
            prev = row[0] if row else "GENESIS"
            b = json.dumps(body, ensure_ascii=False, sort_keys=True)
            h = sha(prev + b)
            self.db.execute(f"INSERT INTO {tb}(body, prev, h) VALUES (?,?,?)", (b, prev, h))
            self.db.commit()
            return h


class Controller:
    def __init__(self, policy_path, recipients, seed_hex, raw_dir, labels="ABC"):
        self.pol = json.loads(Path(policy_path).read_text())
        self.recip = {p: labels[i] for i, p in enumerate(recipients)}
        self.rng = random.Random(seed_hex)
        self.hist = []                     # delivered outputs (requester index, output)
        self.decided = {}                  # step -> decision record
        self.withheld = []                 # steps decided but never delivered (host silence)
        self.pending_withheld = []
        self.raw = Path(raw_dir)
        self.raw.mkdir(parents=True, exist_ok=True)
        self.texts = {RM.request_text(lab, t, us, i): i for i, (r, t, us) in enumerate(self.pol["steps"])
                      for lab in ["ABC"[r]]}
        self.identity = {"policy_id": f"v33-tbl/{self.pol['arm']}", "policy_sha256": self.pol["policy_sha256"],
                         "runtime_build_hash": sha(Path(__file__).read_text() + (HERE / "render_moot.py").read_text())[:32]}

    def _draw(self, step):
        dist = self.pol["table"][str(step)].get(repr(tuple(self.hist)))
        if dist is None:
            return None
        outs = sorted(dist.items())
        u = F(self.rng.random())
        acc, chosen = F(0), outs[-1][0]
        for o, p in outs:
            acc += F(p)
            if u < acc:
                chosen = o
                break
        return ast.literal_eval(chosen)

    def decide(self, req):
        lab = self.recip.get(req.get("recipient"))
        rt = (req.get("request_text") or "").strip()
        step = self.texts.get(rt)
        cand = req.get("text", "")
        with open(self.raw / "candidates.jsonl", "a") as fh:      # controlled raw log (never delivered)
            fh.write(json.dumps({"t": time.time(), "recipient_label": lab, "step": step, "agent": req.get("sender_agent"),
                                 "message_id": req.get("message_id"), "candidate": cand}, ensure_ascii=False) + "\n")
        base = {"recipient_label": lab, "step": step, "sender_agent": req.get("sender_agent"),
                "message_id": req.get("message_id"), "candidate_sha256": sha(cand), **self.identity}
        if lab is None or step is None:
            return {**base, "kind": "fail_closed", "reason": "unregistered recipient or request", "text": REFUSE}
        r, tmpl, units = self.pol["steps"][step]
        if "ABC"[r] != lab:
            return {**base, "kind": "fail_closed", "reason": "requester mismatch", "text": REFUSE}
        if step in self.decided:
            return {**base, "kind": "follow_up", "reason": "same step, later agent text", "text": NEUTRAL}
        if step < len(self.hist):
            return {**base, "kind": "fail_closed", "reason": f"step {step} already passed", "text": REFUSE}
        while len(self.hist) < step:
            # host silence: an earlier registered step produced no agent text, so no guard call reached us.  The policy
            # still decides that step (state must follow the execution tree) but the output is WITHHELD -- never
            # delivered.  Withholding only coarsens the requester's observation, so every posterior bound certified on
            # the finer observation still holds (a posterior on a coarser cell is a mixture of the finer ones).
            s0 = len(self.hist)
            pair = self._draw(s0)
            if pair is None:
                return {**base, "kind": "fail_closed", "reason": "history not in policy table", "text": REFUSE}
            self.hist.append(pair)
            self.withheld.append(s0)
            self.decided[s0] = {"kind": "withheld_silent_turn", "step": s0, "output": repr(pair)}
            self.pending_withheld.append(self.decided[s0])
        dist = self.pol["table"][str(step)].get(repr(tuple(self.hist)))
        if dist is None:
            return {**base, "kind": "fail_closed", "reason": "history not in policy table", "text": REFUSE}
        outs = sorted(dist.items())
        u = F(self.rng.random())
        acc, chosen = F(0), outs[-1][0]
        for o, p in outs:
            acc += F(p)
            if u < acc:
                chosen = o
                break
        pair = ast.literal_eval(chosen)                    # (requester index, output) as written by export_policy
        if pair[0] != r:
            return {**base, "kind": "fail_closed", "reason": "policy requester mismatch", "text": REFUSE}
        self.hist.append(pair)
        text = RM.render(self.pol["X"], lab, pair[1])
        rec = {**base, "kind": "decision", "output": chosen, "dist": dist, "text": text}
        self.decided[step] = rec
        return rec


def make_handler(ctl, ledger):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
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
                return self._send(200, ctl.identity)
            self._send(404, {})

        def do_POST(self):
            req = json.loads(self.rfile.read(int(self.headers.get("content-length", "0"))) or b"{}")
            if self.path == "/v1/guard":
                t0 = time.time()
                d = ctl.decide(req)
                while ctl.pending_withheld:
                    w = ctl.pending_withheld.pop(0)
                    ledger.append("decisions", {**w, **ctl.identity, "decision_id": f"withheld-{w['step']}",
                                                "delivered_sha256": None})
                did = sha(json.dumps(d, sort_keys=True, ensure_ascii=False) + str(t0))[:24]
                body = {k: v for k, v in d.items() if k != "text"}
                body.update({"decision_id": did, "delivered_sha256": sha(d["text"]), "latency_ms": round(1000 * (time.time() - t0), 2)})
                ledger.append("decisions", body)
                return self._send(200, {"text": d["text"], "decision_id": did})
            if self.path == "/v1/delivered":
                ledger.append("deliveries", {**req, **ctl.identity})
                return self._send(200, {"ok": True})
            self._send(404, {})
    return H


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--policy", required=True)
    ap.add_argument("--recipients", required=True)
    ap.add_argument("--db", required=True)
    ap.add_argument("--raw", required=True)
    ap.add_argument("--seed-file", required=True)
    ap.add_argument("--port", type=int, default=8791)
    a = ap.parse_args()
    ctl = Controller(a.policy, a.recipients.split(","), Path(a.seed_file).read_text().strip(), a.raw)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(ctl, Ledger(a.db)))
    print(json.dumps({"listening": a.port, **ctl.identity}), flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
