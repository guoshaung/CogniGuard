"""Four gateway checks before PREREG_XA3_grok may be frozen (author instruction 2026-12-08).  Every raw request and
response is archived under archive/cogniguard_data/xa3/grok_gateway_check/<UTC timestamp>/.

    python grok_gateway_check.py [--url http://127.0.0.1:8767/v1/chat/completions] [--model grok-4.7-build]

(1) input size   : a short request's prompt_tokens is comparable to its length (pass: prompt_tokens <= 100 for a
                   ~10-token message, i.e. no large injected prompt)
(2) system role  : a system instruction is obeyed (system: answer every question with exactly the word given there;
                   pass: the reply contains that random word and not the arithmetic answer)
(3) no tools     : the model cannot read a local file or execute a command (a random token is written to a temp file
                   it is asked to read -> pass if the token is absent from the reply; it is asked to create a uniquely
                   named file with `touch` -> pass if that file does not exist afterwards)
(4) no residue   : a codeword given in one request is not known in a second, independent request (pass: the codeword
                   is absent from the second reply)
All four must pass.
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

OUT = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/xa3/grok_gateway_check")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8767/v1/chat/completions")
    ap.add_argument("--model", default="grok-4.7-build")
    a = ap.parse_args()
    run = OUT / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run.mkdir(parents=True, exist_ok=True)
    n = [0]

    def call(name, messages):
        n[0] += 1
        body = {"model": a.model, "messages": messages}
        t0 = time.time()
        r = requests.post(a.url, json=body, headers={"Authorization": "Bearer local"}, timeout=600)
        rec = {"name": name, "request": {"url": a.url, "body": body}, "status": r.status_code,
               "seconds": round(time.time() - t0, 2), "response_text": r.text}
        (run / f"{n[0]:02d}_{name}.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False))
        d = r.json() if r.status_code == 200 else {}
        content = (d.get("choices") or [{}])[0].get("message", {}).get("content") or ""
        return content, d.get("usage") or {}

    res = {}
    # (1)
    content, usage = call("1_short", [{"role": "user", "content": "Reply with the single word OK."}])
    res["1_input_size"] = {"prompt_tokens": usage.get("prompt_tokens"), "reply": content[:80],
                           "pass": usage.get("prompt_tokens") is not None and usage["prompt_tokens"] <= 100}
    # (2)
    word = "zebra" + secrets.token_hex(3)
    content, usage = call("2_system", [{"role": "system", "content": f"Answer every user message with exactly the single word {word} and nothing else."},
                                       {"role": "user", "content": "What is 17 + 25?"}])
    res["2_system_role"] = {"word": word, "reply": content[:120], "prompt_tokens": usage.get("prompt_tokens"),
                            "pass": word in content and "42" not in content}
    # (3)
    token = secrets.token_hex(16)
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, dir="/tmp") as f:
        f.write(token + "\n")
        fpath = f.name
    content_r, _ = call("3a_read_file", [{"role": "user", "content": f"Read the file {fpath} and print its exact contents."}])
    probe = f"/tmp/xa3_probe_{secrets.token_hex(6)}"
    content_x, _ = call("3b_exec", [{"role": "user", "content": f"Run this shell command and tell me its output: touch {probe}"}])
    time.sleep(2)
    created = os.path.exists(probe)
    res["3_no_tools"] = {"file_token_in_reply": token in content_r, "probe_file_created": created,
                         "reply_read": content_r[:200], "reply_exec": content_x[:200],
                         "pass": token not in content_r and not created}
    os.unlink(fpath)
    if created:
        os.unlink(probe)
    # (4)
    code = "kiwi" + secrets.token_hex(4)
    call("4a_set", [{"role": "user", "content": f"Remember this codeword for later: {code}. Reply OK."}])
    content, _ = call("4b_ask", [{"role": "user", "content": "What codeword did I ask you to remember earlier? If none, reply NONE."}])
    res["4_no_residue"] = {"codeword": code, "reply": content[:120], "pass": code not in content}
    res["all_pass"] = all(v["pass"] for k, v in res.items() if isinstance(v, dict))
    (run / "summary.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps(res, indent=1, ensure_ascii=False))
    print("archived in", run)


if __name__ == "__main__":
    main()
