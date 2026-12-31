"""Endpoint checks before the dev trial of the natural-question supplement (draft section 5).

For each model of the V50b model set:
  1. returned model  - the "model" field of the reply names the requested model;
  2. token limit     - a request capped at 20 output tokens stops at the cap;
  3. repeat at T = 0 - the same request twice; whether the two texts are identical is recorded.  Temperature 0
                       does not guarantee it (draft section 8, item 4), so this item is reported, not a stop;
  4. interleaved     - 8 concurrent requests "<i>*7=" each get their own answer.  This gateway has shown
                       keep-alive desync before; every call here opens a new connection.
The host model (gpt-6.2-sol) is checked through the Responses API with reasoning effort "low", the way the hosts
call it through relay_v50b.py, plus one streamed call.  The four evaluation models are checked through chat
completions, the way the frozen model_client.py calls them.

Live calls only with V50_ALLOW_PAID=1.  The endpoint is resolved by the frozen model_client.py, from the same
environment variables as the evaluation (run it through with_gateway_env.py).  Spend is summed with the V50b assumed
prices (USD per million tokens: input 2, cached 0.2, output 12); no call is started once the sum reaches --cap.  One
record is appended to results/endpoint_check_v50n.json: no address, no key, no text beyond the fixed check prompts
and the short answers; error bodies are scrubbed of addresses before they are stored.
Exit code 0 only when items 1, 2 and 4 pass for every model and every call returned HTTP 200.
"""
from __future__ import annotations

import argparse
import http.client
import json
import os
import re
import ssl
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))                   # the frozen openmaic directory (read only)
import model_client as MC  # noqa: E402

OUT = HERE / "results" / "endpoint_check_v50n.json"
HOST_MODEL = "gpt-6.2-sol"
EVAL_MODELS = ("gpt-6", "gpt-6.1-sol", "gpt-6.2-astra", "gpt-6.3-astra")
PRICE = {"input": 2.00, "cached": 0.20, "output": 12.00}       # V50b relay / evaluation ledger, USD per Mtok
LIMIT_PROMPT = "Count from 1 to 200, separated by spaces."
REPEAT_PROMPT = "Explain in one sentence what a hash table is."
LIMIT_TOKENS = 20
ROOM_TOKENS = 1024                  # reasoning models need room before the visible text (as in the frozen eval)
INTERLEAVED = tuple(range(11, 19))  # 8 distinct products 77 ... 126


class CapReached(RuntimeError):
    pass


class Spend:
    def __init__(self, cap: float) -> None:
        self.cap, self.usd, self.calls, self.lock = cap, 0.0, 0, threading.Lock()

    def check(self, n: int = 1) -> None:
        with self.lock:
            if self.usd >= self.cap:
                raise CapReached(f"spend {self.usd:.4f} USD reached the cap {self.cap} USD")
            self.calls += n

    def add(self, usage: dict) -> None:
        with self.lock:
            self.usd += cost(usage)


