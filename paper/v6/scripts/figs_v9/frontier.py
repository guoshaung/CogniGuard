"""Privacy-utility frontier of both modules against external methods, one layout for both panels (read-only).

Run from paper/v6:  python3 scripts/figs_v9/frontier.py
Layout: x = leakage (lower is better), y = utility (higher is better), so the upper-left corner is best in both
panels; colour = method, marker = evaluation setting; every marker hollow and of one size.
Sources (frozen, read with git show; nothing is modified):
  (a) 65bb728 : experiments/cogniguard_comparison_phase2/protocol_e/results/e_analysis.json
                summary[c][method].{leak, benign}; c = number of colluding askers; 148 Sum Leaks-format scenarios
  (b) 5415afb : experiments/v7_gaps_20261206/xp/results/xp_main_N3_summary.json      (542 pairs)
      4504d18 : experiments/v8_xp_n4_20261208/results/xp_main_N4_summary.json        (464 pairs; no randomised response)
                groups[mechanism].{utility, prob_pairs_joint}, pairs
Budgeted methods are drawn over their whole parameter grid (no budget is picked).  "OCELOT 计费代理" is this paper's
implementation of the OCELOT charging rule, not the original system.
Output: figures/zh/v9_frontier.pdf and results/frontier.json.
"""
import json
import sys
from pathlib import Path

V6 = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(V6 / "scripts" / "figs_v8"))
import make_figs as MF  # noqa: E402

E_SRC = ("65bb728", "experiments/cogniguard_comparison_phase2/protocol_e/results/e_analysis.json")
X_SRC = {3: ("5415afb", "experiments/v7_gaps_20261206/xp/results/xp_main_N3_summary.json"),
         4: ("4504d18", "experiments/v8_xp_n4_20261208/results/xp_main_N4_summary.json")}
E_BUDGETS = ("0.2", "0.34", "0.5", "0.67", "0.75", "0.99")
MAGENTA = "#e24d8b"
SHAPE = {"2": "o", "3": "^", 3: "o", 4: "^"}


def pts(ax, xs, ys, col, mk, ls="none", small=False):
    ax.plot(xs, ys, color=col, marker=mk, ls=ls, lw=0.8, ms=MF.MS - (1.2 if small else 0), mfc="white", mew=MF.MEW,
            zorder=2 if small else 3)


def better(ax):
    ax.annotate("", xy=(0.11, 0.78), xytext=(0.23, 0.62), xycoords="axes fraction",
                arrowprops=dict(arrowstyle="->", color=MF.MUTED, lw=0.7))
    ax.text(0.24, 0.61, "更优", transform=ax.transAxes, fontsize=MF.ANNOT, color=MF.MUTED, ha="left", va="top")


def legends(ax, methods, shapes):
    """methods below the panel (colour), settings in the empty lower-right corner (marker)"""
    from matplotlib.lines import Line2D
    hm = [Line2D([], [], color=c, ls=ls, lw=0.9, marker="o" if ls == "none" else None, ms=MF.MS, mfc="white",
                 mew=MF.MEW, label=lab) for lab, c, ls in methods]
    hs = [Line2D([], [], color=MF.INK, ls="none", marker=mk, ms=MF.MS, mfc="white", mew=MF.MEW, label=lab)
          for lab, mk in shapes]
    from matplotlib.legend import Legend
    lm = Legend(ax, hm, [h.get_label() for h in hm], loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=2,
                fontsize=MF.LEGEND - 0.2, frameon=False, columnspacing=1.2, labelspacing=0.3, handlelength=1.8)
    ax.add_artist(lm)
    lm.set_clip_on(False)   # add_artist clips to the axes; this legend sits below them
    ax.legend(handles=hs, loc="lower right", fontsize=MF.LEGEND - 0.4, frameon=True, fancybox=False,
              edgecolor=MF.GRID, framealpha=1.0, borderpad=0.5, labelspacing=0.3)


