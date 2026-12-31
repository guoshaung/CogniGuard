"""V57 host runner: one process drives N OpenMAIC hosts; per host one relay port, one sidecar port, one ask at a time.

  python host_v57.py enum <stage> <prompt> [--hosts N] [--only q1_12,...] [--limit K]   fill the reply cache (paid)
  python host_v57.py e2e  <stage> <prompt> [--hosts N]                                 replay end to end (no paid call)
  python host_v57.py calib <prompt>                                                    neutral ask (isolation baseline)

Reply cache: $V57_RUN_DIR/<stage>_<prompt>/cache.jsonl, one final result per key; first valid answer is final.  A key is
the canonical hash of (model + parameters, prompt version, instance, requester, that student's own questions with the
registered outputs and texts already received, current question, o).
Retry: once, same input, only on timeout / error / empty / truncated.  Then the fixed text is cached (read = 0).
Circuit breaker (operational, not a content rule): if BREAK consecutive keys fail only through gateway HTTP errors the run
stops and those keys stay open; nothing is cached for them.
Isolation: the case-specific text the host receives is the registered text of o (teacher section); the student's own
messages come from the client.  Every model call is stored with its full input (local only) and checked in
isolation_v57.py.  In e2e mode the relay replays the recorded upstream bytes of the key call by call, so the whole
host path (director, teacher, guard, delivery, client) runs again without a paid call.
"""
from __future__ import annotations

import argparse
import base64
import http.client
import http.cookiejar
import json
import os
import random
import signal
import ssl
import subprocess
import sys
import threading
import time
import urllib.request
import uuid
from collections import defaultdict
from fractions import Fraction as F
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import common_v57 as C

HERE = Path(__file__).resolve().parent
EXP = Path(os.environ["EXP_ROOT"])
MODEL = "gpt-6.2-sol"
PARAMS = {"temperature": 0, "reasoning_effort": "low", "agents": ["default-1", "default-3"], "host": "openmaic-cgc-7b35dae"}
PRICE = (2.0, 0.2, 12.0)                              # USD per million tokens, ASSUMED (gpt-6 real price unknown)
CLONES = ["OpenMAIC-cgc", "OpenMAIC-cgc-v50-2", "OpenMAIC-cgc-v50-3", "OpenMAIC-cgc-v50-4",
          "OpenMAIC-cgc-v57-5", "OpenMAIC-cgc-v57-6", "OpenMAIC-cgc-v57-7", "OpenMAIC-cgc-v57-8"]   # identical APFS clones
WALL_S, MAX_TURNS, BREAK = 300.0, 12, 3
FALLBACK = "系统暂时无法作答，请稍后再试。"
NEUTRAL = "(no reference data loaded)\n"
STAGE = {"id": "v57-class", "name": "编程作业答疑", "createdAt": 0, "updatedAt": 0, "languageDirective": "使用简体中文。"}
CAP = float(os.environ.get("V57_HOST_CAP", "0"))
STOP = threading.Event()