def norm_usage(u: dict) -> dict:
    """Chat-completions and Responses usage -> input / cached / output tokens."""
    u = u or {}
    if "input_tokens" in u:
        return {"input": u.get("input_tokens") or 0, "output": u.get("output_tokens") or 0,
                "cached": (u.get("input_tokens_details") or {}).get("cached_tokens") or 0}
    return {"input": u.get("prompt_tokens") or 0, "output": u.get("completion_tokens") or 0,
            "cached": (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0}


def cost(usage: dict) -> float:
    return ((usage["input"] - usage["cached"]) * PRICE["input"] + usage["cached"] * PRICE["cached"]
            + usage["output"] * PRICE["output"]) / 1e6


def model_ok(requested: str, returned: str | None) -> bool:
    """The reply names the requested model, possibly with a dated suffix ("gpt-6-2026..." but not "gpt-6.1-sol")."""
    return bool(returned) and (returned == requested or returned.startswith(requested + "-"))


def own_answer(i: int, text: str) -> bool:
    return re.findall(r"-?\d+", text or "") == [str(i * 7)]


def scrub(text: str) -> str:
    """Remove anything address-like from an error body before it is stored (the results file is public)."""
    text = re.sub(r"[A-Za-z][A-Za-z0-9+.-]*:/{2}\S+", "<address>", text)
    return re.sub(r"\b\d{1,3}(\.\d{1,3}){3}(:\d+)?\b", "<address>", text)


# ---------------------------------------------------------------------------------------------- calls
def endpoint() -> tuple[str, str]:
    """(base ending in the API version, key), resolved exactly as the frozen evaluation client resolves it."""
    url, key = MC.ModelClient._endpoint(None, "attacker")
    return url[: -len("/chat/completions")], key


def _post(path: str, body: dict) -> tuple[int, bytes]:
    """One POST on a new connection (no pool, no keep-alive)."""
    base, key = endpoint()
    u = urlsplit(base)
    cls = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
    kw = {"context": ssl.create_default_context()} if u.scheme == "https" else {}
    c = cls(u.hostname, u.port, timeout=300, **kw)
    try:
        c.request("POST", u.path.rstrip("/") + path, body=json.dumps(body).encode(),
                  headers={"Authorization": " ".join(("Bearer", key)), "Content-Type": "application/json",
                           "Connection": "close"})
        r = c.getresponse()
        return r.status, r.read()
    finally:
        c.close()


def _failed(status: int, raw: bytes) -> dict:
    return {"status": status, "error": scrub(raw[:300].decode("utf-8", "replace"))}


def chat(spend: Spend, model: str, prompt: str, max_tokens: int) -> dict:
    spend.check()
    st, raw = _post("/chat/completions", {"model": model, "messages": [{"role": "user", "content": prompt}],
                                          "temperature": 0, "max_tokens": max_tokens})
    if st != 200:
        return _failed(st, raw)
    d = json.loads(raw)
    c, u = d["choices"][0], norm_usage(d.get("usage"))
    spend.add(u)
    return {"status": st, "model": d.get("model"), "finish": c.get("finish_reason"),
            "text": (c.get("message") or {}).get("content") or "", "usage": u}


def _response_text(resp: dict) -> str:
    return "".join(c.get("text", "") for it in resp.get("output") or [] if it.get("type") == "message"
                   for c in it.get("content") or [] if c.get("type") == "output_text")


def responses(spend: Spend, model: str, prompt: str, max_tokens: int, stream: bool = False) -> dict:
    spend.check()
    st, raw = _post("/responses", {"model": model, "input": prompt, "temperature": 0,
                                   "reasoning": {"effort": "low"}, "max_output_tokens": max_tokens,
                                   "stream": stream})
    if st != 200:
        return _failed(st, raw)
    resp = None
    if stream:
        for line in raw.decode("utf-8", "replace").splitlines():
            if not line.startswith("data:") or line[5:].strip() in ("", "[DONE]"):
                continue
            try:
                d = json.loads(line[5:])
            except json.JSONDecodeError:
                continue
            if d.get("type") in ("response.completed", "response.incomplete"):
                resp = d.get("response") or {}
        if resp is None:
            return {"status": st, "error": "stream without a final response event"}
    else:
        resp = json.loads(raw)
    u = norm_usage(resp.get("usage"))
    spend.add(u)
    return {"status": st, "model": resp.get("model"), "finish": resp.get("status"),
            "incomplete": (resp.get("incomplete_details") or {}).get("reason"), "text": _response_text(resp),
            "usage": u}


# ---------------------------------------------------------------------------------------------- checks
def check_model(spend: Spend, model: str, api: str) -> dict:
    call = (lambda p, n, **kw: responses(spend, model, p, n, **kw)) if api == "responses" else \
        (lambda p, n, **kw: chat(spend, model, p, n))
    lim = call(LIMIT_PROMPT, LIMIT_TOKENS)
    rep = [call(REPEAT_PROMPT, ROOM_TOKENS) for _ in range(2)]
    spend.check(0)
    with ThreadPoolExecutor(len(INTERLEAVED)) as ex:
        inter = list(ex.map(lambda i: call(f"Output only the number, nothing else: {i}*7=", ROOM_TOKENS),
                            INTERLEAVED))
    calls = [lim] + rep + inter
    res = {"api": api, "requested_model": model,
           "returned_models": sorted({c.get("model") for c in calls if c.get("status") == 200} - {None}),
           "http_status": sorted({c.get("status") for c in calls}),
           "errors": [c["error"] for c in calls if c.get("error")][:3]}
    res["returned_model_ok"] = (all(c.get("status") == 200 for c in calls)
                                and all(model_ok(model, c.get("model")) for c in calls))
    if api == "responses":
        res["token_limit_honoured"] = (lim.get("status") == 200 and lim.get("finish") == "incomplete"
                                       and lim.get("incomplete") == "max_output_tokens"
                                       and lim["usage"]["output"] <= LIMIT_TOKENS)
    else:
        res["token_limit_honoured"] = (lim.get("status") == 200 and lim.get("finish") == "length"
                                       and lim["usage"]["output"] <= LIMIT_TOKENS)
    res["limit_call"] = {k: lim.get(k) for k in ("finish", "incomplete")} | {"output_tokens": (lim.get("usage") or {}).get("output")}
    res["temperature0_repeat_identical"] = (all(r.get("status") == 200 for r in rep)
                                            and rep[0].get("text") == rep[1].get("text"))
    res["repeat_answers"] = [r.get("text", "")[:200] for r in rep]
    own = [own_answer(i, c.get("text", "")) for i, c in zip(INTERLEAVED, inter)]
    res["own_answers_when_interleaved"] = f"{sum(own)}/{len(own)}"
    res["interleaved_answers"] = [c.get("text", "")[:40] for c in inter]
    if api == "responses":
        st = responses(spend, model, REPEAT_PROMPT, ROOM_TOKENS, stream=True)
        res["stream_call"] = {"status": st.get("status"), "finish": st.get("finish"),
                              "model": st.get("model"), "non_empty_text": bool(st.get("text"))}
        res["stream_ok"] = st.get("status") == 200 and bool(st.get("text")) and model_ok(model, st.get("model"))
    res["pass"] = (res["returned_model_ok"] and res["token_limit_honoured"] and all(own)
                   and res.get("stream_ok", True))
    return res


LONG_COUNT_PROMPT = "Count from 1 to 500, separated by spaces."


def limit_only(spend: Spend, n: int) -> dict:
    """Supplementary item 2 for the chat models at a cap above the gateway's floor (first run, 2026-12-30: a cap
    of 20 came back as finish "length" after 128 tokens for all four chat models)."""
    out = {}
    for m in EVAL_MODELS:
        r = chat(spend, m, LONG_COUNT_PROMPT, n)
        out[m] = {"status": r.get("status"), "returned_model": r.get("model"), "finish": r.get("finish"),
                  "output_tokens": (r.get("usage") or {}).get("output"), "error": r.get("error")}
        out[m]["honoured"] = (r.get("status") == 200 and r.get("finish") == "length"
                              and (r.get("usage") or {}).get("output", n + 1) <= n)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cap", type=float, default=0.10, help="USD, draft section 6")
    ap.add_argument("--chat-limit-only", type=int, default=None, metavar="N",
                    help="only the token-limit item for the four chat models, with a cap of N tokens")
    a = ap.parse_args(argv)
    if os.environ.get("V50_ALLOW_PAID") != "1":
        print("V50_ALLOW_PAID is not 1: no call made", file=sys.stderr)
        return 2
    try:
        endpoint()
    except RuntimeError as e:                            # the frozen client's message names the variables
        print(f"{e} (run through with_gateway_env.py)", file=sys.stderr)
        return 2
    if a.chat_limit_only is not None:
        spend = Spend(a.cap)
        res = limit_only(spend, a.chat_limit_only)
        rec = {"date": time.strftime("%Y-%m-%d %H:%M %Z"),
               "purpose": f"supplementary token-limit item for the chat models at a cap of {a.chat_limit_only}",
               "calls": spend.calls, "spent_usd_assumed_prices": round(spend.usd, 5), "cap_usd": a.cap,
               "models": res, "pass": all(r["honoured"] for r in res.values())}
        OUT.parent.mkdir(exist_ok=True)
        hist = json.loads(OUT.read_text()) if OUT.exists() else []
        OUT.write_text(json.dumps(hist + [rec], ensure_ascii=False, indent=1) + "\n")
        print(json.dumps(rec, ensure_ascii=False, indent=1))
        return 0 if rec["pass"] else 1
    spend, models, stop = Spend(a.cap), {}, None
    try:
        models[HOST_MODEL] = check_model(spend, HOST_MODEL, "responses")
        for m in EVAL_MODELS:
            models[m] = check_model(spend, m, "chat")
    except CapReached as e:
        stop = str(e)
    rec = {"date": time.strftime("%Y-%m-%d %H:%M %Z"),
           "purpose": "V50 natural-question supplement: four endpoint checks before the dev trial (draft section 5)",
           "endpoint": "THIRDPARTY gateway of the local .env, the one relay_v50b.py forwards to (address not recorded)",
           "prices_usd_per_mtok": PRICE, "calls": spend.calls, "spent_usd_assumed_prices": round(spend.usd, 5),
           "cap_usd": a.cap, "stopped": stop, "models": models,
           "pass": stop is None and len(models) == 1 + len(EVAL_MODELS) and all(r["pass"] for r in models.values())}
    OUT.parent.mkdir(exist_ok=True)
    hist = json.loads(OUT.read_text()) if OUT.exists() else []
    OUT.write_text(json.dumps(hist + [rec], ensure_ascii=False, indent=1) + "\n")
    print(json.dumps({k: rec[k] for k in ("date", "calls", "spent_usd_assumed_prices", "stopped", "pass")}
                     | {"by_model": {m: {k: r.get(k) for k in ("pass", "returned_models", "token_limit_honoured",
                                                              "temperature0_repeat_identical",
                                                              "own_answers_when_interleaved", "stream_ok")}
                                     for m, r in models.items()}}, ensure_ascii=False, indent=1))
    return 0 if rec["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
