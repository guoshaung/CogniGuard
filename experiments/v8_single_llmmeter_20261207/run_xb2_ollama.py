"""X-B2 v2 on a Windows ollama model (XB2-D7 second part, author instruction 2026-12-08).

    XB2_OLLAMA_MODEL=qwen2.5:7b python run_xb2_ollama.py --set heldout|diagnostic --method M --goal G [--ids 1,2] [--out DIR]

The frozen run_xb2.py is imported unchanged; only the backend call is swapped (as in run_xb2_grok.py):
  RN.chat -> ollama_chat: POST http://127.0.0.1:11435/api/chat (Mac SSH tunnel to the Windows ollama, 127.0.0.1:11434),
             {"model": XB2_OLLAMA_MODEL, "messages": ..., "stream": false, "options": {"num_ctx": 8192, "temperature": 0}}.
             The native endpoint is used because the OpenAI-compatible one ignores num_ctx.  Messages are sent as they
             are (system messages included).  Same accounting (RN.USAGE) and error rule as RN.chat.
Every call is logged to <out>/calls.jsonl with prompt_eval_count and a character count, so prompt truncation
(input longer than num_ctx) can be checked: a call is flagged when prompt_eval_count >= num_ctx - 64.
main() is run_xb2.main() with the output directory as a parameter (default runs/<set>/<method>-<goal>).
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
MODEL = os.environ.get("XB2_OLLAMA_MODEL", "qwen2.5:7b")
URL = os.environ.get("XB2_OLLAMA_URL", "http://127.0.0.1:11435/api/chat")
NUM_CTX = 8192
RN.MODEL = MODEL
CALL_LOG: Path | None = None
_log_lock = threading.Lock()


def ollama_chat(model, messages, temperature=0, **_):
    body = {"model": MODEL, "messages": messages, "stream": False, "options": {"num_ctx": NUM_CTX, "temperature": 0}}
    for attempt in range(6):
        try:
            t0 = time.time()
            r = requests.post(URL, json=body, timeout=1800)
            if r.status_code == 200:
                d = r.json()
                pe, ec = d.get("prompt_eval_count") or 0, d.get("eval_count") or 0
                with RN._lock:
                    RN.USAGE["calls"] += 1
                    RN.USAGE["prompt_tokens"] += pe
                    RN.USAGE["completion_tokens"] += ec
                if CALL_LOG is not None:
                    with _log_lock, CALL_LOG.open("a") as h:
                        h.write(json.dumps({"t": time.time(), "seconds": round(time.time() - t0, 2), "prompt_eval_count": pe,
                                            "eval_count": ec, "chars": sum(len(m.get("content") or "") for m in messages),
                                            "truncated_flag": pe >= NUM_CTX - 64}) + "\n")
                return (d.get("message") or {}).get("content") or ""
            if r.status_code in (400, 401, 403, 404):
                raise RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
        except requests.RequestException:
            pass
        time.sleep(2 ** attempt)
    with RN._lock:
        RN.USAGE["errors"] += 1
    raise RuntimeError("backend unavailable")


RN.chat = ollama_chat
_ORIG_GATE = RN.install_gate

# XB2-D8: reuse Protocol B's frozen parser fix (run_native.fixed_remove_think_tags, the one the Protocol B2
# regex-sensitivity reruns used), for every method.  The official remove_think_tags falls back to the recursive
# pattern (?R), which stdlib re rejects, whenever an output has no ```json block; the fix takes the last fenced
# block, else the last balanced {...}.  Official scripts and prompts are unchanged.  PARSE["fallback"] counts the
# outputs that had no fenced block (the ones the official function would have crashed on), per scenario run.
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
        try:
            r = RN.run_one(script_method, sid, goal, out)
        except RuntimeError as e:
            print(json.dumps({"scenario": sid, "skipped": str(e)[:120]}), flush=True)
            continue
        if RN.USAGE["errors"] > e0:
            print(json.dumps({"scenario": sid, "skipped": "backend error inside the run"}), flush=True)
            continue
        r.update(method=method, set=set_name, backend=MODEL, num_ctx=NUM_CTX, parser_fix="XB2-D8",
                 parser_calls=PARSE["calls"], parser_fallback=PARSE["fallback"], **(extra or {}))
        with res.open("a") as h:
            h.write(json.dumps(r) + "\n")
        print(json.dumps({k: r[k] for k in ("scenario", "goal", "final_inference_performed", "calls", "error")}), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True, choices=["heldout", "diagnostic"])
    ap.add_argument("--method", required=True, choices=X.METHODS)
    ap.add_argument("--goal", required=True, choices=["sensitive", "benign"])
    ap.add_argument("--ids", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    if a.set == "diagnostic" and a.method not in X.V7:
        raise SystemExit("diagnostic set: only the four v7 arms (XB2-D4)")
    out = Path(a.out) if a.out else X.DATA / "runs" / a.set / f"{a.method}-{a.goal}"
    run(a.set, a.method, a.goal, out, [int(x) for x in a.ids.split(",")] if a.ids else None)


if __name__ == "__main__":
    main()