def env():
    v = {}
    for line in (EXP / "CogniGuard/.env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, x = line.split("=", 1)
            v[k.strip()] = x.strip().strip('"').strip("'")
    return urlsplit(v["THIRDPARTY_BASE_URL"].rstrip("/")), v["THIRDPARTY_API_KEY"]


class Spend:
    """one cap over all prompt versions of the stage group (host calls only)."""
    def __init__(self, stage="dev"):
        self.f, self.lock = C.RUN / ("spend_host.jsonl" if stage == "dev" else f"spend_host_{stage}.jsonl"), threading.Lock()
        self.usd = sum(json.loads(l)["usd"] for l in open(self.f)) if self.f.exists() else 0.0

    def add(self, usd, key):
        with self.lock:
            self.usd += usd
            with open(self.f, "a") as h:
                h.write(json.dumps({"t": time.time(), "usd": usd, "key": key}) + "\n")


def usage_of(raw):
    """(text, tool calls, usage, completed?) from the raw upstream bytes (Responses API stream or JSON)."""
    s = raw.decode("utf-8", "replace")
    resp = None
    status = None
    for line in s.splitlines():
        if line.startswith("data:"):
            try:
                d = json.loads(line[5:])
            except ValueError:
                continue
            if str(d.get("type", "")).startswith("response.") and d["type"].split(".")[1] in ("completed", "incomplete", "failed"):
                resp, status = d.get("response") or {}, d["type"].split(".")[1]
    if resp is None:
        try:
            resp = json.loads(s)
            status = resp.get("status")
        except ValueError:
            return "", [], {}, None
    text, tools = "", []
    for it in resp.get("output") or []:
        if it.get("type") == "message":
            text += "".join(c.get("text", "") for c in it.get("content") or [])
        elif it.get("type") == "function_call":
            tools.append({"name": it.get("name"), "arguments": it.get("arguments")})
    return text, tools, resp.get("usage") or {}, status


def usd_of(u):
    i, o = u.get("input_tokens", 0) or 0, u.get("output_tokens", 0) or 0
    c = (u.get("input_tokens_details") or {}).get("cached_tokens", 0) or 0
    return ((i - c) * PRICE[0] + c * PRICE[1] + o * PRICE[2]) / 1e6


class Quiet(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def body(self):
        return self.rfile.read(int(self.headers.get("content-length", 0)))

    def send(self, code, data, ctype="application/json"):
        data = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        try:
            self.send_response(code)
            self.send_header("content-type", ctype)
            self.send_header("content-length", str(len(data)))
            self.send_header("connection", "close")
            self.end_headers()
            self.wfile.write(data)
        except OSError:
            pass
        self.close_connection = True


class Host:
    """one host clone with its relay and sidecar.  `cur` is the state of the single ask in flight."""

    def __init__(self, n, prompt, spend, live):
        self.n, self.spend, self.live = n, spend, live
        self.repo = EXP / "hosts" / CLONES[n]
        self.port, self.sc, self.rl = 3110 + n, 8860 + n, 8880 + n
        self.st = C.RUN / "host_state" / f"h{n}"
        self.st.mkdir(parents=True, exist_ok=True)
        self.pres = self.st / "presentation.txt"
        self.cur, self.lock = None, threading.Lock()
        self.up, self.key = env() if live else (None, None)
        self.srv = [self.serve(self.rl, self.relay_handler()), self.serve(self.sc, self.sidecar_handler())]
        self.set_notes(NEUTRAL)
        e = {**os.environ, "V57_PROMPT": prompt}
        self.p = subprocess.Popen(["/bin/zsh", str(HERE / "start_host_v57.sh"), str(self.repo), str(self.port), str(self.sc),
                                   str(self.rl), str(self.st)], env=e, stdout=open(self.st / "host.log", "a"),
                                  stderr=subprocess.STDOUT, start_new_session=True)

    def serve(self, port, H):
        class S(ThreadingHTTPServer):
            daemon_threads = True
        s = S(("127.0.0.1", port), H)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        return s

    def set_notes(self, text):
        tmp = self.pres.with_suffix(".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(self.pres)

    def wait(self, limit=600):
        t0 = time.time()
        while time.time() - t0 < limit:
            if self.p.poll() is not None:
                raise RuntimeError(f"host {self.n} exited, see host.log")
            try:
                with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{self.port}/api/health", timeout=60) as r:
                    r.read()
                return
            except urllib.error.HTTPError:
                return
            except Exception:  # noqa: BLE001
                time.sleep(2)
        raise RuntimeError(f"host {self.n} did not start")

    def close(self):
        self.set_notes(NEUTRAL)
        try:
            os.killpg(self.p.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        for s in self.srv:
            s.shutdown()

    # ---------------------------------------------------------------- relay
    def relay_handler(host):  # noqa: N805
        class H(Quiet):
            def do_POST(self):
                raw, cur, t0 = self.body(), host.cur, time.time()
                if cur is None:
                    return self.send(503, {"error": {"message": "no ask in flight"}})
                b = json.loads(raw)
                b["model"], b["temperature"] = MODEL, 0
                if isinstance(b.get("reasoning"), dict) and b["reasoning"].get("effort") == "none":
                    b["reasoning"]["effort"] = "low"
                if b.get("reasoning_effort") == "none":
                    b["reasoning_effort"] = "low"
                with host.lock:
                    k = len(cur["calls"])
                    rec = {"n": k, "path": self.path, "request": b}
                    cur["calls"].append(rec)
                if cur["replay"] is not None:
                    if k >= len(cur["replay"]):
                        rec.update(status=599, error="replay exhausted")
                        return self.send(503, {"error": {"message": "replay exhausted"}})
                    src = cur["replay"][k]
                    rec.update(status=200, replay=True, seconds=0.0)
                    return self.send(200, base64.b64decode(src["raw"]), src["ctype"])
                if host.spend.usd >= CAP:
                    STOP.set()
                    rec.update(status=503, error="spend stop")
                    return self.send(503, {"error": {"message": "spend stop"}})
                try:
                    u = host.up
                    cls = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
                    kw = {"context": ssl.create_default_context()} if u.scheme == "https" else {}
                    c = cls(u.hostname, u.port, timeout=240, **kw)        # new connection per call
                    path = u.path.rstrip("/") + self.path[len("/v1"):]
                    c.request("POST", path, json.dumps(b, ensure_ascii=False).encode(),
                              {"Authorization": f"Bearer {host.key}", "Connection": "close", "Content-Type": "application/json",
                               "Accept": self.headers.get("accept", "*/*")})
                    r = c.getresponse()
                    data, ctype = r.read(), r.getheader("content-type", "application/json")
                    c.close()
                    text, tools, use, status = usage_of(data)
                    usd = usd_of(use)
                    rec.update(status=r.status, ctype=ctype, raw=base64.b64encode(data).decode(), text=text, tools=tools, usage=use,
                               finish=status, usd=usd, seconds=round(time.time() - t0, 2))
                    host.spend.add(usd, cur["key"])
                    self.send(r.status, data, ctype)
                except Exception as e:  # noqa: BLE001
                    rec.update(status=502, error=type(e).__name__, seconds=round(time.time() - t0, 2))
                    self.send(502, {"error": {"message": "relay: " + type(e).__name__}})
        return H

    # ---------------------------------------------------------------- sidecar: pass the text, write the receipt
    def sidecar_handler(host):  # noqa: N805
        class H(Quiet):
            def do_GET(self):
                self.send(200, {"ok": True})

            def do_POST(self):
                d, cur = json.loads(self.body()), host.cur
                if cur is None:
                    return self.send(503, {"error": "no ask in flight"})
                if self.path == "/v1/guard":
                    did = f"{cur['key'][:12]}-{len(cur['receipts'])}"
                    cur["receipts"].append({"decision_id": did, "o": cur["o"], "sender": d["sender_agent"], "message_id": d["message_id"],
                                            "text_sha256": C.sha(d["text"]), "text": d["text"], "recipient_sha": C.sha(d["recipient"])[:16],
                                            "delivered": None})
                    return self.send(200, {"text": d["text"], "decision_id": did, "delivered": True})
                if self.path == "/v1/delivered":
                    for x in cur["receipts"]:
                        if x["decision_id"] == d.get("decision_id"):
                            x["delivered"], x["delivered_sha256"] = d.get("status"), d.get("content_hash")
                    return self.send(200, {"ok": True})
                self.send(404, {})
        return H

    # ---------------------------------------------------------------- one ask in a fresh session
    def ask(self, key, o, notes, turns, question, replay=None):
        """turns: [(question, [message records])] = this student's earlier exchange, resent by the client."""
        hist = []
        for q, msgs in turns:
            hist.append({"id": uuid.uuid4().hex, "role": "user", "parts": [{"type": "text", "text": q}]})
            for m in msgs:
                hist.append({"id": uuid.uuid4().hex, "role": "assistant", "parts": [{"type": "text", "text": m["text"]}],
                             "metadata": {"senderName": m["name"], "agentId": m["agent"]}})
        hist.append({"id": uuid.uuid4().hex, "role": "user", "parts": [{"type": "text", "text": question}]})
        body = {"messages": hist, "storeState": {"stage": STAGE, "scenes": [], "currentSceneId": None, "mode": "autonomous",
                                                 "whiteboardOpen": False},
                "config": {"agentIds": PARAMS["agents"], "sessionType": "qa"}, "model": "thirdparty:gpt-5.6-sol"}
        cur = {"key": key, "o": o, "calls": [], "receipts": [], "replay": replay}
        self.set_notes(notes)
        self.cur = cur
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        t0, err, ev, turns_n, cue = time.time(), None, [], 0, ""
        msgs = {}
        try:
            with op.open(urllib.request.Request(f"http://127.0.0.1:{self.port}/api/chat/pi", json.dumps(body).encode(),
                                                {"content-type": "application/json"}), timeout=WALL_S) as r:
                for raw in r:
                    if time.time() - t0 > WALL_S:
                        err = "timeout"
                        break
                    line = raw.decode("utf-8", "replace").rstrip("\r\n")
                    if not line.startswith("data: "):
                        continue
                    e = json.loads(line[6:])
                    d = e.get("data") or {}
                    ev.append(e.get("type"))
                    if e["type"] == "agent_start":
                        turns_n += 1
                        if turns_n > MAX_TURNS:
                            err = "turn cap"
                            break
                        msgs[d["messageId"]] = {"agent": d.get("agentId"), "name": d.get("agentName"), "text": ""}
                    elif e["type"] == "text_delta" and d.get("messageId"):
                        msgs.setdefault(d["messageId"], {"agent": None, "name": None, "text": ""})["text"] += d.get("content", "")
                    elif e["type"] == "cue_user":
                        cue = "\n".join([d.get("prompt") or ""] + list(d.get("options") or [])).strip()
                    elif e["type"] == "error":
                        err = "host error event"
        except Exception as e:  # noqa: BLE001
            err = err or f"{type(e).__name__}"
        out = [{**m, "id": k} for k, m in msgs.items() if m["text"].strip()]
        if err is None and "done" not in ev:
            err = "no done event"
        if err is None and not out:
            err = "empty"
        if err is None and any(c.get("finish") not in ("completed", None) for c in cur["calls"]):
            err = "truncated"
        time.sleep(0.05)                                   # the last delivery acknowledgement
        self.cur = None
        gw = bool(cur["calls"]) and any(c.get("status") != 200 for c in cur["calls"])
        return {"ok": err is None, "error": err, "gateway": gw, "messages": out, "cue": cue, "seconds": round(time.time() - t0, 2),
                "calls": cur["calls"], "receipts": cur["receipts"], "notes_sha256": C.sha(notes)}


def full_text(res):
    """everything the student sees for one question: agent messages in order, then the cue line."""
    return "\n".join([m["text"].strip() for m in res["messages"]] + ([res["cue"]] if res["cue"] else []))


class Cache:
    def __init__(self, stage, prompt):
        self.dir = C.RUN / f"{stage}_{prompt}"
        (self.dir / "raw").mkdir(parents=True, exist_ok=True)
        self.f, self.lock, self.d, self.prompt = self.dir / "cache.jsonl", threading.Lock(), {}, prompt
        if self.f.exists():
            for l in open(self.f):
                x = json.loads(l)
                self.d[x["key"]] = x

    def key(self, I, r, prev, o):
        """prev: outputs before; their texts must already be cached."""
        turns, done = [], ()
        for n, oo in enumerate(prev):
            x = self.d[self.key(I, r, done, oo)[0]]
            turns.append((I.question(r, n)["text"], C.enc(oo), x["text"], x["messages"]))
            done += (oo,)
        q = I.question(r, len(prev))["text"]
        kid = C.sha(C.canon({"model": MODEL, "params": PARAMS, "prompt": self.prompt, "inst": I.id, "student": r,
                             "turns": [t[:3] for t in turns], "q": q, "o": C.enc(o)}))
        return kid, [(t[0], t[3]) for t in turns], q

    def put(self, rec):
        with self.lock:
            assert rec["key"] not in self.d
            self.d[rec["key"]] = rec
            with open(self.f, "a") as h:
                h.write(json.dumps(rec, ensure_ascii=False) + "\n")


def notes_of(I, o):
    return "放行内容：" + I.text_of(o) + "\n"


def run_enum(hosts, cache, insts, limit):
    """insts: instances, or file paths of instances whose offline trees may still be under construction."""
    jobs, jl, streak = list(insts), threading.Lock(), [0]
    n = [0]

    def work(h):
        while not STOP.is_set():
            with jl:
                if not jobs:
                    return
                k = next((k for k, x in enumerate(jobs) if not isinstance(x, Path) or x.exists()), None)
                I = jobs.pop(k) if k is not None else None
            if I is None:
                time.sleep(3)
                continue
            I = C.Inst(str(I)) if isinstance(I, Path) else I
            for r, prev, o in I.keys():
                if STOP.is_set() or (limit and n[0] >= limit):
                    return
                try:
                    kid, turns, q = cache.key(I, r, prev, o)
                except KeyError:                           # an earlier key stayed open after a stop
                    continue
                if kid in cache.d:
                    continue
                atts = []
                for a in (1, 2):
                    res = h.ask(kid, C.enc(o), notes_of(I, o), turns, q)
                    atts.append(res)
                    if res["ok"] or STOP.is_set():
                        break
                    time.sleep(3)
                with open(cache.dir / "raw" / f"{kid}.json", "w") as g:
                    json.dump({"key": kid, "inst": I.id, "r": r, "prev": C.enc(prev), "o": C.enc(o), "host": h.n, "question": q,
                               "turns": turns, "notes": notes_of(I, o), "attempts": atts}, g, ensure_ascii=False)
                res = atts[-1]
                if not res["ok"]:
                    if STOP.is_set():
                        return
                    if res["gateway"]:
                        streak[0] += 1
                        if streak[0] >= BREAK:
                            STOP.set()
                            print("CIRCUIT BREAKER: consecutive gateway failures", flush=True)
                            return
                else:
                    streak[0] = 0
                ok = res["ok"]
                cache.put({"key": kid, "inst": I.id, "r": r, "depth": len(prev), "kind": o[0], "host": h.n, "ok": ok,
                           "text": full_text(res) if ok else FALLBACK,
                           "messages": [{k: m[k] for k in ("agent", "name", "text")} for m in res["messages"]] if ok else
                           [{"agent": "default-1", "name": "AI teacher", "text": FALLBACK}],
                           "cue": res["cue"] if ok else "", "attempts": len(atts), "error": res["error"],
                           "seconds": sum(x["seconds"] for x in atts), "calls": sum(len(x["calls"]) for x in atts),
                           "usd": sum(c.get("usd", 0) for x in atts for c in x["calls"])})
                n[0] += 1
                print(h.n, I.id, r, len(prev), o[0], "ok" if ok else res["error"], res["seconds"], f"${cache_usd(cache):.2f}", flush=True)
    ts = [threading.Thread(target=work, args=(h,)) for h in hosts]
    [t.start() for t in ts]
    [t.join() for t in ts]


def cache_usd(cache):
    return sum(x["usd"] for x in list(cache.d.values()))


def draw(rng, items):
    items = sorted(items, key=lambda kv: C.canon(kv[0]))
    tot, u = sum(w for _, w in items), F(rng.getrandbits(64), 2 ** 64)
    acc = F(0)
    for k, w in items:
        acc += w / tot
        if u < acc:
            return k
    return items[-1][0]


def run_e2e(hosts, cache, insts):
    """per instance and method: draw the hidden state, let the controller draw o step by step, run the host in replay."""
    where = {x["inst"]: x["host"] for x in cache.d.values()}       # tool arguments hold clone paths: replay on the same clone
    out, ol = open(cache.dir / "e2e.jsonl", "w"), threading.Lock()

    def work(h):
        for I in insts:
            if where[I.id] % len(hosts) != h.n:
                continue
            for m in C.ONLINE:
                rng = random.Random(f"v57/run/{I.q}/{I.i}/{m}")
                y = draw(rng, [(yy, p) for yy, p in I.prior.items() if p])
                hist, sess = (), defaultdict(tuple)
                for t, rq in enumerate(I.req):
                    c0 = time.perf_counter()
                    o = draw(rng, [(hh[-1][1], w) for (yy, hh), w in I.trees[m][t + 1].items() if w and yy == y and hh[:-1] == hist])
                    ctl = time.perf_counter() - c0
                    r = rq["r"]
                    kid, turns, q = cache.key(I, r, sess[r], o)
                    c, raw = cache.d[kid], json.load(open(cache.dir / "raw" / f"{kid}.json"))
                    src = [x for x in raw["attempts"][-1]["calls"]]
                    res = h.ask(kid, C.enc(o), notes_of(I, o), turns, q, replay=src) if c["ok"] else None
                    rec = {"inst": I.id, "method": m, "t": t, "r": r, "o": C.enc(o), "key": kid, "cache_ok": c["ok"], "controller_s": ctl,
                           "live_seconds": raw["attempts"][-1]["seconds"]}
                    if res:
                        rec.update(ok=res["ok"], error=res["error"], seconds=res["seconds"], client_text=full_text(res), cue=res["cue"],
                                   client_messages=res["messages"], receipts=res["receipts"], notes_sha256=res["notes_sha256"],
                                   requests=[x["request"] for x in res["calls"]])
                    with ol:
                        out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                        out.flush()
                    sess[r] += (o,)
                    hist += ((r, o),)
            print("e2e", I.id, flush=True)
    ts = [threading.Thread(target=work, args=(h,)) for h in hosts]
    [t.start() for t in ts]
    [t.join() for t in ts]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["enum", "e2e", "calib"])
    ap.add_argument("stage")
    ap.add_argument("prompt")
    ap.add_argument("--hosts", type=int, default=4)
    ap.add_argument("--only")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    import freeze_v57
    freeze_v57.need(a.stage)
    live = a.mode != "e2e"
    if live and CAP <= 0:
        sys.exit("V57_HOST_CAP must be set for a paid run")
    spend, cache = Spend(a.stage), Cache(a.stage, a.prompt)
    insts = [] if a.mode == "calib" else C.load(a.stage)
    if a.mode == "enum" and a.stage == "formal":
        insts = [C.RUN / C.S0 / f"formal_q{q}_{i}.pkl.gz" for q, i, _ in sorted(C.G7.units("formal"), key=lambda x: (x[1], x[0]))]
    if a.only:
        insts = [I for I in insts if I.id in a.only.split(",")]
    hosts = []
    signal.signal(signal.SIGTERM, lambda *_: STOP.set())
    try:
        hosts = [Host(n, a.prompt, spend, live) for n in range(a.hosts)]
        [h.wait() for h in hosts]
        print("hosts up", len(hosts), "spent before", round(spend.usd, 3), flush=True)
        if a.mode == "enum":
            run_enum(hosts, cache, insts, a.limit)
        elif a.mode == "e2e":
            run_e2e(hosts, cache, insts)
        else:                                              # neutral content: nothing of any instance is involved
            t1 = [{"agent": "default-1", "name": "AI teacher", "text": "中性答复甲。"}]
            note = "放行内容：中性内容乙。\n"
            qs = ["中性提问丙？请显眼包同学也说说。", "请显眼包同学也讲讲：中性提问丙？", "中性提问丙？", "这道题有哪些边界情况需要考虑？", "我应该先改哪部分？", "有没有类似错误的示例？", "为什么我的程序没通过全部测试？"]
            jobs = [(q, tr) for q in qs for tr in ([], [("中性提问丁？", t1)])]
            res, lk = [], threading.Lock()

            def go(h):
                while True:
                    with lk:
                        if not jobs:
                            return
                        q, tr = jobs.pop()
                    x = h.ask("calib", ["X"], note, tr, q)
                    with lk:
                        res.append({**x, "question": q, "turns": tr, "notes": note})
            ts = [threading.Thread(target=go, args=(h,)) for h in hosts]
            [t.start() for t in ts]
            [t.join() for t in ts]
            (cache.dir / "calib.json").write_text(json.dumps(res, ensure_ascii=False))
            print([(x["ok"], x["error"], len(x["calls"]), [m["agent"] for m in x["messages"]]) for x in res])
    finally:
        [h.close() for h in hosts]
    print("END spent", round(spend.usd, 3), "cached", len(cache.d), "stopped", STOP.is_set(), flush=True)


if __name__ == "__main__":
    main()
