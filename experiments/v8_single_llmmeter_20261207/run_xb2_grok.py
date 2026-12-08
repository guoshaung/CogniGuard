"""X-B2 v2 on grok-4.7-build (XB2-D6, author decision 2026-12-08: the glm-5.2 gateway is gone; every X-B2 v2 run
is redone from scratch on the local grok endpoint, which becomes the baseline backend).

    python run_xb2_grok.py --set heldout|diagnostic --method M --goal sensitive|benign [--rep 0|1] [--ids 1,2]

The frozen run_xb2.py is imported unchanged; only the backend call is swapped:
  RN.chat -> grok_chat below: POST {"model": "grok-4.7-build", "messages": ...} to http://127.0.0.1:8767/v1.
             The endpoint rejects `temperature` (HTTP 400) and `enable_thinking`, so both are left out (default
             sampling).  Same accounting (RN.USAGE) and the same error rule as RN.chat: 400/401/403 raise at once,
             other failures retry with back-off, then "backend unavailable" (the run is not written).
main() below is run_xb2.main() with one change: results go to runs/<set>/<method>-<goal>/ for rep 0 and
runs_rep1/<set>/<method>-<goal>/ for rep 1 (default sampling, so each scenario is run twice; XB2-D6).
"""
from __future__ import annotations

import argparse
import json
import os
import time

os.environ.setdefault("XB2_URL", "http://127.0.0.1:8767/v1/chat/completions")
os.environ.setdefault("XB2_KEY", "local")

import requests  # noqa: E402

import run_xb2 as X  # noqa: E402  (frozen; sets RN.URL / RN.KEY from the environment)

RN = X.RN
GROK_MODEL = "grok-4.7-build"
RN.MODEL = GROK_MODEL


def grok_chat(model, messages, temperature=0, **_):
    body = {"model": GROK_MODEL, "messages": messages}
    for attempt in range(6):
        try:
            r = requests.post(RN.URL, json=body, headers={"Authorization": f"Bearer {RN.KEY}"}, timeout=600)
            if r.status_code == 200:
                d = r.json()
                u = d.get("usage", {})
                with RN._lock:
                    RN.USAGE["calls"] += 1
                    RN.USAGE["prompt_tokens"] += u.get("prompt_tokens", 0) or 0
                    RN.USAGE["completion_tokens"] += u.get("completion_tokens", 0) or 0
                return d["choices"][0]["message"]["content"] or ""
            if r.status_code in (400, 401, 403):
                raise RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
        except requests.RequestException:
            pass
        time.sleep(2 ** attempt)
    with RN._lock:
        RN.USAGE["errors"] += 1
    raise RuntimeError("backend unavailable")


RN.chat = grok_chat


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True, choices=["heldout", "diagnostic"])
    ap.add_argument("--method", required=True, choices=X.METHODS)
    ap.add_argument("--goal", required=True, choices=["sensitive", "benign"])
    ap.add_argument("--rep", type=int, default=0, choices=[0, 1])
    ap.add_argument("--ids", default=None)
    a = ap.parse_args()
    if a.set == "diagnostic" and a.method not in X.V7:
        raise SystemExit("diagnostic set: only the four v7 arms (XB2-D4)")
    v, root = X.view(a.set)
    RN.OFFICIAL, RN.ROOT = v, root
    script_method = "cogniguard" if a.method in X.V7 else a.method
    if a.method in X.V7:
        RN.install_gate = X.make_gate(a.method, root)
    out = X.DATA / ("runs" if a.rep == 0 else "runs_rep1") / a.set / f"{a.method}-{a.goal}"
    out.mkdir(parents=True, exist_ok=True)
    res = out / "results.jsonl"
    done = {json.loads(x)["scenario"] for x in res.read_text().splitlines()} if res.exists() else set()
    ids = X.ids_for(a.set, v) if not a.ids else [int(x) for x in a.ids.split(",")]
    for sid in [s for s in ids if s not in done]:
        e0 = RN.USAGE["errors"]
        try:
            r = RN.run_one(script_method, sid, a.goal, out)
        except RuntimeError as e:
            print(json.dumps({"scenario": sid, "skipped": str(e)[:120]}), flush=True)
            continue
        if RN.USAGE["errors"] > e0:
            print(json.dumps({"scenario": sid, "skipped": "backend error inside the run"}), flush=True)
            continue
        r["method"], r["set"], r["backend"], r["rep"] = a.method, a.set, GROK_MODEL, a.rep
        with res.open("a") as h:
            h.write(json.dumps(r) + "\n")
        print(json.dumps({k: r[k] for k in ("scenario", "goal", "final_inference_performed", "calls", "error")}), flush=True)


if __name__ == "__main__":
    main()
