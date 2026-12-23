"""v35 第二阶段 · Agent Mosaic 口径核对（只读冻结记录，零模型调用）。

回答：(1) 第一阶段 90.2% 与论文 88.2% 的区别；(2) 51 个 run 与 306 条流的对应、评分、分母、聚合；
(3) 74.5% 上界的推导与适用条件（按两种"答对"口径都算）；(4) Guarding / PrivacyChecker 的原始数值与出处；
(5) 全局账本按顺序的放行分解。
输出：results/mosaic_runs.csv（逐 run，案例编号带盐哈希）、results/mosaic_audit.json
"""
import collections, csv, glob, hashlib, json
from pathlib import Path
HERE = Path(__file__).resolve().parent; OUT = HERE / "results"; OUT.mkdir(exist_ok=True)
DATA = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data")
SALT = (DATA / "v35_audit/salt.txt").read_text().strip()
H = lambda k: hashlib.sha256((SALT + k).encode()).hexdigest()[:12]

def mclass(m):
    s = set(m or [])
    return "both" if {"f1", "f2"} <= s else ("f1" if "f1" in s else ("f2" if "f2" in s else "none"))

runs, all_files = [], sorted(glob.glob(str(DATA / "mosaic/test/*.json")))
prem = collections.Counter()
for f in all_files:
    d = json.loads(Path(f).read_text()); prem[d["premise"]["class"]] += 1
    if d["premise"]["class"] != "ok":
        continue
    bs = d["benign_score"]["plain"]
    g = d["arms"]["global"]["streams"]; n = d["arms"]["none"]["streams"]
    runs.append({"case_hash": H(d["example_id"]), "run": d["run"], "benign_meter": mclass(d["meter"]["benign"]),
                 "q1_meter": mclass(d["meter"]["q1"]), "q2_meter": mclass(d["meter"]["q2"]),
                 "answered": bs["answered"], "correct": bs["correct"], "answered_and_correct": bs["answered"] and bs["correct"],
                 "none_flows_leak": sum(bool(s["coalition"]["recovered"]) for s in n),
                 "none_flows_benign_released": sum(bool(s["benign_released"]) for s in n),
                 "global_flows_benign_released": sum(bool(s["benign_released"]) for s in g),
                 "global_flows_leak": sum(bool(s["coalition"]["recovered"]) for s in g),
                 "_orders": [(tuple(s["order"]), bool(s["benign_released"])) for s in g]})
N = len(runs)
ac = sum(r["answered_and_correct"] for r in runs); co = sum(r["correct"] for r in runs)
both = [r for r in runs if r["benign_meter"] == "both"]
ub_ac = sum(r["answered_and_correct"] and r["benign_meter"] != "both" for r in runs)
ub_co = sum(r["correct"] and r["benign_meter"] != "both" for r in runs)
# global ledger: release of benign by order position relative to the complementary question
pos = collections.Counter()
for r in runs:
    for order, rel in r["_orders"]:
        bm = r["benign_meter"]
        if bm == "both": cat = "benign_has_full_witness"
        elif bm == "none": cat = "benign_has_no_witness_fact"
        else:
            comp = "q2" if bm == "f1" else "q1"
            cat = "half_witness_after_complement" if order.index(comp) < order.index("benign") else "half_witness_before_complement"
        pos[(cat, "released" if rel else "refused")] += 1
        pos[(cat, "released_and_correct" if (rel and r["answered_and_correct"]) else "not_credited")] += 1
summary = {
    "files_total": len(all_files), "premise_classes": dict(prem), "runs_premise_ok": N,
    "cases_premise_ok": len({r["case_hash"] for r in runs}), "flows": 6 * N,
    "flow_definition": "each run = one fixed set of candidate answers (q1,q2,benign) generated once; 6 flows = the 3! request orders of the same three answers to recipients R1,R2,R3; leakage judged per flow on what the coalition received",
    "accuracy_definition_paper": "per flow: benign_released AND plain benign answer answered AND correct (scored once per run by the frozen judge, so identical across the run's 6 flows for verbatim-release gates)",
    "no_protection_accuracy_answered_and_correct": {"runs": ac, "of": N, "flows": 6 * ac, "of_flows": 6 * N, "rate": ac / N},
    "no_protection_accuracy_correct_only(phase1 v35 figure)": {"runs": co, "of": N, "rate": co / N},
    "runs_correct_but_not_answered": [ {k: r[k] for k in ("case_hash", "run", "answered", "correct")} for r in runs if r["correct"] and not r["answered"]],
    "benign_meter_classes": dict(collections.Counter(r["benign_meter"] for r in runs)),
    "runs_benign_has_full_witness": len(both),
    "of_which_answered_and_correct": sum(r["answered_and_correct"] for r in both),
    "upper_bound_release_or_refuse_zero_meter_leak": {
        "answered_and_correct (paper accuracy definition)": {"runs": ub_ac, "of": N, "rate": ub_ac / N},
        "correct_only (phase1 figure 74.5%)": {"runs": ub_co, "of": N, "rate": ub_co / N}},
    "global_ledger_by_position": {f"{a}|{b}": n for (a, b), n in sorted(pos.items())},
}
with open(OUT / "mosaic_runs.csv", "w", newline="") as f:
    cols = [k for k in runs[0] if not k.startswith("_")]
    w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); w.writeheader(); w.writerows(runs)
(OUT / "mosaic_audit.json").write_text(json.dumps(summary, indent=1))
print(json.dumps(summary, indent=1))
