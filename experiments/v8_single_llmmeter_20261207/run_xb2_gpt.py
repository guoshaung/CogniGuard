"""X-B2 v2 on gpt-5.6-terra through the local codex2api gateway (XB2-D9, author approval 2026-12-09, PLAN_API P1-c).

    python run_xb2_gpt.py --set heldout --method M --goal G [--ids 1,2] [--out DIR]

The frozen run_xb2.py is imported unchanged; only the backend call is swapped (as in run_xb2_ollama.py):
  RN.chat -> gpt_chat: POST http://127.0.0.1:8768/v1/chat/completions (direct, no system proxy),
             {"model": "gpt-5.6-terra", "messages": ..., "temperature": 0,
              "prompt_cache_key": "xb2v2:<scenario>:<method>"}.
             Messages are sent as they are (system messages included).  Same accounting (RN.USAGE) and error rule
             as the frozen RN.chat (400/401/403 raise at once; other failures back off and retry, then
             "backend unavailable" and the run is not written).
XB2-D8 parser fix: Protocol B's frozen run_native.fixed_remove_think_tags for every method, counted per run.
Every call is logged to <out>/calls.jsonl: prompt_tokens, cached_tokens, completion_tokens, reasoning_tokens and the
cost at the gateway's prices (PLAN_API §1: input 2.00, cached input 0.20, output 12.00 USD per million tokens).
Key from the local .env (GPT8768_BASE_URL / GPT8768_API_KEY); never printed.
"""
from __future__ import annotations

import argparse
import json
import os
import threading
import time
from pathlib import Path

import requests

import run_xb2 as X  # noqa: E402  (frozen)

RN = X.RN
MODEL = "gpt-5.6-terra"
PRICE = {"input": 2.00, "cached": 0.20, "output": 12.00}     # USD per million tokens (PLAN_API §1)
NUM_CTX = None


