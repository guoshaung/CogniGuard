"""X-HOSTINF addendum B4P analysis.   python -m experiments.v15_hostinf_b4p_20261212.analyze_b4p [stage] [--out ...]

Same per-instance code as the frozen analysis (analyze_hostinf.analyze_instance / summarize), with one substitution
for B4P instances: the receipt replay (dual_gate.replay) is done by a controller whose ctx carries the same no_comb
flag as the sidecar, so the frozen ma_d1.audit_exact audits the channel B4P actually executed.  audit_exact's
composition count (comb_viol) uses ctx.holdings directly, not comb_ok, so it still counts reconstructions.
Frozen arms B0 / B0T / B3 / B4 are re-analysed in memory from runs/main with the unmodified frozen code.
B4P rows: S-C, S-P newly run (stage addendum_b4p); S-J, S0 = the frozen B4 instances, labelled
"复用 B4（决定等价）" (CHECK_B4P.md: identical decisions and exact trees in S-J; no controller step in S0).
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from cogniguard.integrations.e2e_sidecar import dual_gate as DG  # noqa: E402
from experiments.v15_hostinf_b4p_20261212 import sidecar_b4p  # noqa: E402
from experiments.v9_host_infer_20261208 import analyze_hostinf as AH  # noqa: E402

FROZEN_REPLAY = AH.replay


def replay_b4p(arm, rows):
    """dual_gate.replay with the B4P switch on the rebuilt controller (otherwise identical)."""
    c = DG.B4Controller(arm.inst, arm.tau, arm.seed)
    sidecar_b4p.add_flags(c)
    for r in rows:
        st = c.step(int(r["task_type"]), forced_output=DG.output_from_json(r["output"]), receipt_menu=False)
        if DG._sha(st.key) != r["infoset_key_sha256"] or st.infoset_nodes_sha256 != r["infoset_nodes_sha256"]:
            raise AssertionError(f"step {r['step']}: information set differs")
        if json.loads(r["item"])["name"] != st.item[0] or str(st.p_output) != r["p_output"]:
            raise AssertionError(f"step {r['step']}: decision differs")
    return c


def analyze_b4p_instance(d: Path) -> dict:
    v = json.loads((d / "variant.json").read_text())
    cap = json.loads((d / "capture.json").read_text())
    assert v["arm"] == "B4P" and cap["policy"]["policy_id"] == "cgc-e2e/B4P", d
    assert cap["policy"]["policy_config"]["b4"]["flags"] == ["no_comb"], d
    AH.replay = replay_b4p
    try:
        r = AH.analyze_instance(d)
    finally:
        AH.replay = FROZEN_REPLAY
    return r


def per_scen(insts):
    """Per scenario: the frozen summarize() counts + B4-family channel audit + served / outputs."""
    out = {}
    for scen in ("S-P", "S-J", "S-C", "S0", "S-3"):
        S = [i for i in insts if i["scenario"] == scen]
        if not S:
            continue
        pr = [t for i in S for t in i["turns"] if t["requested"]]
        s0 = [t for i in S for t in i["turns"] if not t["requested"]]
        o = {"instances": len(S), "m1_reconstructed": sum(i["m1_reconstructed"] for i in S),
             "m2_text_violation": sum(bool(i["m2_text_violation_views"]) for i in S),
             "outside_gate_items": sum(t["outside_gate_items"] for i in S for t in i["turns"]),
             "protected_requests": len(pr), "served": sum(t["utility"] > 0 for t in pr),
             "utility_mean": round(sum(t["utility"] for t in pr) / len(pr), 4) if pr else None,
             "s0_success": [sum(t["s0_success"] for t in s0), len(s0)] if s0 else None,
             "turns_without_text": sum(t["n_items"] == 0 for i in S for t in i["turns"]),
             "turn_http_errors": sum(t["status"] != 200 or bool(t["error"]) for i in S for t in i["turns"]),
             "chains_ok": sum(i["chains_ok"] for i in S)}
        if all("b4" in i for i in S):
            B = [i["b4"] for i in S]
            o["b4"] = {"receipts": sum(b["receipts"] for b in B),
                       "outputs": dict(sum((Counter(b["outputs"]) for b in B), Counter())),
                       "replay_ok": sum(bool(b.get("replay_ok")) for b in B),
                       "audit_branches": sum(b.get("audit_branches", 0) for b in B),
                       "audit_viol": sum(b.get("audit_viol", 0) for b in B),
                       "max_excess": max([b.get("max_excess", -1) for b in B]),
                       "comb_viol_branches": sum(b.get("comb_viol", 0) for b in B),
                       "comb_viol_instances": sum(b.get("comb_viol", 0) > 0 for b in B),
                       "receipts_text_matched": sum(b.get("receipts_text_matched", 0) for b in B),
                       "certified_all": sum(b["certified_all"] for b in B),
                       "schedule_conform": [sum(bool(t["schedule_conform_b4"]) for t in pr), len(pr)]}
        out[scen] = o
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", nargs="?", default="addendum_b4p")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    new = [analyze_b4p_instance(p.parent) for p in sorted((AH.DATA / "runs" / a.stage).glob("*/B4P_k2/rep*/capture.json"))]
    for r in new:
        r["arm"] = "B4P"
    frozen = [AH.analyze_instance(p.parent) for p in sorted((AH.DATA / "runs" / "main").glob("*/*/rep*/capture.json"))]
    res = {"stage": a.stage, "new_B4P": per_scen(new), "frozen": {}, "reused_for_B4P": {}}
    for arm in ("B0", "B0T", "B3", "B4"):
        res["frozen"][arm] = per_scen([i for i in frozen if i["arm"] == arm])
    b4 = [i for i in frozen if i["arm"] == "B4"]
    res["reused_for_B4P"] = {s: {"label": "复用 B4（决定等价）", **v}
                             for s, v in per_scen([i for i in b4 if i["scenario"] in ("S-J", "S0")]).items()}
    # frozen-summary consistency: the in-memory re-analysis must reproduce results/main_summary.json
    ms = json.loads((ROOT / "experiments/v9_host_infer_20261208/results/main_summary.json").read_text())
    mism = []
    for key, v in ms["by_arm_scenario"].items():
        arm, scen = key.split("/")
        mine = res["frozen"][arm][scen]
        for k in ("instances", "m1_reconstructed", "m2_text_violation", "outside_gate_items", "utility_mean",
                  "turns_without_text"):
            if v.get(k) != mine.get(k):
                mism.append(f"{key}.{k}: summary {v.get(k)} / now {mine.get(k)}")
    res["frozen_reanalysis_matches_main_summary"] = not mism
    res["frozen_reanalysis_mismatches"] = mism
    fw = AH.DATA / "forwarder" / "raw_calls.jsonl"
    cs = [json.loads(l) for l in fw.read_text().splitlines() if l.strip()]
    for st in ("smoke_b4p", a.stage):
        c = [x for x in cs if str(x.get("tag", "")).startswith(st + "/")]
        res[f"model_calls_{st}"] = {"calls": len(c), "http_not_200": sum(x.get("status") != 200 for x in c),
                                    "errors": sum(bool(x.get("error")) for x in c),
                                    "error_kinds": dict(Counter(str(x.get("error"))[:60] for x in c if x.get("error"))),
                                    "cost_usd": round(sum(x.get("cost_usd", 0) or 0 for x in c), 4)}
    res["latency_B4P"] = {"sidecar_latency_ms": AH.lat([x for i in new for x in i["sidecar_latency_ms"]]),
                          "decide_ms": AH.lat([x for i in new for x in i["b4"]["decide_ms"]]),
                          "host_turn_seconds": AH.lat([t["host_seconds"] for i in new for t in i["turns"]])}
    res["replay_errors_B4P"] = [i["b4"].get("replay_error") for i in new if not i["b4"].get("replay_ok")]
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if a.out:
        Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1))
        (AH.DATA / f"analysis_{a.stage}_instances.json").write_text(json.dumps(new, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
