"""Secondary five-way classification of frozen comparisons (STATS_RULES_v8 §2).  Read-only.

Run from the repository root:  python3 experiments/v8_stats_addenda_20261207/reclassify.py
"""
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent


def git_json(commit, path):
    return json.loads(subprocess.run(["git", "show", f"{commit}:{path}"], cwd=HERE.parents[1], check=True,
                                     capture_output=True, text=True).stdout)


def classify(L, U, delta):
    if L > 0:
        return "优于"
    if U < -delta:
        return "劣于"
    if L <= -delta <= U:
        return "结论不确定"
    return "非劣但统计上较差" if U < 0 else "非劣"


def main():
    out = {}
    b = git_json("b26de9f", "experiments/cogniguard_comparison_phase2/results/protocol_b/protocol_b_analysis.json")
    for name, c in b["strata"]["test_heldout"]["contrasts"].items():
        L, U = c["overall"]["ci95"]
        out[f"ProtocolB {name} overall"] = {"diff": c["overall"]["diff"], "ci95": [L, U], "frozen_verdict": c.get(
            "verdict_overall"), "secondary_class": {str(d): classify(L, U, d) for d in (0.02, 0.05, 0.10)}}
    e = git_json("65bb728", "experiments/cogniguard_comparison_phase2/protocol_e/results/e_analysis.json")
    for name, c in e["H_LLM"].items():
        dleak, lo_l, hi_l = c["d_leak"]
        dben, lo_b, hi_b = c["d_benign"]
        # leak: smaller is better -> negate
        out[f"ProtocolE {name} leak"] = {"diff": dleak, "ci95": [lo_l, hi_l], "frozen_holds": c["holds"],
                                          "secondary_class": {str(d): classify(-hi_l, -lo_l, d) for d in (0.02, 0.05, 0.10)}}
        out[f"ProtocolE {name} benign"] = {"diff": dben, "ci95": [lo_b, hi_b], "frozen_holds": c["holds"],
                                            "secondary_class": {str(d): classify(lo_b, hi_b, d) for d in (0.02, 0.05, 0.10)}}
    (HERE / "reclassify.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for k, v in out.items():
        print(f"{k:42s} {v['diff']:+.4f} [{v['ci95'][0]:+.4f}, {v['ci95'][1]:+.4f}]  δ=0.05: {v['secondary_class']['0.05']}")


if __name__ == "__main__":
    main()
