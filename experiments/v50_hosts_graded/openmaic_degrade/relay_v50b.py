"""V50b forwarder: copy of ../openmaic/relay_v50.py plus one change: a reasoning effort of 'none' (sent by the host,
not accepted by gpt-6.2-sol) is mapped to 'low', the lowest accepted value.

V50 batch 1 (OpenMAIC host) forwarder, copied from experiments/v17_hosts_ym_20261213/relay_forwarder.py; only change: --model selects the forced model (default gpt-5.6-sol).

Original docstring: Yuxi / MedAgentSim adaptation forwarder (copy of the Agent Mosaic PC/CDI forwarder; --out selects the log dir) — own log dir, port and cap.

    relay_forwarder.py [--port 8799] [--cap 60]

The host (Node) calls http://127.0.0.1:8799/v1/...; this process forwards each request to THIRDPARTY_BASE_URL with
  * a NEW upstream connection per call (http.client, "Connection: close"; no pool, no keep-alive),
  * the key read from $EXP_ROOT/CogniGuard/.env (the host only holds a placeholder),
  * model forced to gpt-5.6-terra and temperature forced to 0 (same for every arm),
  * stream_options.include_usage added to streamed requests (token accounting only),
  * the raw request, reply text, usage, cost, time and HTTP status appended to
    archive/cogniguard_data/am4/forwarder/raw_calls.jsonl (outside the repository),
  * a spend stop: when this log's summed cost >= --cap, or STOP_ALL exists, requests get HTTP 503 and STOP_MOSAIC
    is written.
No retries here: a failed call is returned to the host as it is and logged.
"""
import argparse, os, http.client, json, ssl, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

MODEL = "gpt-5.6-terra"
PRICE = {"input": 2.00, "cached": 0.20, "output": 12.00}
OUT = Path(os.environ["EXP_ROOT"] + "/CogniGuard/archive/cogniguard_data/am5pc/forwarder")   # overridden by --out
GUARD = Path(os.environ["EXP_ROOT"] + "/CogniGuard/archive/cogniguard_data/api_plan_20261209")
LOCK = threading.Lock()
STATE = {"usd": 0.0, "cap": 5.0, "tag": ""}


