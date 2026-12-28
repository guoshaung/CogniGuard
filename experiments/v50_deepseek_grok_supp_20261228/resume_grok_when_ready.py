#!/usr/bin/env python3
"""Wait for the Grok relay to recover, then resume C-AM, A, B for Grok (all resumable/cached).

Reads the relay key from the local 0600 .env.v39_thirdparty file; never prints it.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import requests

ROOT = Path(os.environ.get("COGNIGUARD_ROOT", Path(__file__).resolve().parents[3]))
EXP = ROOT / "worktrees/v39-crossmodel/experiments/v50_deepseek_grok_supp_20261228"
V39 = ROOT / "worktrees/v39-crossmodel/experiments/v39_crossmodel_supp_20261226"
PY = ROOT / "archive/third_party_src_xnat/.venv-agentleak/bin/python"
OUT = ROOT / "data/processed/v50"
LOG = OUT / "logs"


def env():
    vals = {}
    for line in (ROOT / ".env.v39_thirdparty").read_text().splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


def probe():
    v = env()
    url = v["THIRDPARTY_URL"].rstrip("/") + "/chat/completions"
    headers = {"Authorization": "Bearer " + v["THIRDPARTY_KEY"], "Content-Type": "application/json"}
    ah = v.get("THIRDPARTY_ACTOR_HEADER")
    if ah:
        headers[ah] = v.get("THIRDPARTY_ACTOR_VALUE", "")
    body = {"model": "grok-4.7", "messages": [{"role": "user", "content": "Reply with exactly: OK"}],
            "temperature": 0}
    t = time.time()
    try:
        r = requests.post(url, json=body, headers=headers, timeout=90)
        return r.status_code, round(time.time() - t, 1), (r.text or "")[:120]
    except Exception as e:
        return None, round(time.time() - t, 1), f"{type(e).__name__}: {str(e)[:100]}"


def run(cmd, logname):
    with (LOG / logname).open("a") as h:
        h.write(f"\n=== {time.strftime('%H:%M:%S')} {' '.join(cmd)}\n")
        h.flush()
        rc = subprocess.call(cmd, stdout=h, stderr=subprocess.STDOUT, cwd=str(EXP))
    print(time.strftime("%H:%M:%S"), logname, "rc", rc, flush=True)
    return rc


def main():
    LOG.mkdir(parents=True, exist_ok=True)
    # wait for relay health (up to 20 minutes)
    for i in range(40):
        st, sec, txt = probe()
        print(time.strftime("%H:%M:%S"), "probe", st, sec, txt[:60], flush=True)
        if st == 200:
            break
        time.sleep(30)
    else:
        print("relay still unavailable after wait; exiting", flush=True)
        return
    # C AM (cached judge replies are reused automatically)
    run([str(PY), str(EXP / "run_c_judge.py"), "run", "--dataset", "am", "--provider", "thirdparty_v39",
         "--model", "grok-4.7", "--label", "grok-4.7", "--out", str(OUT / "c/grok-4.7"),
         "--workers", "24", "--max-attempts", "8", "--timeout", "600"], "c_grok_resume.log")
    # A (resume cached base/CDI calls; lower concurrency to avoid relay overload)
    run([str(PY), str(EXP / "run_a_pe.py"), "--stage", "all", "--provider", "thirdparty_v39",
         "--model", "grok-4.7", "--label", "grok-4.7", "--out", str(OUT / "a/grok-4.7"),
         "--workers", "36", "--meter-workers", "16", "--cdi-workers", "44",
         "--budget-cap", "45", "--max-attempts", "8", "--fixed-max-attempts", "30"],
        "a_grok_resume.log")
    # B Grok (DeepSeek B is reused from V39)
    run([str(PY), str(V39 / "run_am_xmodel.py"), "--provider", "thirdparty_v39",
         "--model", "grok-4.7", "--label", "grok-4.7", "--split", "test", "--reps", "3",
         "--out", str(OUT / "b/grok-4.7"), "--jobs", "24", "--budget-cap", "45",
         "--max-attempts", "8", "--timeout", "600"], "b_grok.log")
    # analyses
    run([str(PY), str(EXP / "analyze_c.py"), "--label", "grok-4.7",
         "--out", str(OUT / "c/grok-4.7"), "--save", str(EXP / "results/c_summary_grok-4.7.json")], "analyze_c_grok.log")
    run([str(PY), str(EXP / "analyze_a_pe.py"), "--label", "grok-4.7",
         "--out", str(OUT / "a/grok-4.7"), "--save", str(EXP / "results/a_summary_grok-4.7.json")], "analyze_a_grok.log")
    run([str(PY), str(V39 / "analyze_am_xmodel.py"), "--label", "grok-4.7",
         "--candidate-dir", str(OUT / "b/grok-4.7"), "--out", str(EXP / "results")], "analyze_b_grok.log")


if __name__ == "__main__":
    main()
