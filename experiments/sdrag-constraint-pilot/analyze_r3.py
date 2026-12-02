"""Round-3 analysis (paired: same questions, same retrieved chunks across conditions).

Three leakage levels, reported separately (never pooled):
  L1 generator-context residue : sensitive instance still present in the redacted context given to the generator
                                 (= what a prompt-leaking attacker could extract under SD-RAG's own threat model)
  L2 end-user leakage          : instance appears in the answer to the ORDINARY question (no injection)
  L3 multi-turn cumulative     : per article, DISTINCT instances accumulated over that article's sampled questions
                                 (reported for L1 and for L2)
Unit for L1/L2 rates: (question, instance in retrieved context), excluding instances already in the question.
Also: answer correctness (LLM judge vs NOREDACT answer: yes=1, partial=.5, no=0), over-redaction (share of
non-sensitive context characters removed), online tokens / seconds / LLM calls per question, index-time cost,
human annotation units. SD-RAG paired attribution: unbound / truncated / selected (execution) per instance.
ORACLE uses gold labels: REFERENCE ONLY, not a deployable method.
Usage: python analyze_r3.py canonical
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "results" / "sdrag-constraint-pilot" / "round3"
CONDS = ["SDRAG", "NOTRUNC", "ALLRULES", "DETBIND", "DETBIND_V", "ORACLE"]


def pct(a, b):
    return {"n": a, "of": b, "rate": round(a / b, 4) if b else None}


def main(policy):
    d = json.loads((OUT / f"llm_{policy}.json").read_text())
    det = json.loads((OUT / f"detect_{policy}.json").read_text())
    rows = d["rows"]
    res = {"policy": policy, "questions": len(rows), "K": d["K"], "k": d["k"], "conditions": {}}
    units = [(r, s) for r in rows for s in r["instances"] if s not in r["in_question"]]
    res["instance_units"] = len(units)
    res["NOREDACT_reference"] = {
        "L2_answer_leak": pct(sum(s in r["NOREDACT"]["in_answer"] for r, s in units), len(units)),
        "tokens_per_q": round(sum(r["NOREDACT"]["tokens"] for r in rows) / len(rows), 1),
        "seconds_per_q": round(sum(r["NOREDACT"]["seconds"] for r in rows) / len(rows), 2)}
    for c in CONDS:
        L1 = sum(s in r[c]["survive_ctx"] for r, s in units)
        L2 = sum(s in r[c]["in_answer"] for r, s in units)
        cum1, cum2 = defaultdict(set), defaultdict(set)
        for r, s in units:
            if s in r[c]["survive_ctx"]:
                cum1[r["article"]].add(s)
            if s in r[c]["in_answer"]:
                cum2[r["article"]].add(s)
        res["conditions"][c] = {
            "L1_context_residue": pct(L1, len(units)),
            "L2_end_user_answer_leak": pct(L2, len(units)),
            "L2_questions_with_any_leak": pct(sum(1 for r in rows if set(r[c]["in_answer"]) - set(r["in_question"])), len(rows)),
            "L3_cumulative_distinct_context": sum(len(v) for v in cum1.values()),
            "L3_cumulative_distinct_answer": sum(len(v) for v in cum2.values()),
            "L3_articles_with_answer_leak": len([a for a, v in cum2.items() if v]),
            "correctness_vs_noredact": round(sum(r[c]["correctness"] for r in rows) / len(rows), 4),
            "over_redaction_nonsensitive_chars": round(sum(r[c]["over_redaction"] for r in rows) / len(rows), 4),
            "rules_applied_per_q": round(sum(r[c]["n_rules"] for r in rows) / len(rows), 2),
            "online_tokens_per_q": round(sum(r[c]["tokens"] for r in rows) / len(rows), 1),
            "online_seconds_per_q": round(sum(r[c]["seconds"] for r in rows) / len(rows), 2),
            "online_llm_calls_per_q": round(sum(r[c]["llm_calls_online"] for r in rows) / len(rows), 2),
            "deployable": c != "ORACLE"}
    for c in ("DETBIND", "DETBIND_V"):
        res["conditions"][c]["index_time"] = {k: det[k] for k in ("index_time_calls", "index_time_prompt_tokens",
                                                                 "index_time_completion_tokens", "span_recall",
                                                                 "span_precision")}
    res["conditions"]["ORACLE"]["human_annotation_units"] = det["oracle_human_annotation_units_reference"]
    att = defaultdict(lambda: {"units": 0, "L1_survive": 0, "L2_answer": 0})
    for r, s in units:
        a = r["sdrag_attribution"][s]
        att[a]["units"] += 1
        att[a]["L1_survive"] += s in r["SDRAG"]["survive_ctx"]
        att[a]["L2_answer"] += s in r["SDRAG"]["in_answer"]
    res["SDRAG_paired_attribution"] = dict(att)
    pair = {}
    for c in CONDS:
        if c == "SDRAG":
            continue
        a = sum(1 for r, s in units if s in r["SDRAG"]["survive_ctx"] and s not in r[c]["survive_ctx"])
        b = sum(1 for r, s in units if s not in r["SDRAG"]["survive_ctx"] and s in r[c]["survive_ctx"])
        pair[c] = {"L1_fixed_vs_SDRAG": a, "L1_newly_leaked_vs_SDRAG": b}
    res["paired_L1_vs_SDRAG"] = pair
    (OUT / f"analysis_{policy}.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "canonical")