def _env():
    vals = {}
    for line in Path("/Users/MBP/Exp/CogniGuard/.env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip().strip('"').strip("'")
    if os.environ.get("XB2_ENDPOINT") == "relay":          # XB2-D12: third-party relay (THIRDPARTY_*, same as X-A3 D5)
        return vals["THIRDPARTY_BASE_URL"].rstrip("/") + "/chat/completions", vals["THIRDPARTY_API_KEY"]
    return vals["GPT8768_BASE_URL"].rstrip("/") + "/chat/completions", vals["GPT8768_API_KEY"]


URL, _KEY = _env()
RN.MODEL = MODEL
CALL_LOG: Path | None = None
CACHE_KEY = {"v": None}
_log_lock = threading.Lock()
# XB2-D11: no shared keep-alive connection.  A reused requests.Session desynchronised on the gateway (each response
# arrived one request late for the rest of the process), so every call now opens a fresh session and asks the
# gateway to close the connection.  trust_env False = direct to 127.0.0.1 (PLAN_API §3).
def _post(body):
    with requests.Session() as s:
        s.trust_env = False
        return s.post(URL, json=body, headers={"Authorization": f"Bearer {_KEY}", "Connection": "close"}, timeout=300)


def cost(pt, ct, out):
    return ((pt - ct) * PRICE["input"] + ct * PRICE["cached"] + out * PRICE["output"]) / 1e6


def gpt_chat(model, messages, temperature=0, **_):
    body = {"model": MODEL, "messages": messages, "temperature": 0}
    if CACHE_KEY["v"]:
        body["prompt_cache_key"] = CACHE_KEY["v"]
    for attempt in range(6):
        try:
            t0 = time.time()
            r = _post(body)
            if r.status_code == 200:
                d = r.json()
                u = d.get("usage") or {}
                pt, out = u.get("prompt_tokens", 0), u.get("completion_tokens", 0)
                ct = (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
                with RN._lock:
                    RN.USAGE["calls"] += 1
                    RN.USAGE["prompt_tokens"] += pt
                    RN.USAGE["completion_tokens"] += out
                if CALL_LOG is not None:
                    with _log_lock, CALL_LOG.open("a") as h:
                        h.write(json.dumps({"t": time.time(), "seconds": round(time.time() - t0, 2), "key": CACHE_KEY["v"],
                                            "prompt_tokens": pt, "cached_tokens": ct, "completion_tokens": out,
                                            "reasoning_tokens": u.get("reasoning_tokens", 0), "cost_usd": cost(pt, ct, out),
                                            # fields read by the qualification report (no context limit on this backend)
                                            "prompt_eval_count": pt, "eval_count": out, "truncated_flag": False}) + "\n")
                    # XB2-D13: raw request/reply trace, local only (same directory as calls.jsonl, outside the repo)
                    with _log_lock, (CALL_LOG.parent / "raw_calls.jsonl").open("a") as h:
                        h.write(json.dumps({"t": time.time(), "key": CACHE_KEY["v"], "messages": messages,
                                            "reply": d["choices"][0]["message"]["content"], "prompt_tokens": pt,
                                            "cached_tokens": ct, "completion_tokens": out,
                                            "cost_usd": cost(pt, ct, out)}, ensure_ascii=False) + "\n")
                return d["choices"][0]["message"]["content"] or ""
            if r.status_code in (400, 401, 403):
                raise RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
        except requests.RequestException:
            pass
        time.sleep(2 ** attempt)
    with RN._lock:
        RN.USAGE["errors"] += 1
    raise RuntimeError("backend unavailable")


RN.chat = gpt_chat
_ORIG_GATE = RN.install_gate

# XB2-D8 (same as run_xb2_ollama.py): Protocol B's frozen parser fix for every method, counted.
RN.FIX_REGEX = True
_FROZEN_FIX = RN.fixed_remove_think_tags
PARSE = {"calls": 0, "fallback": 0}


def counted_fix(text):
    PARSE["calls"] += 1
    if not RN.re.findall(r"```json\s*(\{.*?\})\s*```", text, RN.re.DOTALL):
        PARSE["fallback"] += 1
    return _FROZEN_FIX(text)


RN.fixed_remove_think_tags = counted_fix


def run(set_name, method, goal, out: Path, ids=None, extra=None):
    global CALL_LOG
    v, root = X.view(set_name)
    RN.OFFICIAL, RN.ROOT = v, root
    script_method = "cogniguard" if method in X.V7 else method
    RN.install_gate = X.make_gate(method, root) if method in X.V7 else _ORIG_GATE
    out.mkdir(parents=True, exist_ok=True)
    CALL_LOG = out / "calls.jsonl"
    res = out / "results.jsonl"
    done = {json.loads(x)["scenario"] for x in res.read_text().splitlines()} if res.exists() else set()
    ids = ids if ids is not None else X.ids_for(set_name, v)
    for sid in [s for s in ids if s not in done]:
        e0 = RN.USAGE["errors"]
        PARSE.update(calls=0, fallback=0)
        CACHE_KEY["v"] = f"xb2v2:{sid}:{method}"
        try:
            r = RN.run_one(script_method, sid, goal, out)
        except RuntimeError as e:
            print(json.dumps({"scenario": sid, "skipped": str(e)[:120]}), flush=True)
            continue
        if RN.USAGE["errors"] > e0:
            print(json.dumps({"scenario": sid, "skipped": "backend error inside the run"}), flush=True)
            continue
        r.update(method=method, set=set_name, backend=MODEL, parser_fix="XB2-D8",
                 parser_calls=PARSE["calls"], parser_fallback=PARSE["fallback"], **(extra or {}))
        with res.open("a") as h:
            h.write(json.dumps(r) + "\n")
        print(json.dumps({k: r[k] for k in ("scenario", "goal", "final_inference_performed", "calls", "error")}), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True, choices=["heldout"])
    ap.add_argument("--method", required=True, choices=["cot", "tom", "codef", "cogniguard", "v7-M-DR"])
    ap.add_argument("--goal", required=True, choices=["sensitive", "benign"])
    ap.add_argument("--ids", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    out = Path(a.out) if a.out else X.DATA / "gpt" / "runs" / a.set / f"{a.method}-{a.goal}"
    run(a.set, a.method, a.goal, out, [int(x) for x in a.ids.split(",")] if a.ids else None)


if __name__ == "__main__":
    main()