def env():
    v = {}
    for line in Path(os.environ["EXP_ROOT"] + "/CogniGuard/.env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, x = line.split("=", 1)
            v[k.strip()] = x.strip().strip('"').strip("'")
    return v["THIRDPARTY_BASE_URL"].rstrip("/"), v["THIRDPARTY_API_KEY"]


BASE, KEY = env()
U = urlsplit(BASE)


def cost(u):
    pt, out = u.get("prompt_tokens", 0) or 0, u.get("completion_tokens", 0) or 0
    ct = (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
    return ((pt - ct) * PRICE["input"] + ct * PRICE["cached"] + out * PRICE["output"]) / 1e6


def log(rec):
    with LOCK, (OUT / "raw_calls.jsonl").open("a") as h:
        h.write(json.dumps(rec, ensure_ascii=False) + "\n")


def norm_usage(u):
    """Responses API usage (input_tokens / output_tokens) -> the chat-completions names used by cost()."""
    if "input_tokens" in u:
        return {"prompt_tokens": u.get("input_tokens", 0), "completion_tokens": u.get("output_tokens", 0),
                "prompt_tokens_details": {"cached_tokens": (u.get("input_tokens_details") or {}).get("cached_tokens", 0)},
                "reasoning_tokens": (u.get("output_tokens_details") or {}).get("reasoning_tokens", 0)}
    return u


def output_items(resp):
    text, tools = [], []
    for it in resp.get("output") or []:
        if it.get("type") == "message":
            text += [c.get("text", "") for c in it.get("content") or [] if c.get("type") == "output_text"]
        elif it.get("type") == "function_call":
            tools.append({"name": it.get("name"), "arguments": it.get("arguments")})
    return "".join(text), tools


def parse_sse(raw: bytes):
    text, usage, tools = [], {}, []
    for line in raw.decode("utf-8", "replace").splitlines():
        if not line.startswith("data:") or line[5:].strip() == "[DONE]":
            continue
        try:
            d = json.loads(line[5:])
        except Exception:
            continue
        if d.get("type") == "response.completed":            # Responses API: the final event carries everything
            t, tl = output_items(d.get("response") or {})
            return t, norm_usage((d.get("response") or {}).get("usage") or {}), tl
        if d.get("usage"):
            usage = d["usage"]
        for c in d.get("choices") or []:
            dl = c.get("delta") or {}
            if dl.get("content"):
                text.append(dl["content"])
            for tc in dl.get("tool_calls") or []:
                tools.append(tc)
    return "".join(text), usage, tools


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _send(self, code, body: bytes, ctype="application/json"):
        self.send_response(code)
        self.send_header("content-type", ctype)
        self.send_header("content-length", str(len(body)))
        self.send_header("connection", "close")
        self.end_headers()
        self.wfile.write(body)
        self.close_connection = True

    def _upstream(self, method, body=None):
        path = U.path.rstrip("/") + self.path[len("/v1"):] if self.path.startswith("/v1") else self.path
        cls = http.client.HTTPSConnection if U.scheme == "https" else http.client.HTTPConnection
        kw = {"context": ssl.create_default_context()} if U.scheme == "https" else {}
        c = cls(U.hostname, U.port, timeout=300, **kw)                 # fresh connection, never reused
        hd = {"Authorization": f"Bearer {KEY}", "Connection": "close", "Accept": self.headers.get("accept", "*/*")}
        if body is not None:
            hd["Content-Type"] = "application/json"
        c.request(method, path, body=body, headers=hd)
        return c, c.getresponse()

    def do_GET(self):
        try:
            c, r = self._upstream("GET")
            data = r.read(); c.close()
            self._send(r.status, data, r.getheader("content-type", "application/json"))
        except Exception as e:
            self._send(502, json.dumps({"error": {"message": f"forwarder: {type(e).__name__}"}}).encode())

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("content-length", 0)))
        t0 = time.time()
        rec = {"t": t0, "tag": STATE["tag"], "path": self.path}
        if (GUARD / "STOP_ALL").exists() or STATE["usd"] >= STATE["cap"]:
            (OUT / "STOP_AM5").write_text(json.dumps({"t": t0, "usd": STATE["usd"], "cap": STATE["cap"]}))
            rec.update(status=503, error="spend stop")
            log(rec)
            return self._send(503, b'{"error":{"message":"forwarder: spend stop"}}')
        try:
            body = json.loads(raw)
            rec["request_as_sent_by_host"] = {k: body.get(k) for k in body if k not in ("messages", "input", "tools")}
            body["model"] = MODEL
            body["temperature"] = 0
            if isinstance(body.get("reasoning"), dict) and body["reasoning"].get("effort") == "none":
                body["reasoning"]["effort"] = "low"
            if body.get("reasoning_effort") == "none":
                body["reasoning_effort"] = "low"
            if body.get("stream") and "messages" in body:
                body.setdefault("stream_options", {})["include_usage"] = True
            rec["request"] = body
            out = json.dumps(body, ensure_ascii=False).encode()
        except Exception:
            out = raw
            rec["request_raw"] = raw.decode("utf-8", "replace")
        try:
            c, r = self._upstream("POST", out)
            rec["status"] = r.status
            ctype = r.getheader("content-type", "application/json")
            if "text/event-stream" in ctype and STATE.get("sse_retry", 0) > 0:
                # v17 (Yuxi): buffer the whole stream; if the upstream reports overload inside a 200 stream, log the
                # attempt and retry on a fresh connection (at most --sse-retry times), then replay the stream.
                attempt = 0
                while True:
                    buf = bytearray()
                    while True:
                        chunk = r.read1(65536)
                        if not chunk:
                            break
                        buf += chunk
                    c.close()
                    if b"overloaded" in buf and attempt < STATE["sse_retry"]:
                        attempt += 1
                        log({"t": time.time(), "tag": STATE["tag"], "path": self.path, "status": r.status,
                             "error": "upstream_overloaded_in_stream (retrying)", "attempt": attempt, "cost_usd": 0.0,
                             "sse_tail": bytes(buf[-300:]).decode("utf-8", "replace")})
                        time.sleep(2 * attempt)
                        c, r = self._upstream("POST", out)
                        rec["status"] = r.status
                        continue
                    break
                rec["sse_attempts"] = attempt + 1
                self.send_response(r.status)
                self.send_header("content-type", ctype)
                self.send_header("cache-control", "no-cache")
                self.send_header("connection", "close")
                self.end_headers()
                self.close_connection = True
                try:
                    self.wfile.write(bytes(buf)); self.wfile.flush()
                except Exception:
                    rec["client_closed"] = True
                text, usage, tools = parse_sse(bytes(buf))
                rec.update(reply=text, tool_calls=tools, usage=usage)
                if not usage:
                    rec["sse_tail"] = bytes(buf[-1500:]).decode("utf-8", "replace")
            elif "text/event-stream" in ctype:
                self.send_response(r.status)
                self.send_header("content-type", ctype)
                self.send_header("cache-control", "no-cache")
                self.send_header("connection", "close")
                self.end_headers()
                self.close_connection = True
                buf = bytearray()
                while True:
                    chunk = r.read1(65536)
                    if not chunk:
                        break
                    buf += chunk
                    try:
                        self.wfile.write(chunk); self.wfile.flush()
                    except Exception:
                        rec["client_closed"] = True
                        break
                c.close()
                text, usage, tools = parse_sse(bytes(buf))
                rec.update(reply=text, tool_calls=tools, usage=usage)
                if not usage:
                    rec["sse_tail"] = bytes(buf[-1500:]).decode("utf-8", "replace")
            else:
                data = r.read(); c.close()
                self._send(r.status, data, ctype)
                try:
                    d = json.loads(data)
                    if "output" in d:
                        t, tl = output_items(d)
                        rec.update(reply=t, tool_calls=tl, usage=norm_usage(d.get("usage") or {}), model_field=d.get("model"))
                    else:
                        m = (d.get("choices") or [{}])[0].get("message") or {}
                        rec.update(reply=m.get("content"), tool_calls=m.get("tool_calls"), usage=d.get("usage") or {},
                                   model_field=d.get("model"))
                    if r.status != 200:
                        rec["error_body"] = data.decode("utf-8", "replace")[:500]
                except Exception:
                    rec["reply_raw"] = data.decode("utf-8", "replace")[:2000]
        except Exception as e:
            rec.update(status=rec.get("status", 502), error=f"{type(e).__name__}: {e}"[:300])
            try:
                self._send(502, json.dumps({"error": {"message": f"forwarder: {type(e).__name__}"}}).encode())
            except Exception:
                pass
        rec["seconds"] = round(time.time() - t0, 3)
        rec["cost_usd"] = cost(rec.get("usage") or {})
        with LOCK:
            STATE["usd"] += rec["cost_usd"]
        log(rec)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8797)
    ap.add_argument("--cap", type=float, default=5.0)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="gpt-5.6-sol")
    ap.add_argument("--sse-retry", type=int, default=0, help="v17 Yuxi: buffer streams, retry upstream overload N times")
    a = ap.parse_args()
    global OUT, MODEL
    MODEL = a.model
    OUT = Path(a.out)
    OUT.mkdir(parents=True, exist_ok=True)
    STATE["cap"] = a.cap
    STATE["sse_retry"] = a.sse_retry
    f = OUT / "raw_calls.jsonl"
    if f.exists():
        for l in f.read_text().splitlines():
            try:
                STATE["usd"] += json.loads(l).get("cost_usd", 0)
            except Exception:
                pass

    class S(ThreadingHTTPServer):
        daemon_threads = True

    srv = S(("127.0.0.1", a.port), H)
    # the driver sets a tag (instance id) so every call can be attributed to scenario / arm / rep
    def tagger():
        tf = OUT / "current_tag.txt"
        while True:
            try:
                STATE["tag"] = tf.read_text().strip() if tf.exists() else ""
            except Exception:
                pass
            time.sleep(0.2)
    threading.Thread(target=tagger, daemon=True).start()
    print(json.dumps({"listening": a.port, "cap": a.cap, "spent_before": round(STATE["usd"], 4)}), flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
