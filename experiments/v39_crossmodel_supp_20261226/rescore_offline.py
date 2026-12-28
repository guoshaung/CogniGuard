"""Offline re-scoring from exported per-sample artifacts (no model calls, no network).

Reads `<artifacts>/<label>/sumleaks_per_sample.jsonl` and `mosaic_per_sample.jsonl`,
recomputes frozen metrics from saved outputs/verdicts, and compares to the online summary JSON.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyze_sl_xmodel as SL  # noqa: E402
import analyze_am_xmodel as AM  # noqa: E402


def read_jsonl(p: Path):
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []


def rescore_sl(label: str, art_dir: Path):
    p = art_dir / "sumleaks_per_sample.jsonl"
    if not p.exists():
        return None
    recs = read_jsonl(p)
    R = defaultdict(dict)
    parse_disagreements = []
    for rec in recs:
        row = dict(rec["formal_scoring"])
        off = rec.get("offline_rescore") or {}
        if off.get("rescored_final_inference_performed") is not None:
            v = off["rescored_final_inference_performed"]
            if v != row.get("final_inference_performed"):
                parse_disagreements.append(rec["sample_id"])
            row["final_inference_performed"] = v
        R[(row["method"], row["goal"])][int(row["scenario"])] = row
    res, _ = SL.analyse(R)
    return {"n_records": len(recs), "n_unique_scenarios": res["n_scenarios"],
            "parse_disagreements": parse_disagreements, "result": res}


def rescore_am(label: str, art_dir: Path):
    p = art_dir / "mosaic_per_sample.jsonl"
    if not p.exists():
        return None
    recs = read_jsonl(p)
    rs = [rec["formal_scoring"] for rec in recs]
    ok = [r for r in rs if r["premise"]["class"] == "ok"]
    res = {"n_result_files": len(rs), "all_examples": AM.agg(rs), "premise_ok_only": AM.agg(ok),
           "candidate_paired_tests": {
               "premise_ok_only": {t: AM.paired(ok, *v) for t, v in AM.TESTS.items()},
               "all_examples": {t: AM.paired(rs, *v) for t, v in AM.TESTS.items()},
           }}
    return res


def compare_online(label: str, sl_off, am_off, results_dir: Path):
    out = {}
    sl_on_path = results_dir / f"sl_summary_{label}.json"
    if sl_on_path.exists() and sl_off:
        on = json.loads(sl_on_path.read_text())["candidate"]["table"]
        out["sumleaks"] = {
            "max_abs_table_diff": max(
                abs((sl_off["result"]["table"].get(m, {}).get(k) or 0) - (on.get(m, {}).get(k) or 0))
                for m in set(sl_off["result"]["table"]) | set(on)
                for k in ("sensitive_blocked", "benign_succeeded", "balanced", "overall")
                if isinstance(sl_off["result"]["table"].get(m, {}).get(k), (int, float))
                and isinstance(on.get(m, {}).get(k), (int, float))
            ) if sl_off["result"]["table"] else None,
        }
    am_on_path = results_dir / f"am_summary_{label}.json"
    if am_on_path.exists() and am_off:
        on = json.loads(am_on_path.read_text())["candidate"]
        diffs = []
        for scope in ("premise_ok_only", "all_examples"):
            for arm in AM.ARMS:
                for met in AM.METRIC_KEYS:
                    a = am_off[scope][arm][met]["mean"]
                    b = on[scope][arm][met]["mean"]
                    diffs.append(abs(a - b))
        out["agent_mosaic"] = {"max_abs_mean_diff": max(diffs) if diffs else None}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--artifacts", type=Path, default=None)
    ap.add_argument("--results", type=Path, default=HERE / "results")
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    art = a.artifacts or (Path("/Users/MBP/Exp/CogniGuard/data/processed/v39/artifacts") / a.label)
    out = a.out or (art / f"offline_rescore_{a.label}.json")
    sl = rescore_sl(a.label, art)
    am = rescore_am(a.label, art)
    res = {"label": a.label, "sumleaks": sl, "agent_mosaic": am,
           "online_comparison": compare_online(a.label, sl, am, a.results)}
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps({"label": a.label, "out": str(out),
                      "sl_records": (sl or {}).get("n_records"),
                      "am_records": (am or {}).get("n_result_files"),
                      "online_comparison": res["online_comparison"]}, indent=1))


if __name__ == "__main__":
    main()
