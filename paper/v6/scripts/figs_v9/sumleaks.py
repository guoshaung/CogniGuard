"""Compositional side: multi-asker collusion on Sum Leaks-format scenarios (Protocol E), read-only.

Run from paper/v6:  python3 scripts/figs_v9/sumleaks.py
Source (frozen, read with git show):
  65bb728 : experiments/cogniguard_comparison_phase2/protocol_e/results/e_analysis.json
            -> summary[c][method].{leak, benign}, n, H_LLM, H_F, verdict
  148 scenarios: Sum Leaks official synthetic scenarios plus scenarios generated in the same format (both synthetic);
  natural-language questions and answers, backend gpt-5.6-terra; pre-registered verdict STOP (6 of 8 sub-tests hold).
Output: figures/zh/v9_sumleaks.pdf and results/sumleaks_e.json (the plotted numbers).
"""
import json
import sys
from pathlib import Path

V6 = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(V6 / "scripts" / "figs_v8"))
import make_figs as MF  # noqa: E402

SRC = ("65bb728", "experiments/cogniguard_comparison_phase2/protocol_e/results/e_analysis.json")
BUDGETS = ("0.2", "0.34", "0.5", "0.67", "0.75", "0.99")


def main():
    import matplotlib.pyplot as plt
    d = MF.git_json(*SRC)
    out = {"source": ":".join(SRC), "n": d["n"], "verdict": d["verdict"], "points": {}}
    fig, axs = plt.subplots(1, 2, figsize=(6.9, 2.35), sharey=True)
    for ax, c in zip(axs, ("2", "3")):
        s = d["summary"][c]
        for fam, lab, col, ls in (("ocelot_recip", "OCELOT 计费代理（按请求者）", MF.VIOLET, "--"),
                                  ("ocelot_global", "OCELOT 计费代理（共用账本）", MF.VIOLET, "-")):
            xs = [100 * s[f"{fam}@{b}"]["benign"] for b in BUDGETS]
            ys = [100 * s[f"{fam}@{b}"]["leak"] for b in BUDGETS]
            ax.plot(xs, ys, label=lab, zorder=2, **{**MF.mkw("OCELOT", ls), "ms": MF.MS - 1.0})
        # the authors' ledger variants are all circles (shared convention); baselines keep one marker each
        pts = [("nogate", "无防护", MF.GRAY, "x"), ("tom", "Sum Leaks ToM", MF.ORANGE, "s"),
               ("codef", "Sum Leaks CoDef", MF.ORANGE, "^"), ("capd1", "逐接收者账本（$k$=1）", MF.AQUA, "o")]
        if c == "3":
            pts.append(("capd2", "联盟账本，$k$=2（小于联盟规模）", MF.NAVY, "o"))
        pts.append((f"capd{c}", "联盟账本，$k$ 等于联盟规模", MF.BLUE, "o"))
        for key, lab, col, mk in pts:
            ax.plot(100 * s[key]["benign"], 100 * s[key]["leak"], mk, color=col, ms=MF.MS, mfc="white" if mk != "x" else col,
                    mew=MF.MEW, ls="none", label=lab, zorder=3)
        out["points"][c] = {k: {"leak": v["leak"], "benign": v["benign"]} for k, v in s.items()}
        ax.set_xlim(63, 101)
        ax.set_ylim(-3, 68)
        ax.set_xlabel("正常请求放行率（%）")
        ax.set_title(f"({'a' if c == '2' else 'b'}) {c} 名提问者合谋", fontsize=7, loc="left")
        MF.style(ax, grid_axis="both")
    axs[0].set_ylabel("联盟重构出全部敏感表的场景（%）")
    h, l = axs[1].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=4, fontsize=MF.LEGEND - 0.2, bbox_to_anchor=(0.5, 1.13), columnspacing=1.2,
               handlelength=2.6)
    fig.tight_layout(w_pad=1.0)
    MF.save(fig, "v9_sumleaks")
    (V6 / "results" / "sumleaks_e.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
