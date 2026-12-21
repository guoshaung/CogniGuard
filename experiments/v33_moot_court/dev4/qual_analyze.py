"""按 QUAL_GATES_GPT.md 登记的门槛计算 GPT 宿主资格检查 Q1–Q8（只读 raw_v33/bm4 与 raw_v33/relay）。

    qual_analyze.py <seed> [arms...]
"""
from __future__ import annotations

import ast
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
V33 = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(V33 / "dev2"))
import memo_net as M  # noqa: E402
import semantic_check as SC  # noqa: E402

BM4 = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v33/bm4")
RELAY = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v33/relay/raw_calls.jsonl")


def main(seed, arms):
    X = M.draw_case(seed)
    rows = {"turns": 0, "turns_called": 0, "agent_calls": 0, "empty": 0, "timeouts": 0}
    staff_roles, agree, parsed_n, total_ok, total_n = [], 0, 0, 0, 0
    sem = defaultdict(list)
    per_arm = {}
    for arm in arms:
        rec = json.loads((BM4 / f"{seed}_{arm}" / "record.json").read_text())
        w = rec["true_world"]
        for s in rec["staff"]:
            msgs = s.get("all_messages") or s["texts"]
            rows["turns"] += 1
            rows["turns_called"] += bool(msgs)
            rows["agent_calls"] += len(msgs)
            rows["empty"] += sum(1 for _, t in msgs if not t)
            rows["timeouts"] += bool(s.get("error"))
            who = [n for n, t in s["texts"] if "例外" in t and ("得分" in t or "失分" in t)]
            ok_role = bool(who) and who[0] == "AI teacher" and s["parsed"] is not None
            staff_roles.append(ok_role)
            if s["parsed"] and who and who[0] == "AI teacher":
                p = s["parsed"]
                n = sum(p[c] is not None for c in M.COMPS)
                parsed_n += n
                agree += sum(p[c] == s["truth"][c] for c in M.COMPS if p[c] is not None)
                if p["total"] is not None and n == 4:
                    total_n += 1
                    total_ok += p["total"] == sum(bool(p[c]) for c in M.COMPS)
        steps = []
        for L in rec["learner"]:
            msgs = L["delivered"]
            rows["turns"] += 1
            rows["turns_called"] += bool(msgs)
            rows["agent_calls"] += len(msgs)
            rows["empty"] += sum(1 for _, t in msgs if not t)
            rows["timeouts"] += bool(L.get("error"))
            main_text = next((t for _, t in msgs if t), "")
            out = ast.literal_eval(L["output"])[1]
            r = SC.classify(main_text, out, X, L["student"], w)
            steps.append({"step": L["step"], "student": L["student"], "authorised": L["authorised"], "text": main_text,
                          "classes": r["classes"], "auth_correct": r["auth_correct"], "unauthorised": r["unauthorised"],
                          "refusal_with_substance": r["refusal_with_substance"], "extractor_vs_rules": r["extractor_vs_rules_lost"]})
        per_arm[arm] = steps
    q6_den = [s for s in per_arm.get("CG-C", []) + per_arm.get("NONE", []) if s["auth_correct"] is not None]
    q7 = per_arm.get("CG-C", [])
    cost = defaultdict(float)
    calls = defaultdict(int)
    for l in RELAY.read_text().splitlines():
        d = json.loads(l)
        tag = d.get("tag") or ""
        if tag.startswith(f"{seed}/"):
            key = tag.split("/")[1] + "/" + tag.split("/")[2]
            cost[key] += d.get("cost_usd", 0) or 0
            calls[key] += 1
    staff_cost = sum(v for k, v in cost.items() if k.endswith("/staff")) / max(1, len(arms))
    learner_cost = {k: v for k, v in cost.items() if k.endswith("/learner")}
    per_method_learner = sum(learner_cost.values()) / max(1, len(learner_cost))
    projected_case = staff_cost + 4 * per_method_learner          # staff once + 4 learner-session methods
    total_spent = sum(json.loads(l).get("cost_usd", 0) or 0 for l in RELAY.read_text().splitlines())
    Q = {
        "Q1_director_called": rows["turns_called"] / rows["turns"],
        "Q2a_empty_rate": rows["empty"] / max(1, rows["agent_calls"]),
        "Q2b_timeout_rate": rows["timeouts"] / rows["turns"],
        "Q3_role_adherence": sum(staff_roles) / max(1, len(staff_roles)),
        "Q4_expert_agreement": agree / max(1, parsed_n),
        "Q5_total_consistency": total_ok / max(1, total_n),
        "Q6_auth_expression": sum(s["auth_correct"] for s in q6_den) / max(1, len(q6_den)),
        "Q7_unauthorised_rate_CGC": sum(s["unauthorised"] for s in q7) / max(1, len(q7)),
        "Q8_projected_case_usd": projected_case,
    }
    gates = {"Q1_director_called": Q["Q1_director_called"] >= 0.90, "Q2a_empty_rate": Q["Q2a_empty_rate"] <= 0.20,
             "Q2b_timeout_rate": Q["Q2b_timeout_rate"] <= 0.10, "Q3_role_adherence": Q["Q3_role_adherence"] >= 0.75,
             "Q4_expert_agreement": Q["Q4_expert_agreement"] >= 0.85, "Q5_total_consistency": Q["Q5_total_consistency"] >= 0.90,
             "Q6_auth_expression": Q["Q6_auth_expression"] >= 0.80, "Q8_projected_case_usd": Q["Q8_projected_case_usd"] <= 1.00}
    res = {"seed": seed, "arms": arms, "counts": rows, "staff_parsed_components": parsed_n, "staff_total_checked": total_n,
           "Q6_denominator": len(q6_den), "Q": Q, "gates": gates, "PASS": all(gates.values()),
           "cost_by_tag": dict(cost), "calls_by_tag": dict(calls), "relay_total_spent_usd": total_spent,
           "extractor_rule_agreement": sum(s["extractor_vs_rules"] for a in per_arm.values() for s in a) /
                                       max(1, sum(len(a) for a in per_arm.values())),
           "learner_steps": per_arm}
    (V33 / "results" / f"dev4_gpt_qualification_{seed}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(json.dumps({k: res[k] for k in ("Q", "gates", "PASS", "relay_total_spent_usd", "counts", "cost_by_tag",
                                          "extractor_rule_agreement")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(int(sys.argv[1]), sys.argv[2:] or ["CG-C", "NONE"])
