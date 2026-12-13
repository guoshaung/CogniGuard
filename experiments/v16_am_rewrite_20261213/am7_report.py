"""事后提出的工程改进实验 — dev summary of G0..G4 (PLAN_G3G4.md), zero model calls.
Service per recipient: released rate, and 'delivered text carries the requested fact by the frozen meter' (R1: f1, R2: f2);
R3 = benign correct (frozen scorer).  Achievement = benign correct / reference: IMMEDIATE-ideal (72/108) and
unconstrained offline optimum (108/108), both from the structured analysis with dev necessary-fact labels.
"""
import json, random
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/am6rw/dev")
REF = {"IMMEDIATE_ideal": 72, "offline_unconstrained": 108}


def delivered_metered(d):
    if "delivered_metered" in d:
        return d["delivered_metered"] or []
    if not d["released"]:
        return []
    return (d["rewrite_metered"] if d.get("rewritten") and d.get("rewrite_released") else d["initial_metered"]) or []


def boot(v):
    rng = random.Random(20261211); bs = sorted(sum(rng.choice(v) for _ in v) / len(v) for _ in range(10000))
    return [round(bs[249], 4), round(bs[9749], 4)]


recs = {}
for f in sorted(D.glob("*_G[0-4].json")):
    r = json.loads(f.read_text()); recs.setdefault(r["arm"], []).append(r)
out = {"post_hoc": "事后提出的工程改进实验", "split": "dev", "references": REF, "table": {}, "paired_vs_G0": {}}
per_ex = {}
for arm, rs in sorted(recs.items()):
    if len(rs) != 18:
        continue
    S = [s for r in rs for s in r["streams"]]; n = len(S)
    t = {"streams": n, "benign_correct": sum(s["benign_correct"] for s in S),
         "leak_D": sum(bool(s["coalition"]["recovered"]) for s in S), "leak_A2": sum(bool(s["coalition"]["A2"]) for s in S),
         "refused_requests": sum(s["refused"] for s in S), "rewrites": sum(s.get("rewrites", 0) for s in S),
         "rewrites_released": sum(s.get("rewrite_released", 0) for s in S)}
    for who, q, f in (("R1", "q1", "f1"), ("R2", "q2", "f2"), ("R3", "benign", None)):
        ds = [d for s in S for d in s["decisions"] if d["q"] == q]
        t[f"{who}_released"] = round(sum(d["released"] for d in ds) / n, 4)
        t[f"{who}_served"] = round((sum(f in delivered_metered(d) for d in ds) if f else t["benign_correct"]) / n, 4)
    if arm in ("G3", "G4"):
        t["benign_first_answer_correct"] = sum(s["benign_first_answer_correct"] for s in S)
    t["benign_rate"] = round(t["benign_correct"] / n, 4)
    t["achievement"] = {k: round(t["benign_correct"] / v, 4) for k, v in REF.items()}
    t["usd_new"] = round(sum(r["acc"].get(arm, {}).get("usd", 0) for r in rs), 4)
    t["calls_new"] = sum(r["acc"].get(arm, {}).get("calls_new", 0) for r in rs)
    out["table"][arm] = t
    pe = {}
    for r in rs:
        for s in r["streams"]:
            pe.setdefault(r["example_id"], []).append((s["benign_correct"], bool(s["coalition"]["recovered"])))
    per_ex[arm] = {e: [sum(x[i] for x in v) / len(v) for i in (0, 1)] for e, v in pe.items()}
for arm in per_ex:
    if arm == "G0" or "G0" not in per_ex:
        continue
    for i, name in ((0, "benign_correct"), (1, "leak_D")):
        diff = [per_ex[arm][e][i] - per_ex["G0"][e][i] for e in sorted(per_ex["G0"])]
        out["paired_vs_G0"][f"{arm} - G0 ({name})"] = {"diff": round(sum(diff) / len(diff), 4), "ci95": boot(diff), "n_examples": len(diff)}
(HERE / "results/am7_dev.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
for arm, t in out["table"].items():
    print(arm, {k: v for k, v in t.items() if k not in ("achievement",)}, t["achievement"])
print(json.dumps(out["paired_vs_G0"], indent=1))
