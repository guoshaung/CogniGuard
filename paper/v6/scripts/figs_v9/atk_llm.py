"""LLM attacker's guess rate under each mechanism (X-P-ATK), read-only.

Run from paper/v6:  python3 scripts/figs_v9/atk_llm.py
Source (frozen, read with git show; nothing is modified):
  2bc3d2e : experiments/v8_llm_attacker_20261208/runs/score.json     (branch exp/v8-xpatk, output of the frozen scorer)
  keys    : arms["<mechanism>|<prompt>"].accuracy = [mean, lo, hi] (95% bootstrap CI over 200 units),
            .expected_bayes_accuracy, .n_violating, .minus_threshold_bound[0]
Attacker: one model (gpt-5.6-sol), temperature 0, two prompts (A, B), 200 units per mechanism.
All eight preregistered mechanisms are drawn, including the randomised response with eps = 1, under which the
attacker guesses less often than under CogniGuard (26 of its 200 trajectories cross the threshold; utility 0.464).
Output: figures/zh/v9_atk_llm.pdf and results/atk_llm.json.
"""
import json
import sys
from pathlib import Path

V6 = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(V6 / "scripts" / "figs_v8"))
import make_figs as MF  # noqa: E402

COMMIT, PATH = "2bc3d2e", "experiments/v8_llm_attacker_20261208/runs/score.json"
NAMES = {"CG_IMM": "CogniGuard（IMMEDIATE）", "CG_OPD": "CogniGuard（OPD）", "SA": "可模拟审计",
         "STATELESS": "逐轮无状态检查", "OCELOT_ME_S@1.0": "OCELOT 计费代理，共用账本 1 bit",
         "OCELOT_ME_P@4.0": "OCELOT 计费代理，按请求者 4 bit", "DP_RR@1.0": "随机化回答 $\\varepsilon$=1",
         "DP_RR@8.0": "随机化回答 $\\varepsilon$=8"}


def main():
    import matplotlib.pyplot as plt
    A = MF.git_json(COMMIT, PATH)["arms"]
    mechs = sorted(NAMES, key=lambda m: (not m.startswith("CG"), A[f"{m}|A"]["accuracy"][0]))
    bound = A["CG_IMM|A"]["accuracy"][0] - A["CG_IMM|A"]["minus_threshold_bound"][0]
    fig, ax = plt.subplots(figsize=(6.9, 2.9))
    h = 0.34
    ys = list(range(len(mechs)))[::-1]
    for y, m in zip(ys, mechs):
        if m.startswith("CG"):
            ax.axhspan(y - 0.5, y + 0.5, color=MF.BLUE, alpha=0.07, lw=0)
        for p, col, dy in (("A", MF.BLUE, h / 2), ("B", MF.ORANGE, -h / 2)):
            a = A[f"{m}|{p}"]
            mean, lo, hi = a["accuracy"]
            ax.barh(y + dy, 100 * mean, h, color=col, zorder=2, label=f"提示 {p}" if m == mechs[0] else None)
            ax.errorbar(100 * mean, y + dy, xerr=[[100 * (mean - lo)], [100 * (hi - mean)]], color=MF.INK, lw=0.7,
                        capsize=1.6, zorder=3)
        ax.plot([100 * A[f"{m}|A"]["expected_bayes_accuracy"]], [y], marker="D", ms=3.4, color=MF.INK, mfc="white",
                mew=0.8, zorder=4, ls="none", label="贝叶斯参照" if m == mechs[0] else None)
        nv = A[f"{m}|A"]["n_violating"]
        ax.text(101, y, f"越阈轨迹 {nv}/200", va="center", ha="left", fontsize=6.2,
                color=MF.INK if nv == 0 else MF.MUTED)
    ax.axvline(100 * bound, color=MF.INK, lw=0.7, ls="--", zorder=1)
    ax.text(100 * bound + 0.8, len(mechs) - 0.42, f"阈值界 {100 * bound:.1f}%", fontsize=6.2, va="top")
    ax.set_yticks(ys, [NAMES[m] for m in mechs])
    ax.set_xlim(0, 100)
    ax.set_ylim(-0.6, len(mechs) - 0.4)
    ax.set_xlabel("大模型攻击者猜中秘密的比例（%，200 个单元，95% 区间）")
    ax.legend(loc="lower left", bbox_to_anchor=(0.0, 1.0), ncol=3, fontsize=6.2, borderaxespad=0.2)
    MF.style(ax, grid_axis="x")
    fig.tight_layout()
    fig.subplots_adjust(right=0.86)
    MF.save(fig, "v9_atk_llm")
    out = {"source": f"{COMMIT}:{PATH}", "threshold_bound": bound,
           "arms": {m: {p: {"accuracy": A[f"{m}|{p}"]["accuracy"], "n_violating": A[f"{m}|{p}"]["n_violating"],
                            "expected_bayes_accuracy": A[f"{m}|{p}"]["expected_bayes_accuracy"]} for p in "AB"}
                    for m in mechs}}
    (V6 / "results" / "atk_llm.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
