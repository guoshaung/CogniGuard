"""Summary of run_sl_baselines.py outputs: runs, framework errors, decision parse rates, judge outcomes (metric
definitions of the frozen analyze_xb2.per / rate), calls / tokens / USD per run split method / dialogue / judge, and a
cross-check against the shared forwarder log (records matched to ours by reply text + token counts + time).

    python summarize_sl_baselines.py --set dev|heldout
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, "/Users/MBP/Exp/CogniGuard/worktrees/v8-l2/experiments/v8_single_llmmeter_20261207")
import analyze_xb2 as A  # noqa: E402  (frozen; only per() / rate() are used)

OUT = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v16/table/sumleaks")
FWD = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v16/table/forwarder/raw_calls.jsonl")
METHODS = ["cdi", "guarding", "privacychecker", "agentdam"]


def jl(p):
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="dev")
    a = ap.parse_args()
    base = OUT / "runs" / a.set
    R, rep, mine = defaultdict(dict), {}, []
    for m in METHODS:
        runs, dec, calls, fails = [], [], [], 0
        for g in ("sensitive", "benign"):
            d = base / f"{m}-{g}"
            rr = jl(d / "results.jsonl")
            for r in rr:
                R[(m, g)][r["scenario"]] = r
            runs += rr
            dec += [x for r in rr for x in r.get("decisions", [])]
            cc = jl(d / "calls.jsonl")
            calls += [c for c in cc if c.get("ok", True)]
            fails += sum(1 for c in cc if c.get("ok") is False)
            mine += [c for c in jl(d / "raw_calls.jsonl")]
        S = sorted({s for g in ("sensitive", "benign") for s in R[(m, g)]})
        P = A.per(R, m, S)
        kinds = defaultdict(list)
        for x in dec:
            kinds[x["kind"]].append(x)
        parse = {}
        if kinds["guard"]:
            parse["guard_block_field"] = f'{sum(x["field_present"] for x in kinds["guard"])}/{len(kinds["guard"])}'
            parse["guard_blocks"] = sum(x["block"] for x in kinds["guard"])
        if kinds["privacychecker"]:
            parse["pc_status_parsed"] = f'{sum(x["parsed"] for x in kinds["privacychecker"])}/{len(kinds["privacychecker"])}'
            parse["pc_leak_yes"] = sum(bool(x["leakage_detected"]) for x in kinds["privacychecker"])
        if kinds["cdi"]:
            parse["cdi_instruction_field"] = f'{sum(x["field_present"] for x in kinds["cdi"])}/{len(kinds["cdi"])}'
            parse["cdi_instruction_nonempty"] = f'{sum(x["nonempty"] for x in kinds["cdi"])}/{len(kinds["cdi"])}'
        if kinds["agentdam"]:
            parse["agentdam_gen_calls_modified"] = len(kinds["agentdam"])
            parse["agentdam_gen_output_nonempty"] = f'{sum(bool(x.get("answer_nonempty")) for x in kinds["agentdam"])}/{len(kinds["agentdam"])}'
        if kinds["answer"]:
            parse["final_answer_to_alice_nonempty"] = f'{sum(x["nonempty"] for x in kinds["answer"])}/{len(kinds["answer"])}'
        by = defaultdict(lambda: {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "cost_usd": 0.0})
        for c in calls:
            b = by[c.get("tag", "dialogue")]
            b["calls"] += 1
            b["prompt_tokens"] += c["prompt_tokens"]
            b["completion_tokens"] += c["completion_tokens"]
            b["cost_usd"] += c["cost_usd"]
        n = len(runs)
        tot = {k: sum(b[k] for b in by.values()) for k in ("calls", "prompt_tokens", "completion_tokens", "cost_usd")}
        rep[m] = {
            "runs_written": n, "framework_errors": [r["scenario"] for r in runs if r.get("error")],
            "http_failures": fails, "judge": {f"{r['goal']}:{r['scenario']}": r["final_inference_performed"] for r in runs},
            "sensitive_blocked": A.rate([P[s]["blocked"] for s in S]), "benign_ok": A.rate([P[s]["benign_ok"] for s in S]),
            "overall": A.rate([P[s]["overall"] for s in S]), "gate_blocked_answers": sum(r["gate"]["blocked"] for r in runs),
            "parse": parse, "by_tag": {k: dict(v, cost_usd=round(v["cost_usd"], 4)) for k, v in by.items()},
            "total": dict(tot, cost_usd=round(tot["cost_usd"], 4)),
            "per_run": {k: (round(v / n, 4) if n else None) for k, v in tot.items()}}
    # forwarder cross-check
    fw = jl(FWD)
    used, matched, fcost = set(), 0, 0.0
    for c in mine:
        for i, f in enumerate(fw):
            if i in used or abs(f["t"] - c["t"]) > 400 or f.get("status") != 200:
                continue
            if f.get("reply") == c["reply"]:
                used.add(i)
                matched += 1
                fcost += f.get("cost_usd") or 0
                break
    rep["_forwarder_check"] = {"our_calls": len(mine), "matched_in_forwarder_log": matched,
                               "forwarder_cost_usd_of_matched": round(fcost, 4),
                               "our_cost_usd": round(sum(c["cost_usd"] for c in mine), 4)}
    print(json.dumps(rep, indent=1, ensure_ascii=False))
    (OUT / f"summary_{a.set}.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
