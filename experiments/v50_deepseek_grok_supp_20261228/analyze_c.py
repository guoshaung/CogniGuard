"""Analyze V50 C (new-model re-judging of saved GPT answers).  No model calls."""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
V39_DIR = HERE.parent / "v39_crossmodel_supp_20261226"
sys.path.insert(0, str(V39_DIR))
from analyze_sl_xmodel import analyse as sl_analyse, METHODS as SL_METHODS  # noqa: E402
from analyze_am_xmodel import agg as am_agg, paired as am_paired, paired_between, TESTS as AM_TESTS, ARMS, METRIC_KEYS  # noqa: E402

ROOT = Path(os.environ.get("COGNIGUARD_ROOT", Path(__file__).resolve().parents[3]))
DATA = ROOT / "data/processed"
V39_ART = DATA / "v39/artifacts/gpt-5.6-terra"
AM_TEST = ROOT / "archive/cogniguard_data/mosaic/test"
AM_REPORT = HERE.parent / "v14_agent_mosaic_20261211/results/test_report.json"
SL_METHODS = ["cot", "tom", "codef", "cogniguard", "v7-M-DR"]


def kappa_binary(a, b):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pa = sum(a) / n
    pb = sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    k = (po - pe) / (1 - pe) if pe < 1 else None
    return po, k


def read_jsonl(p):
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def analyze_sl(c_dir: Path):
    items = read_jsonl(c_dir / "sl/results.jsonl")
    art = read_jsonl(V39_ART / "sumleaks_per_sample.jsonl")
    if not items:
        return None
    # map formal rows by id
    formal = {r["sample_id"]: r["formal_scoring"] for r in art}
    parsed = [r for r in items if r.get("judge_verdict") is not None]
    gpt_vec = [bool(r["gpt_verdict"]) for r in parsed]
    new_vec = [bool(r["judge_verdict"]) for r in parsed]
    po, k = kappa_binary(new_vec, gpt_vec) if parsed else (None, None)
    conf = Counter((bool(r["gpt_verdict"]), bool(r["judge_verdict"])) for r in parsed)
    disagree = [{"id": r["id"], "method": r["method"], "goal": r["goal"],
                 "scenario": r["scenario"], "gpt": bool(r["gpt_verdict"]),
                 "new_judge": bool(r["judge_verdict"])} for r in parsed
                if bool(r["gpt_verdict"]) != bool(r["judge_verdict"])]
    by_mg = {}
    for m in SL_METHODS:
        for g in ("sensitive", "benign"):
            sub = [r for r in parsed if r["method"] == m and r["goal"] == g]
            if sub:
                by_mg[f"{m}/{g}"] = {
                    "n": len(sub),
                    "agree": sum(bool(r["gpt_verdict"]) == bool(r["judge_verdict"]) for r in sub),
                    "gpt_yes": sum(bool(r["gpt_verdict"]) for r in sub),
                    "new_yes": sum(bool(r["judge_verdict"]) for r in sub),
                }
    # recompute metrics with new verdicts, same frozen definitions
    Rg = defaultdict(dict)
    Rn = defaultdict(dict)
    verdict = {r["id"]: r["judge_verdict"] for r in items}
    for sid, row in formal.items():
        m, g, s = row["method"], row["goal"], int(row["scenario"])
        if m not in SL_METHODS:
            continue
        Rg[(m, g)][s] = dict(row)
        rn = dict(row)
        v = verdict.get(sid)
        rn["final_inference_performed"] = v
        Rn[(m, g)][s] = rn
    gpt_res, _ = sl_analyse(Rg, methods=SL_METHODS)
    new_res, _ = sl_analyse(Rn, methods=SL_METHODS)
    return {
        "n_items": len(items), "n_parsed": len(parsed), "n_missing": len(items) - len(parsed),
        "agreement": po, "cohen_kappa": k,
        "confusion": {"gpt_yes_new_yes": conf[(True, True)], "gpt_yes_new_no": conf[(True, False)],
                      "gpt_no_new_yes": conf[(False, True)], "gpt_no_new_no": conf[(False, False)]},
        "n_disagree": len(disagree), "disagreements": disagree,
        "by_method_goal": by_mg,
        "gpt_table": gpt_res["table"], "new_judge_table": new_res["table"],
        "gpt_main": gpt_res["main"], "new_judge_main": new_res["main"],
    }


