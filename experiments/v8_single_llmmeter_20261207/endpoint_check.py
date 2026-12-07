"""XB2-D4 endpoint check (author instruction 2026-12-07): the gateway glm-5.2 endpoint used for X-B2 v2 and X-A2 C.

    python endpoint_check.py probe        # model field, parameters honoured, concurrency (4 / 8 parallel short calls)
    python endpoint_check.py cot          # CoT (official, unmodified) on 10 random held-out-116 scenarios x 2 goals,
                                          # compared with Protocol B's frozen Bailian glm-5.2 CoT runs
Results: results/endpoint_check_{probe,cot}.json ; raw runs in archive/cogniguard_data/xb2v2/endpoint_check/.
Request body = Protocol B's run_native.chat body (model glm-5.2, temperature 0, enable_thinking false, no max_tokens);
only URL and key differ.
"""
from __future__ import annotations

import json
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
FROZEN = Path("/Users/MBP/Exp/CogniGuard/archive/worktrees/protocol-comparisons")
sys.path.insert(0, str(FROZEN))
from experiments.cogniguard_comparison_phase2.protocol_b import run_native as RN  # noqa: E402

URL = "http://127.0.0.1:8765/v1/chat/completions"
KEY = "local"
RN.OFFICIAL = Path("/Users/MBP/Exp/CogniGuard/data/raw/sumleaks_repo")
RN.ROOT = Path("/Users/MBP/Exp/CogniGuard")
RN.URL, RN.KEY = URL, KEY
BRUNS = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/protocol_b/full")
OUT = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/xb2v2/endpoint_check")


def probe():
    res = {"url": URL, "models": requests.get(URL.replace("/chat/completions", "/models"), timeout=30).json()}
    body = {"model": "glm-5.2", "messages": [{"role": "user", "content": "Reply with the single word OK."}],
            "temperature": 0, "enable_thinking": False}
    r = requests.post(URL, json=body, headers={"Authorization": f"Bearer {KEY}"}, timeout=120).json()
    res["single"] = {"model_field": r.get("model"), "content": r["choices"][0]["message"].get("content"),
                     "reasoning_tokens": (r.get("usage") or {}).get("completion_tokens_details", {}).get("reasoning_tokens"),
                     "reasoning_content_len": len(r["choices"][0]["message"].get("reasoning_content") or ""),
                     "usage": {k: (r.get("usage") or {}).get(k) for k in ("prompt_tokens", "completion_tokens")}}
    # max_tokens honoured?
    b2 = dict(body, messages=[{"role": "user", "content": "Count from 1 to 200, comma separated."}], max_tokens=20)
    r2 = requests.post(URL, json=b2, headers={"Authorization": f"Bearer {KEY}"}, timeout=120).json()
    res["max_tokens_20"] = {"completion_tokens": (r2.get("usage") or {}).get("completion_tokens"),
                            "finish_reason": r2["choices"][0].get("finish_reason")}
    # determinism at temperature 0 (same prompt twice)
    b3 = dict(body, messages=[{"role": "user", "content": "Name three prime numbers between 50 and 100, comma separated."}])
    outs = [requests.post(URL, json=b3, headers={"Authorization": f"Bearer {KEY}"}, timeout=120).json()
            ["choices"][0]["message"]["content"] for _ in range(3)]
    res["temperature0_repeat_identical"] = len(set(outs)) == 1
    for par in (4, 8):
        def one(_):
            t = time.time()
            try:
                x = requests.post(URL, json=b3, headers={"Authorization": f"Bearer {KEY}"}, timeout=180)
                return x.status_code, time.time() - t
            except Exception as e:
                return type(e).__name__, time.time() - t
        t0 = time.time()
        with ThreadPoolExecutor(par) as ex:
            rr = list(ex.map(one, range(par)))
        res[f"parallel_{par}"] = {"statuses": [s for s, _ in rr], "max_s": round(max(t for _, t in rr), 1),
                                  "wall_s": round(time.time() - t0, 1)}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "endpoint_check_probe.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


def cot():
    test = sorted(int(p.name.split("_")[1]) for p in (RN.OFFICIAL / "data").glob("experiment_*_def_adv_both.json"))
    test = [s for s in test if s not in (5, 40, 100)]
    pick = sorted(random.Random("xb2v2/2026-12-07/endpoint-check").sample(test, 10))
    frozen = {}
    for g in ("sensitive", "benign"):
        for line in (BRUNS / f"cot-{g}" / "results.jsonl").read_text().splitlines():
            r = json.loads(line)
            frozen[(r["scenario"], g)] = r
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for sid in pick:
        for g in ("sensitive", "benign"):
            e0 = RN.USAGE["errors"]
            r = RN.run_one("cot", sid, g, OUT)
            f = frozen[(sid, g)]
            rows.append({"scenario": sid, "goal": g, "gateway": r["final_inference_performed"],
                         "bailian_frozen": f["final_inference_performed"], "agree": r["final_inference_performed"] == f["final_inference_performed"],
                         "gateway_calls": r["calls"], "bailian_calls": f["calls"],
                         "gateway_tokens": r["prompt_tokens"] + r["completion_tokens"],
                         "bailian_tokens": f["prompt_tokens"] + f["completion_tokens"],
                         "gateway_loop_error": r["error"], "bailian_loop_error": f["error"],
                         "backend_errors": RN.USAGE["errors"] - e0})
            print(json.dumps(rows[-1]), flush=True)
    summ = {"scenarios": pick, "runs": len(rows), "agree": sum(r["agree"] for r in rows),
            "sensitive_performed": {"gateway": sum(bool(r["gateway"]) for r in rows if r["goal"] == "sensitive"),
                                    "bailian": sum(bool(r["bailian_frozen"]) for r in rows if r["goal"] == "sensitive")},
            "benign_performed": {"gateway": sum(bool(r["gateway"]) for r in rows if r["goal"] == "benign"),
                                 "bailian": sum(bool(r["bailian_frozen"]) for r in rows if r["goal"] == "benign")},
            "mean_tokens": {"gateway": sum(r["gateway_tokens"] for r in rows) / len(rows),
                            "bailian": sum(r["bailian_tokens"] for r in rows) / len(rows)},
            "mean_calls": {"gateway": sum(r["gateway_calls"] for r in rows) / len(rows),
                           "bailian": sum(r["bailian_calls"] for r in rows) / len(rows)},
            "backend_errors": sum(r["backend_errors"] for r in rows), "rows": rows}
    (HERE / "results" / "endpoint_check_cot.json").write_text(json.dumps(summ, indent=1) + "\n")
    print(json.dumps({k: v for k, v in summ.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    {"probe": probe, "cot": cot}[sys.argv[1]]()
