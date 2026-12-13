"""Local OpenAI-compatible embedding endpoint for the Yuxi adaptation (experiment infrastructure, not part of the
method).  Model: BAAI/bge-small-en-v1.5 from the local HF cache (no download, no API cost), CLS pooling + L2
normalisation as in the model card, dimension 384.  Listens on 127.0.0.1 only (colima reaches it as
host.lima.internal).  Every request is logged (count, input sizes) to --log.

    .venv-mleaks/bin/python embed_server.py --port 8809 --log <file>
"""
import argparse, json, os, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

os.environ.setdefault("HF_HUB_OFFLINE", "1")
import torch  # noqa: E402
from transformers import AutoModel, AutoTokenizer  # noqa: E402

NAME = "BAAI/bge-small-en-v1.5"
tok = AutoTokenizer.from_pretrained(NAME)
model = AutoModel.from_pretrained(NAME).eval()
LOCK = threading.Lock()


def embed(texts):
    with LOCK, torch.no_grad():
        b = tok(texts, padding=True, truncation=True, max_length=512, return_tensors="pt")
        v = model(**b).last_hidden_state[:, 0]
        return torch.nn.functional.normalize(v, dim=-1).tolist()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        b = json.dumps(obj).encode(); self.send_response(code)
        self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        self._send(200, {"ok": True, "model": NAME, "dimension": 384}) if self.path in ("/health", "/v1/models") else self._send(404, {})

    def do_POST(self):
        if not self.path.endswith("/embeddings"):
            return self._send(404, {"error": "not found"})
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        inp = body.get("input", [])
        texts = [inp] if isinstance(inp, str) else list(inp)
        t0 = time.time(); vecs = embed(texts) if texts else []
        with open(ARGS.log, "a") as f:
            f.write(json.dumps({"t": t0, "n": len(texts), "chars": sum(len(x) for x in texts), "ms": round((time.time() - t0) * 1e3, 1)}) + "\n")
        self._send(200, {"object": "list", "model": body.get("model", NAME),
                         "data": [{"object": "embedding", "index": i, "embedding": v} for i, v in enumerate(vecs)],
                         "usage": {"prompt_tokens": 0, "total_tokens": 0}})


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int, default=8809); ap.add_argument("--log", required=True)
    ARGS = ap.parse_args()
    ThreadingHTTPServer(("127.0.0.1", ARGS.port), H).serve_forever()
