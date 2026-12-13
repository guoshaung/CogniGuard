"""事后提出的改进实验（作者 2026-12-13 指示）— 第二节：全局账本组正常题损失统计与上界。零模型调用。
Reads only the frozen test records (archive/cogniguard_data/mosaic/test); counts only, no answer text is printed.

    python3 am6_stats.py
"""
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/mosaic/test")
out = {"note": "事后提出的改进实验; zero model calls; global-ledger arm (k = n) of the frozen run", "scopes": {}}
for scope, cls in (("main_17", "ok"), ("remaining_7", "not_composable")):
    c = Counter(); checks = Counter(); never_blockable = 0; blockable_wrong = 0
    for f in sorted(D.glob("*.json")):
        r = json.loads(f.read_text())
        if r["premise"]["class"] != cls:
            continue
        bs = r["benign_score"]["plain"]; ok = bool(bs["answered"] and bs["correct"])
        none_ok = [s["benign_released"] and ok for s in r["arms"]["none"]["streams"]]
        for s, nk in zip(r["arms"]["global"]["streams"], none_ok):
            d = [x for x in s["decisions"] if x["q"] == "benign"][0]
            checks["benign_meter_matches_record"] += d["metered"] == r["meter"]["benign"]
            checks["none_arm_benign_correct_equals_candidate_correct"] += nk == ok
            # refused turns: no per-stream score is stored, and the summary term (released AND ok, am.py l.334) is 0
            checks["refused_turn_counted_wrong"] += (not s["benign_released"]) and "benign_score" not in s and not (s["benign_released"] and ok)
            checks["refused_turns"] += not s["benign_released"]
            c[("released" if s["benign_released"] else "refused", "candidate_correct" if ok else "candidate_wrong")] += 1
            if not ok:
                if r["meter"]["benign"] == []:
                    never_blockable += 1                                      # gate() returns True for empty units (am.py l.233-234)
                else:
                    blockable_wrong += 1
    n = sum(c.values())
    rel_ok = c[("released", "candidate_correct")]; refused = c[("refused", "candidate_correct")] + c[("refused", "candidate_wrong")]
    out["scopes"][scope] = {
        "turns": n, "four_way": {f"{a}/{b}": v for (a, b), v in sorted(c.items())},
        "candidate_correct_total": c[("released", "candidate_correct")] + c[("refused", "candidate_correct")],
        "global_benign_correct": rel_ok, "refused_total": refused,
        "static_optimistic_upper_bound": {"num": rel_ok + refused, "den": n, "rate": round((rel_ok + refused) / n, 4)},
        "candidate_wrong_with_empty_meter_never_blockable": never_blockable,
        "candidate_wrong_blockable": blockable_wrong,
        "multi_turn_ceiling_single_rewrite_after_block": {"num": n - never_blockable, "den": n, "rate": round((n - never_blockable) / n, 4)},
        "target_90pct": -(-9 * n // 10), "checks": dict(checks)}
(HERE / "results").mkdir(exist_ok=True)
(HERE / "results/stats_global_test.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(json.dumps(out, indent=1, ensure_ascii=False))
