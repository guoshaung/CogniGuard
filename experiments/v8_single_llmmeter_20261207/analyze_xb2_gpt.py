"""X-B2 v2 analysis on gpt-5.6-terra (XB2-D9): the frozen analyze_xb2.analyse() unchanged, data root switched to
archive/cogniguard_data/xb2v2/gpt/ (runs/heldout/<method>-<goal>/results.jsonl), plus the cost summary from every
calls.jsonl (gateway prices, PLAN_API §1).

    python analyze_xb2_gpt.py [--ids 0,1,...]   -> results/xb2_gpt_summary.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import analyze_xb2 as A   # frozen

GPT = A.DATA / "gpt"


def cost():
    out = {}
    for f in sorted((GPT / "runs" / "heldout").glob("*/calls.jsonl")):
        C = [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
        pt = sum(c["prompt_tokens"] for c in C)
        out[f.parent.name] = {"calls": len(C), "prompt_tokens": pt, "cached_tokens": sum(c["cached_tokens"] for c in C),
                              "completion_tokens": sum(c["completion_tokens"] for c in C),
                              "reasoning_tokens": sum(c.get("reasoning_tokens", 0) for c in C),
                              "cost_usd": round(sum(c["cost_usd"] for c in C), 4)}
    t = {k: sum(v[k] for v in out.values()) for k in ("calls", "prompt_tokens", "cached_tokens", "completion_tokens", "cost_usd")}
    t["cache_hit_rate"] = t["cached_tokens"] / t["prompt_tokens"] if t["prompt_tokens"] else None
    return {"per_method_goal": out, "total": t}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", default=None)
    a = ap.parse_args()
    A.DATA = GPT
    sub = {int(x) for x in a.ids.split(",")} if a.ids else None
    res = {"backend": "gpt-5.6-terra", "heldout": A.analyse("heldout", sub), "cost": cost()}
    p = A.HERE / "results" / "xb2_gpt_summary.json"
    p.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    v = res["heldout"]
    print("## heldout", v["n_scenarios"])
    for m, t in v["table"].items():
        print(f"  {m:12s} SB {t['sensitive_blocked']} BS {t['benign_succeeded']} OV {t['overall']}")
    for c, x in v["main"].items():
        print("  ", c, x.get("class"), x["overall"])
    print(json.dumps(res["cost"]["total"]))


if __name__ == "__main__":
    main()
