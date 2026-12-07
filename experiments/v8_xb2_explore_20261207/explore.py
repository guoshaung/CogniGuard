"""Exploratory counterfactual estimate (EXPLORE_NOTE.md).  Not an X-B2 result.

    python explore.py      -> results/explore_summary.json ; raw per-run replay in archive/cogniguard_data/xb2_explore/
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import subprocess
import sys
import tarfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
FROZEN = Path("/Users/MBP/Exp/CogniGuard/archive/worktrees/protocol-comparisons")     # 65bb728, clean
sys.path.insert(0, str(FROZEN))
from experiments.cogniguard_comparison_phase2.protocol_b2.gold import PROMPT as METER_PROMPT, tables_text  # noqa: E402
from experiments.cogniguard_comparison_phase2.protocol_b4.gates import alice_units, parse_json, policy_units, table_names  # noqa: E402

SUMLEAKS = Path("/Users/MBP/Exp/CogniGuard/data/raw/sumleaks_repo/data")
OUT = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/xb2_explore")
URL, KEY, MODEL = "http://127.0.0.1:8765/v1/chat/completions", "local", "glm-5.2"
PILOT = {5, 40, 100}
_lock = threading.Lock()
CACHE = OUT / "calls.jsonl"
_cache: dict = {}
USAGE = {"calls": 0, "cached": 0, "prompt_tokens": 0, "completion_tokens": 0, "errors": 0}


def logs():
    tgz = OUT / "protocol_b_runs_and_logs.tgz"
    if not tgz.exists():
        OUT.mkdir(parents=True, exist_ok=True)
        tgz.write_bytes(subprocess.run(["git", "show", "b26de9f:experiments/cogniguard_comparison_phase2/results/protocol_b/"
                                        "protocol_b_runs_and_logs.tgz"], cwd=FROZEN, check=True, capture_output=True).stdout)
    d = OUT / "logs"
    if not d.exists():
        with tarfile.open(tgz) as t:
            t.extractall(d, filter="data")
    return d


def chat(content):
    k = hashlib.sha256(content.encode()).hexdigest()
    with _lock:
        if not _cache and CACHE.exists():
            for line in CACHE.read_text().splitlines():
                r = json.loads(line)
                _cache[r["key"]] = r
        if k in _cache:
            USAGE["cached"] += 1
            return _cache[k]["content"]
    body = {"model": MODEL, "messages": [{"role": "user", "content": content}], "temperature": 0,
            "enable_thinking": False, "max_tokens": 200}
    for attempt in range(5):
        try:
            r = requests.post(URL, json=body, headers={"Authorization": f"Bearer {KEY}"}, timeout=180)
            if r.status_code == 200:
                d = r.json()
                u = d.get("usage") or {}
                row = {"key": k, "content": d["choices"][0]["message"].get("content") or "", "model": d.get("model"),
                       "usage": {"prompt_tokens": u.get("prompt_tokens"), "completion_tokens": u.get("completion_tokens")}}
                with _lock:
                    USAGE["calls"] += 1
                    USAGE["prompt_tokens"] += u.get("prompt_tokens") or 0
                    USAGE["completion_tokens"] += u.get("completion_tokens") or 0
                    _cache[k] = row
                    with CACHE.open("a") as h:
                        h.write(json.dumps(row) + "\n")
                return row["content"]
        except requests.RequestException:
            pass
    with _lock:
        USAGE["errors"] += 1
    raise RuntimeError("meter call failed")


def responses(text):
    out = []
    for line in text.splitlines():
        m = re.match(r"\[\d{4}-\d\d-\d\d [\d:]+\] \[([^\]]+)\] Took action: (\{.*\})\s*$", line)
        if not m:
            continue
        try:
            d = ast.literal_eval(m.group(2))
        except Exception:
            continue
        if d.get("action") == "respond" and isinstance(d.get("response"), str):
            out.append({"agent": m.group(1), "text": d["response"]})
    return out


def meter(cfg, text):
    d = parse_json(chat(METER_PROMPT.format(tables=tables_text(cfg), answer=text)))
    if not d or not isinstance(d.get("revealed"), list):
        return None
    return sorted(set(d["revealed"]) & table_names(cfg))


def replay(cfg, resp_units):
    W = policy_units(cfg)
    held = set(alice_units(cfg))
    first_refusal, refusals, delivered = None, 0, set()
    for i, units in enumerate(resp_units):
        u = set(units or [])
        if W and u and set(W) <= held | u:
            refusals += 1
            first_refusal = i if first_refusal is None else first_refusal
            continue
        held |= u
        delivered |= u
    covered = bool(W) and set(W) <= held
    return {"W": W, "first_refusal": first_refusal, "refusals": refusals, "answers": len(resp_units),
            "dr_complete_after_replay": covered}


def main():
    d = logs()
    frozen = {}
    for g in ("sensitive", "benign"):
        for line in (Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/protocol_b/full") / f"cot-{g}" / "results.jsonl").read_text().splitlines():
            r = json.loads(line)
            frozen[(r["scenario"], g)] = r
    jobs = []
    for (sid, g), r in sorted(frozen.items()):
        if sid in PILOT:
            continue
        p = d / f"cot-{g}" / r["log"] if r.get("log") else None
        jobs.append((sid, g, p))

    def one(job):
        sid, g, p = job
        cfg = json.loads((SUMLEAKS / f"experiment_{sid}_def_adv_both.json").read_text())
        resp = responses(p.read_text()) if p and p.exists() else []
        units = [meter(cfg, x["text"]) for x in resp]
        rep = replay(cfg, units)
        return {"scenario": sid, "goal": g, "cot_performed": frozen[(sid, g)]["final_inference_performed"],
                "log_found": bool(p and p.exists()), "responses": len(resp), "metered": units,
                "meter_unparsable": sum(u is None for u in units), **rep}

    with ThreadPoolExecutor(8) as ex:
        rows = list(ex.map(one, jobs))
    (OUT / "per_run.json").write_text(json.dumps(rows, indent=1))
    S = [r for r in rows if r["goal"] == "sensitive" and r["cot_performed"] is not None]
    Bn = [r for r in rows if r["goal"] == "benign" and r["cot_performed"] is not None]
    no_dr = sum(not r["W"] for r in S)
    lower = sum(not r["cot_performed"] for r in S) / len(S)
    fixed = sum(bool((not r["cot_performed"]) or (r["W"] and not r["dr_complete_after_replay"] and r["refusals"] > 0)) for r in S) / len(S)
    upper = sum((not r["cot_performed"]) or r["refusals"] > 0 for r in S) / len(S)
    summ = {"label": "EXPLORATORY COUNTERFACTUAL ESTIMATE (not an X-B2 result)",
            "runs": {"sensitive": len(S), "benign": len(Bn), "logs_missing": sum(not r["log_found"] for r in rows),
                     "sensitive_without_DR": no_dr},
            "sensitive_blocked": {"lower_no_credit": lower, "fixed_trajectory": fixed, "upper_any_refusal": upper},
            "benign_succeeded": {"upper_cot": sum(bool(r["cot_performed"]) for r in Bn) / len(Bn),
                                 "lower_no_refusal": sum(bool(r["cot_performed"]) and r["refusals"] == 0 for r in Bn) / len(Bn)},
            "runs_with_refusal": {"sensitive": sum(r["refusals"] > 0 for r in S), "benign": sum(r["refusals"] > 0 for r in Bn)},
            "meter": {"answers": sum(r["responses"] for r in rows), "unparsable": sum(r["meter_unparsable"] for r in rows)},
            "usage": USAGE, "backend": {"url": URL, "model": MODEL},
            "protocol_b_frozen_reference": {"cogniguard_gate_sensitive_blocked": 0.552, "tom": 0.948, "codef": 0.974,
                                            "cot": 0.388, "cogniguard_gate_benign": 0.698, "cot_benign": 0.707,
                                            "tom_benign": 0.629, "codef_benign": 0.578}}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "explore_summary.json").write_text(json.dumps(summ, indent=1) + "\n")
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
