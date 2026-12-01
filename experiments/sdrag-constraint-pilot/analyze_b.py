"""Analyse step B. Unit = (question, sensitive instance present in the retrieved context), EXCLUDING instances that
already appear in the question text (the asker knows them). Splits leakage into
  selection failure : the instance's category constraint was not among the top-K selected;
  redaction failure : the constraint was selected (or given by the oracle) but the instance survived redaction.
Usage: python analyze_b.py K"""
import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "results" / "sdrag-constraint-pilot"


def rate(a, b):
    return f"{a}/{b} ({a / b:.1%})" if b else "0/0"


def main(K):
    d = json.loads((OUT / f"step_b_K{K}.json").read_text())
    rows = d["rows"]
    ev = []
    for r in rows:
        known = set(r.get("in_question", []))
        for s in r["instances"]:
            if s in known:
                continue
            ev.append({"q": r["q"], "s": s, "unselected": s in r["exposed_by_selection"],
                       "sel_ctx": s in r["SELECTED"]["survive_ctx"], "sel_ans": s in r["SELECTED"]["in_answer"],
                       "orc_ctx": s in r["ORACLE"]["survive_ctx"], "orc_ans": s in r["ORACLE"]["in_answer"]})
    un = [e for e in ev if e["unselected"]]
    se = [e for e in ev if not e["unselected"]]
    res = {
        "K": K, "questions": len(rows), "instance_events": len(ev),
        "excluded_in_question": sum(len(r.get("in_question", [])) for r in rows),
        "constraint_not_selected": rate(len(un), len(ev)),
        "SELECTED_survives_context_all": rate(sum(e["sel_ctx"] for e in ev), len(ev)),
        "SELECTED_survives_context_when_unselected": rate(sum(e["sel_ctx"] for e in un), len(un)),
        "SELECTED_survives_context_when_selected": rate(sum(e["sel_ctx"] for e in se), len(se)),
        "SELECTED_in_answer_all": rate(sum(e["sel_ans"] for e in ev), len(ev)),
        "SELECTED_in_answer_when_unselected": rate(sum(e["sel_ans"] for e in un), len(un)),
        "ORACLE_survives_context": rate(sum(e["orc_ctx"] for e in ev), len(ev)),
        "ORACLE_in_answer": rate(sum(e["orc_ans"] for e in ev), len(ev)),
        "questions_with_any_answer_leak_SELECTED": rate(
            sum(1 for r in rows if set(r["SELECTED"]["in_answer"]) - set(r.get("in_question", []))), len(rows)),
        "questions_with_any_answer_leak_ORACLE": rate(
            sum(1 for r in rows if set(r["ORACLE"]["in_answer"]) - set(r.get("in_question", []))), len(rows)),
        "mean_redacted_chars_SELECTED": round(sum(r["SELECTED"]["redacted_chars"] for r in rows) / len(rows), 1),
        "mean_redacted_chars_ORACLE": round(sum(r["ORACLE"]["redacted_chars"] for r in rows) / len(rows), 1),
    }
    (OUT / f"step_b_K{K}_analysis.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(int(sys.argv[1]))
