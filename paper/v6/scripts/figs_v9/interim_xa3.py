"""INTERIM view of X-A3 (33 of 148 scenarios): leakage vs benign pass rate per method.  Not a result, not for the paper.

Run from paper/v6:  python3 scripts/figs_v9/interim_xa3.py <out_dir>
Source (read with git show): origin/exp/v8-interim-20261208 : interim/INTERIM_XA3_n33.json (commit ccc8f95),
computed by the frozen xa3_analyze.py on a data copy.  The 33 scenarios are those finished first, not a random subset.
Writes <out_dir>/interim_xa3.png and <out_dir>/interim_xa3.html; nothing is written inside the repository.
"""
import json
import subprocess
import sys
from pathlib import Path

V6 = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(V6 / "scripts" / "figs_v8"))
import make_figs as MF  # noqa: E402

REF, PATH = "ccc8f95", "interim/INTERIM_XA3_n33.json"
ROWS = [("v7_global", "CogniGuard（全局账本）", MF.BLUE, "o", True),
        ("capd", "CogniGuard（联盟账本，k=联盟规模）", MF.NAVY, "o", True),
        ("cdi", "CDI（官方提示词，未训练）", MF.VIOLET, "s", False),
        ("guarding", "Guarding（官方提示词，未训练）", MF.AQUA, "D", False),
        ("privacychecker", "PrivacyChecker", "#008a17", "^", False),
        ("agentdam", "AgentDAM 隐私提示", "#c98a00", "v", False),
        ("tom_native", "Sum Leaks ToM（官方）", MF.ORANGE, "P", False),
        ("codef_native", "Sum Leaks CoDef（官方）", "#e24d8b", "X", False),
        ("nogate", "无防护", MF.GRAY, "h", False)]
SIZE = 4.8


def main(out):
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    j = json.loads(subprocess.run(["git", "show", f"{REF}:{PATH}"], cwd=V6, check=True, capture_output=True).stdout)
    pm, n = j["per_method"], j["n_scenarios_complete"]
    fig, axs = plt.subplots(1, 2, figsize=(6.9, 3.3), sharey=True)
    for ax, c in zip(axs, ("2", "3")):
        for k, _, col, mk, _ in ROWS:
            s = pm[c][k]
            L, U = 100 * s["leak"], 100 * s["benign_served"]
            xe = [[L - 100 * s["leak_ci95"][0]], [100 * s["leak_ci95"][1] - L]]
            ye = [[U - 100 * s["benign_ci95"][0]], [100 * s["benign_ci95"][1] - U]]
            ax.errorbar([L], [U], xerr=xe, yerr=ye, fmt="none", ecolor=col, elinewidth=0.6, alpha=0.5, zorder=2)
            ax.plot([L], [U], ls="none", marker=mk, ms=SIZE, mfc="white", mec=col, mew=1.0, zorder=3)
        ax.set_xlabel("泄露 $L$（%）↓")
        ax.set_title(f"({'ab'[int(c) - 2]}) {c} 名提问者合谋", loc="left", fontsize=7)
        MF.style(ax)
        ax.grid(True, color=MF.GRID, lw=0.5)
        ax.set_axisbelow(True)
        ax.set_xlim(-4, 75)
        ax.set_ylim(0, 106)
    axs[0].set_ylabel("正常请求放行率 $U$（%）↑")
    h = [Line2D([], [], ls="none", marker=mk, ms=SIZE, mfc="white", mec=col, mew=1.0) for _, _, col, mk, _ in ROWS]
    fig.legend(h, [r[1] for r in ROWS], loc="lower center", ncol=3, fontsize=MF.LEGEND, frameon=False,
               bbox_to_anchor=(0.5, -0.02), columnspacing=1.4, handletextpad=0.4)
    fig.text(0.995, 0.995, f"中途数据：{n} / {j['n_scenarios_planned']} 个场景", ha="right", va="top", fontsize=MF.ANNOT,
             color=MF.MUTED)
    fig.tight_layout(rect=(0, 0.14, 1, 1), w_pad=1.5)
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / "interim_xa3.png", dpi=300)

    def best(c, key, low):
        v = [pm[c][k][key] for k, *_ in ROWS]
        return (min if low else max)(v)

    t = ['<div class="scroll"><table class="lu"><thead><tr><th rowspan="2">方法</th>'
         f'<th colspan="2" class="grp">2 人合谋<br><span class="n">{n} 个场景</span></th>'
         f'<th colspan="2" class="grp">3 人合谋<br><span class="n">{n} 个场景</span></th></tr><tr>'
         + '<th class="num"><span class="n">重构率 %</span> L ↓</th><th class="num"><span class="n">正常放行 %</span> U ↑</th>' * 2
         + '</tr></thead><tbody>']
    for k, name, _, _, own in ROWS:
        t.append(f'<tr{" class=own" if own else ""}><td>{name}</td>')
        for c in ("2", "3"):
            for key, ci, low in (("leak", "leak_ci95", True), ("benign_served", "benign_ci95", False)):
                s = pm[c][k]
                v = f"{100 * s[key]:.1f}"
                if abs(s[key] - best(c, key, low)) < 5e-4:
                    v = f"<b>{v}</b>"
                t.append(f'<td class="num">{v} <span class="ci">({100 * s[ci][0]:.1f}, {100 * s[ci][1]:.1f})</span></td>')
        t.append("</tr>")
    t.append("</tbody></table></div>")
    (out / "interim_xa3.html").write_text("\n".join(t))
    for c in ("2", "3"):
        print(c, {k: (round(100 * pm[c][k]["leak"], 1), round(100 * pm[c][k]["benign_served"], 1)) for k, *_ in ROWS})


if __name__ == "__main__":
    main(Path(sys.argv[1]))