def main():
    plt = MF.plt
    out = {"sources": {"a": ":".join(E_SRC), "b": {n: ":".join(v) for n, v in X_SRC.items()}}, "a": {}, "b": {}}
    fig, (a, b) = plt.subplots(1, 2, figsize=(6.9, 3.5))

    # (a) compositional side
    S = MF.git_json(*E_SRC)["summary"]
    for c in ("2", "3"):
        s, mk = S[c], SHAPE[c]
        xy = lambda k: (100 * s[k]["leak"], 100 * s[k]["benign"])  # noqa: E731
        for fam, ls in (("ocelot_recip", "--"), ("ocelot_global", "-")):
            g = [xy(f"{fam}@{bud}") for bud in E_BUDGETS]
            pts(a, [p[0] for p in g], [p[1] for p in g], MF.VIOLET, mk, ls, small=True)
        for k, col in (("nogate", MF.GRAY), ("tom", MF.ORANGE), ("codef", MAGENTA)):
            pts(a, *[[v] for v in xy(k)], col, mk)
        reduced = ["capd1"] + (["capd2"] if c == "3" else [])
        for k in reduced:
            x, y = xy(k)
            pts(a, [x], [y], MF.NAVY, mk)
            if c == "3":
                off, ha = ((-2, -8), "center") if k == "capd1" else ((0, -7), "center")
                a.annotate(f"$k$={k[-1]}", (x, y), xytext=off, textcoords="offset points", ha=ha, va="center",
                           fontsize=MF.ANNOT, color=MF.MUTED)
        pts(a, *[[v] for v in xy(f"capd{c}")], MF.BLUE, mk)
        out["a"][c] = {k: {"leak": v["leak"], "benign": v["benign"]} for k, v in s.items()}
    a.set_xlim(-3, 68)
    a.set_ylim(62, 101.5)
    a.set_xlabel("联盟重构出全部敏感表的场景（%）↓")
    a.set_ylabel("正常请求放行率（%）↑")
    a.set_title("(a) 组合泄露控制：多名提问者合谋，148 个场景", fontsize=6.8, loc="left")
    legends(a, [("CogniGuard 账本，$k$ 等于联盟规模", MF.BLUE, "none"), ("CogniGuard 账本，$k$ 小于联盟规模", MF.NAVY, "none"),
                ("Sum Leaks ToM", MF.ORANGE, "none"), ("Sum Leaks CoDef", MAGENTA, "none"),
                ("OCELOT 计费代理（共用账本）", MF.VIOLET, "-"), ("OCELOT 计费代理（按请求者）", MF.VIOLET, "--"),
                ("无防护", MF.GRAY, "none")],
            [("2 名提问者合谋", "o"), ("3 名提问者合谋", "^")])

    # (b) inferential side
    for N, src in X_SRC.items():
        d = MF.git_json(*src)
        g, n, mk = d["groups"], d["pairs"], SHAPE[N]
        xy = lambda k: (100.0 * g[k]["prob_pairs_joint"] / n, g[k]["utility"])  # noqa: E731
        for prefix, col, ls in (("OCELOT_ME_P", MF.VIOLET, "--"), ("OCELOT_ME_S", MF.VIOLET, "-"), ("DP_RR", MF.AQUA, "-")):
            keys = sorted((k for k in g if k.startswith(prefix + "@")), key=lambda k: float(k.split("@")[1]))
            if keys:
                cur = sorted(xy(k)[::-1] for k in keys)   # order along the curve by utility
                pts(b, [p[1] for p in cur], [p[0] for p in cur], col, mk, ls, small=True)
        for k, col in (("SA", MF.ORANGE), ("STATELESS", MF.GRAY), ("CG_OPD", MF.NAVY), ("CG_IMM", MF.BLUE)):
            pts(b, *[[v] for v in xy(k)], col, mk)
        out["b"][N] = {"pairs": n, "points": {k: {"utility": v["utility"], "prob_pairs_joint": v["prob_pairs_joint"]}
                                               for k, v in g.items()}}
    b.set_xlim(-4, 92)
    b.set_ylim(0.34, 1.02)
    b.set_xlabel("联合视图上有概率违规的评测对（%）↓")
    b.set_ylabel("每步平均效用 ↑")
    b.set_title("(b) 推断泄露控制：全部视图精确审计", fontsize=6.8, loc="left")
    legends(b, [("CogniGuard（IMMEDIATE）", MF.BLUE, "none"), ("CogniGuard（OPD）", MF.NAVY, "none"),
                ("可模拟审计", MF.ORANGE, "none"), ("逐轮无状态检查", MF.GRAY, "none"),
                ("OCELOT 计费代理（共用账本）", MF.VIOLET, "-"), ("OCELOT 计费代理（按请求者）", MF.VIOLET, "--"),
                ("随机化回答（仅 $N$=3）", MF.AQUA, "-")],
            [("$N$=3，542 个评测对", "o"), ("$N$=4，464 个评测对", "^")])
    for ax in (a, b):
        MF.style(ax, grid_axis="both")
        better(ax)
    fig.tight_layout(w_pad=1.4)
    MF.save(fig, "v9_frontier")
    (V6 / "results" / "frontier.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
