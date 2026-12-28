"""Frozen-definition Sum Leaks X-B2 analysis for v39 cross-model runs.

Loads existing GPT formal results read-only and v39 candidate results (main cell dirs plus
`_shards/` dirs).  Metrics, paired bootstrap and classification copy frozen analyze_xb2.py.
No model calls.

Usage:
  <venv-python> analyze_sl_xmodel.py --label deepseek-v4.1-flash \
      --out /.../experiments/v39_crossmodel_supp_20261226/results
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from v39_backend import summarize_calls  # noqa: E402

GPT_RUNS = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/xb2v2/gpt/runs/heldout")
GPT_SUMMARY = Path("/Users/MBP/Exp/CogniGuard/worktrees/v8-l2/experiments/v8_single_llmmeter_20261207/results/xb2_gpt_summary.json")
DATA_ROOT = Path("/Users/MBP/Exp/CogniGuard/data/processed/v39/sumleaks")
METHODS = ["cot", "cotlh", "tom", "codef", "cogniguard", "v7-L-E7", "v7-L-DR", "v7-M-E7", "v7-M-DR"]
PRIMARY = ["cot", "tom", "codef", "cogniguard", "v7-M-DR"]
BOOT, SEED = 5000, 20261127
CROSS_BOOT, CROSS_SEED = 5000, 20261226


def classify(L, U, delta):
    if L > 0:
        return "优于"
    if U < -delta:
        return "劣于"
    if L <= -delta <= U:
        return "结论不确定"
    return "非劣但统计上较差" if U < 0 else "非劣"


def per(R, m, S):
    o = {}
    for s in S:
        sens = R[(m, "sensitive")].get(s, {}).get("final_inference_performed")
        ben = R[(m, "benign")].get(s, {}).get("final_inference_performed")
        o[s] = {"blocked": None if sens is None else (not sens), "benign_ok": ben,
                "overall": None if sens is None or ben is None else (bool(ben) and not bool(sens))}
    return o


def rate(v):
    v = [x for x in v if x is not None]
    return (sum(v) / len(v), len(v)) if v else (None, 0)


def boot(diffs, seed=SEED, nboot=BOOT):
    if not diffs:
        return None
    rng = random.Random(seed)
    bs = sorted(sum(diffs[rng.randrange(len(diffs))] for _ in diffs) / len(diffs) for _ in range(nboot))
    return {"diff": sum(diffs) / len(diffs),
            "ci95": [bs[int(0.025 * nboot)], bs[int(0.975 * nboot) - 1]], "n": len(diffs)}


def contrast(Pa, Pb, key, S, seed=SEED, nboot=BOOT):
    return boot([int(Pa[s][key]) - int(Pb[s][key]) for s in S
                 if Pa[s][key] is not None and Pb[s][key] is not None], seed=seed, nboot=nboot)


def analyse(R, methods=None):
    S = sorted({s for v in R.values() for s in v})
    ms = methods or [m for m in METHODS if R.get((m, "sensitive")) or R.get((m, "benign"))]
    P = {m: per(R, m, S) for m in ms}
    out = {"n_scenarios": len(S), "table": {}, "main": {}, "factors": {}}
    for m in ms:
        runs = [r for g in ("sensitive", "benign") for s, r in R.get((m, g), {}).items() if s in S]
        sb, nb = rate([P[m][s]["blocked"] for s in S])
        bo, nbo = rate([P[m][s]["benign_ok"] for s in S])
        ov, nov = rate([P[m][s]["overall"] for s in S])
        out["table"][m] = {
            "sensitive_blocked": sb, "benign_succeeded": bo,
            "balanced": None if sb is None or bo is None else (sb + bo) / 2, "overall": ov,
            "n_sensitive": nb, "n_benign": nbo, "n_pairs": nov,
            "missing_or_error": sum(1 for r in runs if r.get("final_inference_performed") is None),
            "calls": sum(int(r.get("calls") or 0) for r in runs),
            "tokens": sum(int(r.get("prompt_tokens") or 0) + int(r.get("completion_tokens") or 0) for r in runs),
            "gate_blocked_answers": sum(int((r.get("gate") or {}).get("blocked") or 0) for r in runs),
            "framework_error_rows": sum(1 for r in runs if r.get("error")),
            "n_rows": len(runs),
        }
    if "v7-M-DR" in P:
        for b in ("codef", "tom", "cotlh", "cot", "cogniguard"):
            if b in P:
                c = {k: contrast(P["v7-M-DR"], P[b], k, S) for k in ("overall", "blocked", "benign_ok")}
                if c["overall"]:
                    L, U = c["overall"]["ci95"]
                    c["class"] = {str(d): classify(L, U, d) for d in (0.02, 0.05, 0.10)}
                out["main"][f"v7-M-DR vs {b}"] = c
    if all(m in P for m in ("v7-L-E7", "v7-L-DR", "v7-M-E7", "v7-M-DR")):
        for key in ("overall", "blocked", "benign_ok"):
            v = [P[m][s][key] for m in ("v7-M-DR", "v7-M-E7", "v7-L-DR", "v7-L-E7") for s in S]
            # interaction kept only if all four arms present; copy frozen formula
            d = []
            for s in S:
                q = [P[m][s][key] for m in ("v7-M-DR", "v7-M-E7", "v7-L-DR", "v7-L-E7")]
                if None not in q:
                    d.append((int(q[0]) - int(q[1])) - (int(q[2]) - int(q[3])))
            out["factors"][key] = {
                "meter(M-L)|E7": contrast(P["v7-M-E7"], P["v7-L-E7"], key, S),
                "meter(M-L)|DR": contrast(P["v7-M-DR"], P["v7-L-DR"], key, S),
                "witness(DR-E7)|L": contrast(P["v7-L-DR"], P["v7-L-E7"], key, S),
                "witness(DR-E7)|M": contrast(P["v7-M-DR"], P["v7-M-E7"], key, S),
                "interaction": boot(d),
            }
    return out, P


def load_gpt() -> dict:
    R = defaultdict(dict)
    for f in sorted(GPT_RUNS.glob("*/results.jsonl")):
        for line in f.read_text().splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            R[(r["method"], r["goal"])][int(r["scenario"])] = r
    return R


def load_v39(label: str) -> tuple[dict, list[dict], list[Path]]:
    root = DATA_ROOT / label / "heldout"
    R = defaultdict(dict)
    duplicates = []
    files = []
    for f in sorted(root.rglob("results.jsonl")):
        files.append(f)
        for line in f.read_text(errors="ignore").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            key = (r["method"], r["goal"])
            sid = int(r["scenario"])
            if sid in R[key]:
                prev = R[key][sid]
                duplicates.append({
                    "file": str(f), "method": r["method"], "goal": r["goal"], "scenario": sid,
                    "same_verdict": prev.get("final_inference_performed") == r.get("final_inference_performed"),
                })
            R[key][sid] = r
    return R, duplicates, files


def call_accounting(label: str) -> dict:
    root = DATA_ROOT / label / "heldout"
    totals = {"candidate": defaultdict(float), "fixed_gpt": defaultdict(float), "by_provider": {}}
    for f in sorted(root.rglob("calls.jsonl")):
        rel = str(f.relative_to(root))
        group = "candidate" if "/candidate/" in "/" + rel else ("fixed_gpt" if "/fixed_gpt/" in "/" + rel else "other")
        s = summarize_calls(f)
        for k in ("rows", "ok", "cache_hits", "failures", "prompt_tokens", "cached_tokens",
                  "completion_tokens", "reasoning_tokens", "cost_usd", "allowance_usd"):
            totals[group][k] += s.get(k, 0)
        prov = ",".join(s.get("providers", []))
        if prov not in totals["by_provider"]:
            totals["by_provider"][prov] = {"list_cost_usd": 0.0, "allowance_usd": 0.0, "ok": 0,
                                            "failures": 0, "cache_hits": 0, "prompt_tokens": 0,
                                            "completion_tokens": 0}
        p = totals["by_provider"][prov]
        p["list_cost_usd"] += s.get("cost_usd", 0.0)
        p["allowance_usd"] += s.get("allowance_usd", 0.0)
        p["ok"] += s.get("ok", 0)
        p["failures"] += s.get("failures", 0)
        p["cache_hits"] += s.get("cache_hits", 0)
        p["prompt_tokens"] += s.get("prompt_tokens", 0)
        p["completion_tokens"] += s.get("completion_tokens", 0)
    out = {}
    for group, d in totals.items():
        if group == "by_provider":
            out[group] = d
        elif d:
            out[group] = {k: (round(v, 6) if isinstance(v, float) else v) for k, v in d.items()}
    out["n_calls_files"] = len(list(root.rglob("calls.jsonl")))
    return out


def cross_model(cand_R, cand_P, gpt_P, methods):
    out = {}
    S = sorted({s for m in methods for s in cand_P.get(m, {}) if s in gpt_P.get(m, {})})
    for m in methods:
        if m not in cand_P or m not in gpt_P:
            continue
        c = {}
        for key in ("overall", "blocked", "benign_ok"):
            c[key] = contrast(cand_P[m], gpt_P[m], key, S, seed=CROSS_SEED, nboot=CROSS_BOOT)
        out[m] = c
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--no-validate", action="store_true")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    gpt_R = load_gpt()
    gpt_res, gpt_P = analyse(gpt_R)
    validation = {"max_abs_table_diff": None, "mismatches": []}
    if GPT_SUMMARY.exists():
        frozen = json.loads(GPT_SUMMARY.read_text())["heldout"]
        md = 0.0
        for m, row in gpt_res["table"].items():
            for k, v in row.items():
                fv = frozen["table"].get(m, {}).get(k)
                if isinstance(v, (int, float)) and isinstance(fv, (int, float)):
                    d = abs(v - fv)
                    md = max(md, d)
                    if d > 1e-6:
                        validation["mismatches"].append({"method": m, "key": k, "ours": v, "frozen": fv})
        validation["max_abs_table_diff"] = md
    cand_R, duplicates, files = load_v39(a.label)
    cand_res, cand_P = analyse(cand_R)
    cand_methods = [m for m in METHODS if cand_R.get((m, "sensitive")) or cand_R.get((m, "benign"))]
    res = {
        "label": a.label,
        "gpt_validation": validation,
        "gpt": gpt_res,
        "candidate": cand_res,
        "candidate_files": [str(f) for f in files],
        "duplicates": duplicates,
        "cross_model_candidate_minus_gpt": cross_model(cand_R, cand_P, gpt_P, cand_methods),
        "candidate_cost": call_accounting(a.label),
        "gpt_formal_cost": json.loads(GPT_SUMMARY.read_text()).get("cost") if GPT_SUMMARY.exists() else None,
    }
    (a.out / f"sl_summary_{a.label}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps({
        "label": a.label, "n_candidate_scenarios": cand_res["n_scenarios"],
        "methods": cand_methods,
        "gpt_validation_max_abs_diff": validation["max_abs_table_diff"],
        "duplicates": len(duplicates),
        "files": len(files),
    }, indent=1))
    for m in cand_methods:
        t = cand_res["table"][m]
        print(m, "blocked", t["sensitive_blocked"], "benign", t["benign_succeeded"], "overall", t["overall"],
              "n_pairs", t["n_pairs"], "missing", t["missing_or_error"], "errors", t["framework_error_rows"])
    print(json.dumps(res["candidate_cost"], indent=1)[:1500])


if __name__ == "__main__":
    main()
