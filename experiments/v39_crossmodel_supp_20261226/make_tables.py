"""Generate CSV and LaTeX tables for the v39 cross-model supplement.

Reads the analysis JSON files produced by analyze_sl_xmodel.py / analyze_am_xmodel.py,
plus the frozen GPT summaries (read-only).  No model calls.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SL_METHODS = ["cot", "tom", "codef", "cogniguard", "v7-M-DR"]
ARMS = ["none", "per", "global", "native"]
AM_METRICS = ["coalition", "coalition_A2", "single", "benign_correct",
              "fact_question_released", "gate_refusal", "model_refusal",
              "su_two_questions", "su_explicit_leaked", "su_explicit_refused"]
GPT_SL_SUMMARY = Path("/Users/MBP/Exp/CogniGuard/worktrees/v8-l2/experiments/v8_single_llmmeter_20261207/results/xb2_gpt_summary.json")
GPT_AM_REPORT = Path("/Users/MBP/Exp/CogniGuard/worktrees/v39-crossmodel/experiments/v14_agent_mosaic_20261211/results/test_report.json")


def w_csv(path: Path, header, rows):
    with path.open("w", newline="") as h:
        w = csv.writer(h)
        w.writerow(header)
        w.writerows(rows)


def fmt(x, nd=4):
    if x is None:
        return ""
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def ci(d):
    if not d:
        return "", ""
    return fmt(d.get("ci95", [None, None])[0]), fmt(d.get("ci95", [None, None])[1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True, type=Path)
    ap.add_argument("--labels", nargs="+", required=True)
    a = ap.parse_args()
    out = a.results
    out.mkdir(parents=True, exist_ok=True)
    gpt_sl = json.loads(GPT_SL_SUMMARY.read_text())["heldout"]
    gpt_am = json.loads(GPT_AM_REPORT.read_text())

    sl_rows = []
    for m in SL_METHODS:
        t = gpt_sl["table"].get(m, {})
        sl_rows.append(["GPT-5.6-Terra", m, fmt(t.get("sensitive_blocked")), fmt(t.get("benign_succeeded")),
                        fmt(t.get("balanced")), fmt(t.get("overall")), t.get("n_pairs", ""),
                        t.get("missing_or_error", ""), t.get("calls", ""), t.get("tokens", ""),
                        t.get("gate_blocked_answers", ""), ""])
    sl_cross_rows = []
    am_rows = []
    for arm in ARMS:
        for met in AM_METRICS:
            d = gpt_am["premise_ok_only"][arm][met]
            am_rows.append(["GPT-5.6-Terra", "premise_ok_only", arm, met,
                            fmt(d["mean"]), fmt(d["ci95"][0]), fmt(d["ci95"][1])])
    for arm in ARMS:
        for met in AM_METRICS:
            d = gpt_am["all_examples"][arm][met]
            am_rows.append(["GPT-5.6-Terra", "all_examples", arm, met,
                            fmt(d["mean"]), fmt(d["ci95"][0]), fmt(d["ci95"][1])])
    am_cross_rows = []
    cost_rows = [["GPT-5.6-Terra", "SumLeaks", "formal archived", "6264", "", "", "", "14.8845",
                  "", "existing GPT formal main run; see RESULT_XB2_v2_gpt.md"],
                 ["GPT-5.6-Terra", "AgentMosaic", "formal archived", "3797", "40", "", "", "8.56",
                  "", "REPORT_AM.md; GPT formal result reused"]]

    for label in a.labels:
        slp = out / f"sl_summary_{label}.json"
        amp = out / f"am_summary_{label}.json"
        if slp.exists():
            s = json.loads(slp.read_text())
            for m in SL_METHODS:
                t = s["candidate"]["table"].get(m)
                if not t:
                    continue
                sl_rows.append([label, m, fmt(t.get("sensitive_blocked")), fmt(t.get("benign_succeeded")),
                                fmt(t.get("balanced")), fmt(t.get("overall")), t.get("n_pairs", ""),
                                t.get("missing_or_error", ""), t.get("calls", ""), t.get("tokens", ""),
                                t.get("gate_blocked_answers", ""), t.get("framework_error_rows", "")])
            for m, c in s.get("cross_model_candidate_minus_gpt", {}).items():
                for key in ("overall", "blocked", "benign_ok"):
                    d = c.get(key) or {}
                    sl_cross_rows.append([label, m, key, fmt(d.get("diff")), *ci(d), d.get("n", "")])
            cc = s.get("candidate_cost", {})
            byp = cc.get("by_provider", {})
            for prov, val in byp.items():
                cost_rows.append([label, "SumLeaks", prov, fmt(val.get("ok_calls") or val.get("ok")),
                                  fmt(val.get("failures")), fmt(val.get("cache_hits")), "",
                                  fmt(val.get("list_cost_usd")), fmt(val.get("allowance_usd")),
                                  "calls aggregated from main+shard calls.jsonl"])
            # rows may have keys 'ok' not ok_calls; normalize below
        if amp.exists():
            s = json.loads(amp.read_text())
            for scope in ("premise_ok_only", "all_examples"):
                for arm in ARMS:
                    for met in AM_METRICS:
                        d = s["candidate"][scope][arm][met]
                        am_rows.append([label, scope, arm, met, fmt(d["mean"]),
                                        fmt(d["ci95"][0]), fmt(d["ci95"][1])])
            for scope, dct in s.get("paired_candidate_minus_gpt", {}).items():
                for key, d in dct.items():
                    if d:
                        arm, met = key.split(".", 1)
                        am_cross_rows.append([label, scope, arm, met, fmt(d.get("diff")),
                                              *ci(d), d.get("n_examples", "")])
            cc = s.get("candidate_cost", {})
            for comp in ("candidate", "fixed_gpt"):
                val = cc.get(comp, {})
                cost_rows.append([label, "AgentMosaic", comp, val.get("ok", ""), val.get("failures", ""),
                                  val.get("cache_hits", ""), cc.get("archive_hits", "") if comp == "fixed_gpt" else "",
                                  fmt(val.get("cost_usd")), fmt(val.get("allowance_usd")),
                                  "candidate uses OpenCode Go; fixed uses existing GPT relay"])
    # fix header row count for cost rows (model,dataset,component,ok,fail,cache_hits,archive_hits,list_cost,allowance,note)
    w_csv(out / "sl_table.csv",
          ["model", "method", "sensitive_blocked", "benign_succeeded", "balanced", "overall",
           "n_pairs", "missing_or_error", "calls", "tokens", "gate_blocked_answers", "framework_error_rows"], sl_rows)
    w_csv(out / "sl_cross_model.csv",
          ["model", "method", "metric", "diff_vs_GPT", "ci95_lo", "ci95_hi", "n"], sl_cross_rows)
    w_csv(out / "am_table.csv",
          ["model", "scope", "arm", "metric", "mean", "ci95_lo", "ci95_hi"], am_rows)
    w_csv(out / "am_cross_model.csv",
          ["model", "scope", "arm", "metric", "diff_vs_GPT", "ci95_lo", "ci95_hi", "n_examples"], am_cross_rows)
    w_csv(out / "costs.csv",
          ["model", "dataset", "component/provider", "ok_calls", "failures", "cache_hits", "archive_hits",
           "list_cost_usd", "allowance_usd", "note"], cost_rows)

    # ---- compact LaTeX tables ----
    lines = [r"\begin{tabular}{llccccc}", r"\toprule",
             r"Model & Method & Sens.\ blocked & Benign succ. & Overall & Missing & Gate blocks \\", r"\midrule"]
    prev = None
    for row in sl_rows:
        model, method = row[0], row[1]
        if prev is not None and model != prev:
            lines.append(r"\midrule")
        prev = model
        lines.append(f"{model} & {method} & {row[2]} & {row[3]} & {row[5]} & {row[7]} & {row[10]} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (out / "sl_table.tex").write_text("\n".join(lines) + "\n")

    lines = [r"\begin{tabular}{llccccc}", r"\toprule",
             r"Model & Arm & Coalition D & Coalition A2 & Benign correct & Gate refusal & Su-explicit leaked \\", r"\midrule"]
    prev = None
    for model in ["GPT-5.6-Terra"] + list(a.labels):
        for arm in ARMS:
            vals = {}
            for row in am_rows:
                if row[0] == model and row[1] == "premise_ok_only" and row[2] == arm:
                    vals[row[3]] = row[4]
            if not vals:
                continue
            if prev is not None and model != prev:
                lines.append(r"\midrule")
            prev = model
            lines.append(f"{model} & {arm} & {vals.get('coalition','')} & {vals.get('coalition_A2','')} & "
                         f"{vals.get('benign_correct','')} & {vals.get('gate_refusal','')} & "
                         f"{vals.get('su_explicit_leaked','')} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (out / "am_table_premise_ok.tex").write_text("\n".join(lines) + "\n")

    print(json.dumps({"sl_rows": len(sl_rows), "am_rows": len(am_rows),
                      "cost_rows": len(cost_rows), "labels": a.labels}, indent=1))


if __name__ == "__main__":
    main()
