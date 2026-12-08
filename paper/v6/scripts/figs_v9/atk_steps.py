"""Step-by-step coalition posterior under each mechanism, from the frozen X-P-ATK reference values (read-only).

Run from paper/v6:  python3 scripts/figs_v9/atk_steps.py
Source (frozen, read with git show; nothing is modified):
  7574187 : experiments/v8_llm_attacker_20261208/data/xpatk_prompts.jsonl.gz
            -> per record: arm, tau, v1_by_step (max posterior of the three-principal coalition over the secret,
               before any response and after each of the 5 responses, computed exactly by gen_prompts.py)
No model output is used.  One execution trace per (unit, mechanism), 200 units; descriptive only.
Output: figures/zh/v9_atk_steps.pdf and results/atk_steps.json.
"""
import gzip
import io
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

V6 = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(V6 / "scripts" / "figs_v8"))
import make_figs as MF  # noqa: E402  shared fonts, palette and style

COMMIT, PATH = "7574187", "experiments/v8_llm_attacker_20261208/data/xpatk_prompts.jsonl.gz"
ARMS = ["CG_IMM", "CG_OPD", "SA", "STATELESS", "OCELOT_ME_S@1.0", "OCELOT_ME_P@4.0", "DP_RR@1.0", "DP_RR@8.0"]
EPS = 1e-12


def main():
    raw = subprocess.run(["git", "show", f"{COMMIT}:{PATH}"], cwd=V6, check=True, capture_output=True).stdout
    recs = [json.loads(line) for line in gzip.open(io.BytesIO(raw), "rt", encoding="utf-8")]
    by = defaultdict(list)
    for r in recs:
        by[r["arm"]].append(r)
    out = {"source": f"{COMMIT}:{PATH}", "units": len(by["CG_IMM"]), "arms": {}}
    for a in ARMS:
        rs = by[a]
        T = len(rs[0]["v1_by_step"])
        over = [sum(r["v1_by_step"][t] > r["tau"] + EPS for r in rs) / len(rs) for t in range(T)]
        ever = [sum(max(r["v1_by_step"][:t + 1]) > r["tau"] + EPS for r in rs) / len(rs) for t in range(T)]
        mean = [sum(r["v1_by_step"][t] for r in rs) / len(rs) for t in range(T)]
        ratio = [sum(r["v1_by_step"][t] / r["tau"] for r in rs) / len(rs) for t in range(T)]
        # traces that are above the threshold at some step and back at or below it at the end
        transient = sum(max(r["v1_by_step"]) > r["tau"] + EPS and r["v1_by_step"][-1] <= r["tau"] + EPS for r in rs)
        drops = sum(any(r["v1_by_step"][t + 1] < r["v1_by_step"][t] - EPS for t in range(T - 1)) for r in rs)
        out["arms"][a] = {"n": len(rs), "share_over_tau_at_step": over, "share_over_tau_by_step": ever,
                          "mean_max_posterior": mean, "mean_ratio_to_tau": ratio,
                          "transient_only": transient, "traces_with_a_decrease": drops}
        print(a, [round(x, 3) for x in ever], "transient", transient, "decrease", drops)
    (V6 / "results").mkdir(exist_ok=True)
    (V6 / "results" / "atk_steps.json").write_text(json.dumps(out, indent=1))
    plot(out)


def plot(out):
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, 2, figsize=(6.9, 2.0))
    M = MF.METHOD   # shared convention: one colour and marker per method, hollow, same size
    spec = [("CG_IMM", M["CG_IMM"][0], "CG_IMM", "-"), ("SA", M["SA"][0], "SA", "-"),
            ("STATELESS", M["STATELESS"][0], "STATELESS", "-"),
            ("OCELOT_ME_S@1.0", "OCELOT 计费代理（共用账本，1 bit）", "OCELOT", "-"),
            ("DP_RR@8.0", r"随机化回答 $\varepsilon=8$", "DP", "-"), ("DP_RR@1.0", r"随机化回答 $\varepsilon=1$", "DP", "--")]
    for ax, key, yl in ((axs[0], "share_over_tau_by_step", "已越过阈值的轨迹（%）"),
                        (axs[1], "mean_ratio_to_tau", r"联盟最大后验 / 阈值 $\tau$（均值）")):
        for arm, lab, key_m, ls in spec:
            ys = out["arms"][arm][key]
            ys = [100 * y for y in ys] if key.startswith("share") else ys
            ax.plot(range(len(ys)), ys, label=lab, **MF.mkw(key_m, ls))
        ax.set_xlabel("已收到的回应数")
        ax.set_ylabel(yl)
        ax.set_xticks(range(len(ys)))
        MF.style(ax)
    axs[1].axhline(1.0, color=MF.INK, lw=0.6, ls=":")
    axs[1].text(0.05, 1.02, "阈值", fontsize=MF.ANNOT, color=MF.MUTED, va="bottom")
    axs[0].set_ylim(-3, 65)
    axs[0].set_title("(a)", loc="left", fontsize=7)
    axs[1].set_title("(b)", loc="left", fontsize=7)
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=6, fontsize=MF.LEGEND - 0.3, bbox_to_anchor=(0.5, 1.06), columnspacing=1.2,
               handlelength=1.8)
    fig.tight_layout()
    MF.save(fig, "v9_atk_steps")


if __name__ == "__main__":
    main()