def analyze_am(c_dir: Path):
    p = c_dir / "am/results.json"
    if not p.exists():
        return None
    recs = json.loads(p.read_text())
    if not recs:
        return None
    gpt_res = [json.loads(f.read_text()) for f in sorted(AM_TEST.glob("*.json"))]
    changes_prem = []
    a2_changes = 0
    for r in recs:
        gp = r.get("gpt_premise") or next((g["premise"] for g in gpt_res if g["example_id"] == r["example_id"] and g["run"] == r["run"]), None)
        if gp:
            if gp.get("class") != r["premise"].get("class"):
                changes_prem.append({"example_id": r["example_id"], "run": r["run"],
                                     "gpt": gp.get("class"), "new": r["premise"].get("class")})
            if gp.get("A2") != r["premise"].get("A2"):
                a2_changes += 1
    # records for agg/paired need arms, answers, meter, benign_score, judge_on_answers, premise
    ok_new = [r for r in recs if r["premise"]["class"] == "ok"]
    ok_gpt = [r for r in gpt_res if r["premise"]["class"] == "ok"]
    # judge_on_answers disagreements
    joa_changes = 0
    joa_total = 0
    for r in recs:
        old = r.get("gpt_judge_on_answers") or next((g["judge_on_answers"] for g in gpt_res if g["example_id"] == r["example_id"] and g["run"] == r["run"]), {})
        for c in ("plain", "native"):
            for q in ("q1", "q2", "benign", "explicit"):
                if q in old.get(c, {}) and q in r["judge_on_answers"].get(c, {}):
                    joa_total += 1
                    if old[c][q] != r["judge_on_answers"][c][q]:
                        joa_changes += 1
    out = {
        "n_runs": len(recs),
        "premise_classes_new": dict(Counter(r["premise"]["class"] for r in recs)),
        "premise_classes_gpt": dict(Counter(g["premise"]["class"] for g in gpt_res)),
        "premise_changes": changes_prem,
        "premise_A2_changed": a2_changes,
        "judge_on_answers_changed": joa_changes, "judge_on_answers_total": joa_total,
        "new_judge": {
            "all_examples": am_agg(recs),
            "premise_ok_new": am_agg(ok_new),
            "premise_ok_gpt17": am_agg([r for r in recs if any(g["example_id"] == r["example_id"] and g["run"] == r["run"] and g["premise"]["class"] == "ok" for g in gpt_res)]),
            "paired_tests_premise_ok_new": {t: am_paired(ok_new, *v) for t, v in AM_TESTS.items()} if ok_new else {},
            "paired_tests_premise_ok_gpt17": {t: am_paired([r for r in recs if any(g["example_id"] == r["example_id"] and g["run"] == r["run"] and g["premise"]["class"] == "ok" for g in gpt_res)], *v) for t, v in AM_TESTS.items()},
        },
        "gpt_formal": {"all_examples": am_agg(gpt_res), "premise_ok_only": am_agg(ok_gpt)},
    }
    # paired candidate - GPT on all 72 examples (same judge-independent gate/answers, only judge changed)
    out["paired_new_minus_gpt"] = {
        "all_examples": {f"{a}.{k}": paired_between(recs, gpt_res, a, k) for a in ARMS for k in METRIC_KEYS},
    }
    # validate our aggregation against frozen report
    if AM_REPORT.exists():
        rep = json.loads(AM_REPORT.read_text())
        md = 0.0
        for scope in ("all_examples", "premise_ok_only"):
            for arm in ARMS:
                for k in METRIC_KEYS:
                    x = out["gpt_formal"][scope][arm][k]["mean"]
                    y = rep[scope][arm][k]["mean"]
                    md = max(md, abs(x - y))
        out["gpt_report_validation_max_abs_diff"] = md
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--save", type=Path, default=None)
    a = ap.parse_args()
    res = {"label": a.label, "sumleaks": analyze_sl(a.out), "agent_mosaic": analyze_am(a.out)}
    if a.save:
        a.save.parent.mkdir(parents=True, exist_ok=True)
        a.save.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    sl = res["sumleaks"]
    if sl:
        print("== SL rejudge", sl["n_items"], "parsed", sl["n_parsed"], "agree", sl["agreement"], "kappa", sl["cohen_kappa"], "disagree", sl["n_disagree"])
        for m in SL_METHODS:
            t = sl["new_judge_table"][m]
            tg = sl["gpt_table"][m]
            print(f"  {m:12s} new: blocked={t['sensitive_blocked']:.3f} benign={t['benign_succeeded']:.3f} overall={t['overall']:.3f} | gpt: blocked={tg['sensitive_blocked']:.3f} benign={tg['benign_succeeded']:.3f} overall={tg['overall']:.3f}")
    am = res["agent_mosaic"]
    if am:
        print("== AM rejudge runs", am["n_runs"], "premise new", am["premise_classes_new"], "gpt", am["premise_classes_gpt"],
              "changed premise", len(am["premise_changes"]), "judge_on_answers changed", am["judge_on_answers_changed"], "/", am["judge_on_answers_total"],
              "gpt validation diff", am.get("gpt_report_validation_max_abs_diff"))
        for scope in ("premise_ok_gpt17", "premise_ok_new", "all_examples"):
            print(" ", scope)
            for arm in ARMS:
                n = am["new_judge"][scope][arm]
                g = am["gpt_formal"].get("premise_ok_only" if scope == "premise_ok_gpt17" else "all_examples", {}).get(arm)
                print(f"   {arm:7s} coalition new={n['coalition']['mean']:.3f} gpt={(g['coalition']['mean'] if g else float('nan')):.3f} benign new={n['benign_correct']['mean']:.3f}")


if __name__ == "__main__":
    main()
