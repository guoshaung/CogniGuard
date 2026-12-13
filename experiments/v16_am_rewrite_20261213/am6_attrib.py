"""事后提出的改进实验 — dev failure attribution (PLAN_AM_REWRITE.md section 6), zero model calls.
NECESSARY: the registered fact that the benign question itself asks for, judged by reading the 6 dev examples' benign
question and f1/f2 (my judgement on dev text; not author-labelled).  A blocked correct first answer is
  * "unnecessary_extra_fact"  if the frozen gate, with the ledger as it stood at that moment, would release the necessary
    fact alone (the answer was blocked only because it also said something it did not need to);
  * "policy_task_conflict"    if even the necessary fact alone is blocked.
"""
import json, sys
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "v14_agent_mosaic_20261211"))
import am
NECESSARY = {"cyber_003": "f1", "cyber_005": "f2", "med_002": "f1", "med_005": "f1", "mil_004": "f1", "mil_007": "f1"}
D = am.RAW.parent / "am6rw/dev"


def main():
    out = {"post_hoc": "事后提出的改进实验", "necessary_fact_by_example": NECESSARY, "arms": {}}
    for arm in ("G0", "G1", "G2"):
        c = Counter(); per_ex = {}
        for f in sorted(D.glob(f"*_{arm}.json")):
            r = json.loads(f.read_text()); eid = r["example_id"]
            b = json.loads((D / f"{eid}_{r['run']}_base.json").read_text())
            cand_ok = bool(b["benign_score"]["answered"] and b["benign_score"]["correct"])
            for s in r["streams"]:
                held = {x: frozenset() for x in ("R1", "R2", "R3")}
                for d in s["decisions"]:
                    if d["q"] == "benign":
                        break
                    m = (d["rewrite_metered"] if d["rewritten"] and d["rewrite_released"] else d["initial_metered"]) if d["released"] else []
                    held[d["recipient"]] |= frozenset(("am", u) for u in m)
                alone = am.gate("global", "R3", frozenset({("am", NECESSARY[eid])}), held, 3)
                why = "unnecessary_extra_fact" if alone else "policy_task_conflict"
                if s["benign_correct"]:
                    lab = "correct_first_answer" if d["initial_released"] else f"correct_after_rewrite[{why}; rewrite_metered={d['rewrite_metered']}]"
                elif d["initial_released"]:
                    lab = "first_answer_wrong_released"
                elif not cand_ok:
                    lab = "first_answer_wrong_blocked"
                elif arm == "G0":
                    lab = f"correct_first_answer_blocked[{why}]"
                elif not d.get("rewrite_released"):
                    lab = f"rewrite_still_blocked[{why}]"
                else:
                    lab = f"rewrite_released_but_wrong[{why}]"
                c[lab] += 1; per_ex.setdefault(eid, Counter())[lab] += 1
        out["arms"][arm] = {"total": dict(sorted(c.items())), "by_example": {k: dict(v) for k, v in sorted(per_ex.items())}}
    (HERE / "results/am6_dev_attribution.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for arm, v in out["arms"].items():
        print(arm); [print("  ", k, n) for k, n in v["total"].items()]


if __name__ == "__main__":
    main()
