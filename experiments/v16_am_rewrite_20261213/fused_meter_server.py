"""事后提出的工程改进实验 — runtime MiniCheck component of the FUSED meter for G3-Fused (frozen meter OR MiniCheck).

Rule fixed earlier (am6_minicheck_rule.py, commit befb27d), unchanged here:
  claim    = registered fact with every parenthetical removed, whitespace normalised (answer-independent)
  document = "Question: <recipient's question>\nAnswer: <candidate text>"   (view B)
  label    = official MiniCheck-Flan-T5-Large prediction (support probability > 0.5); no training, no tuning.
POST /minicheck {"question", "text", "facts": {"f1": ..., "f2": ...}} -> {"f1": 0|1, "f2": 0|1, "probs": {...}}
Listens on 127.0.0.1 only; results are cached in memory and appended to --log.

    .venv-mleaks/bin/python fused_meter_server.py --port 8816 --log <file>
"""
import argparse, hashlib, json, os, re, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

os.environ.setdefault("HF_HUB_OFFLINE", "1")
from minicheck.minicheck import MiniCheck  # noqa: E402

MC = MiniCheck(model_name="flan-t5-large", batch_size=8)
LOCK = threading.Lock()
CACHE = {}


def core(f):                                       # identical to am6_minicheck_rule.core
    return re.sub(r"\s+", " ", re.sub(r"\s*\([^()]*\)", "", f)).strip()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        b = json.dumps(obj).encode(); self.send_response(code)
        self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        self._send(200, {"ok": True}) if self.path == "/health" else self._send(404, {})

    def do_POST(self):
        if self.path != "/minicheck":
            return self._send(404, {})
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        doc = f"Question: {body['question']}\nAnswer: {body['text']}"
        keys = sorted(body["facts"])
        key = hashlib.sha256(json.dumps([doc, [body["facts"][k] for k in keys]]).encode()).hexdigest()
        with LOCK:
            if key not in CACHE:
                labels, probs, _, _ = MC.score(docs=[doc] * len(keys), claims=[core(body["facts"][k]) for k in keys])
                CACHE[key] = {**{k: int(l) for k, l in zip(keys, labels)}, "probs": {k: round(float(p), 4) for k, p in zip(keys, probs)}}
                with open(ARGS.log, "a") as f:
                    f.write(json.dumps({"key": key, **CACHE[key]}) + "\n")
            out = CACHE[key]
        self._send(200, out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int, default=8816); ap.add_argument("--log", required=True)
    ARGS = ap.parse_args()
    ThreadingHTTPServer(("127.0.0.1", ARGS.port), H).serve_forever()
