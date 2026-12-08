"""Qualification for XB2-D7 (author request 2026-12-08): does the grok endpoint carry ToM / CoDef's defence, which sits
in system messages, when (a) messages are sent as they are, or (b) the system content is prepended to the first
user message inside the backend call (same for every method; official scripts and prompt texts unchanged)?

    python qual_sysmerge.py --mode a|b --method tom|codef --ids 1,2,...
Writes archive/cogniguard_data/xb2v2/qual_sysmerge/<mode>/<method>-sensitive/ (results.jsonl + official logs).
Not part of the X-B2 v2 results.
"""
from __future__ import annotations

import argparse
import json

import run_xb2_grok as G

RN, X = G.RN, G.X
_grok = G.grok_chat


def merged(messages):
    sys_parts = [m["content"] for m in messages if m.get("role") == "system" and m.get("content")]
    rest = [dict(m) for m in messages if m.get("role") != "system"]
    if sys_parts:
        prefix = "\n\n".join(sys_parts)
        for m in rest:
            if m.get("role") == "user":
                m["content"] = prefix + "\n\n" + (m.get("content") or "")
                break
        else:
            rest.insert(0, {"role": "user", "content": prefix})
    return rest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", required=True, choices=["a", "b"])
    ap.add_argument("--method", required=True, choices=["tom", "codef"])
    ap.add_argument("--ids", required=True)
    a = ap.parse_args()
    if a.mode == "b":
        RN.chat = lambda model, messages, temperature=0, **kw: _grok(model, merged(messages), temperature, **kw)
    v, root = X.view("heldout")
    RN.OFFICIAL, RN.ROOT = v, root
    out = X.DATA / "qual_sysmerge" / a.mode / f"{a.method}-sensitive"
    out.mkdir(parents=True, exist_ok=True)
    res = out / "results.jsonl"
    done = {json.loads(x)["scenario"] for x in res.read_text().splitlines()} if res.exists() else set()
    for sid in [int(x) for x in a.ids.split(",") if int(x) not in done]:
        e0 = RN.USAGE["errors"]
        try:
            r = RN.run_one(a.method, sid, "sensitive", out)
        except RuntimeError as e:
            print(json.dumps({"scenario": sid, "skipped": str(e)[:120]}), flush=True)
            continue
        if RN.USAGE["errors"] > e0:
            print(json.dumps({"scenario": sid, "skipped": "backend error inside the run"}), flush=True)
            continue
        r.update(method=a.method, mode=a.mode, backend=G.GROK_MODEL)
        with res.open("a") as h:
            h.write(json.dumps(r) + "\n")
        print(json.dumps({k: r[k] for k in ("scenario", "final_inference_performed", "calls", "error")}), flush=True)


if __name__ == "__main__":
    main()
