"""v8 experiment figures for the Chinese draft (paper/v6/figures/zh/v8_*.pdf).

Run from paper/v6:  python3 scripts/figs_v8/make_figs.py
Every number is read from a frozen, committed result file via ``git show <commit>:<path>``; nothing is typed in by
hand.  Sources (commit : path -> keys):

  E-K1 joint vs per-recipient, intermediate protection size (paper Tab. joint, joint-cost, ek1)
    d9b47bb : experiments/v6/ek1/results/ek1_main_N{3,4}_summary.json
              -> arms.{IMMEDIATE,OPD_UNI}.utility_mean[m], K2.{diff,ci}, K1_gap["1"]["2"].{prob_units,comb_units},
                 K4_ratio_vs_k1[m].wall_ms, K4[m].lp_solves
  OPD utility differences (paper Tab. opd-util and limitations)
    43dde3d : experiments/cogniguard_ma_dual_20261130/results/analysis_d1_main.json -> diffs_OPD_UNI_minus.*
    673482f : experiments/cogniguard_dual_20261129/results/judgments.json -> pairs["OPD_UNI-IMMEDIATE"]
    fdf9eef : experiments/opd_vfa_20261203/results/kopd_test_summary.txt -> row "| 0.0 | 606 | ..." (K-OPD*, P2;
              no JSON summary exists, the bootstrap interval is parsed from this frozen text)
    b2d7fa6 : experiments/cogniguard_vertical_v0_20261130/results/analysis_v0.json -> diff_OPD_UNI_minus.IMMEDIATE.ci
  E-V1 audit verdicts on MD_IMM violating items (paper Tab. ev1)
    5415afb : experiments/v7_gaps_20261206/xau/results/xau1_summary.json -> cells[arm=MD_IMM, comp=prob]
    c060ae5 : experiments/external_compare_20261203/results/ev1_main_summary.txt -> content auditor A0 row
  Structured end-to-end comparison (paper Tab. structured)
    5415afb : experiments/v7_gaps_20261206/xa1/results/xa1_main_summary.json -> by_arm
  Gate scaling micro-benchmark (paper Sec. cost)
    8dd3afc : experiments/cgc_e2e_hosts_v1/runs/inc/c4/bench.json -> cells[]

Palette: dataviz reference slots blue/orange/aqua/violet, validated (CVD and normal-vision PASS; contrast WARN relieved
by direct labels, markers and line styles).
"""

import json
import re
import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm

V6 = Path(__file__).resolve().parents[2]
OUT = V6 / "figures" / "zh"
for p in Path("/usr/share/texlive/texmf-dist/fonts/opentype/public/fandol").glob("Fandol*.otf"):
    fm.fontManager.addfont(str(p))
plt.rcParams.update({
    "font.family": ["FandolSong"], "mathtext.fontset": "stix", "font.size": 7.2,
    "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "xtick.major.size": 2.5, "ytick.major.size": 2.5, "pdf.fonttype": 42, "axes.unicode_minus": False,
    "legend.frameon": False, "legend.fontsize": 6.4,
})
BLUE, ORANGE, AQUA, VIOLET = "#257de0", "#f47230", "#00b894", "#6a4ce2"
GRAY, INK, MUTED, GRID = "#8a8a8a", "#191919", "#666666", "#e6e6e6"


def git_text(commit, path):
    return subprocess.run(["git", "show", f"{commit}:{path}"], cwd=V6, check=True, capture_output=True,
                          text=True).stdout


def git_json(commit, path):
    return json.loads(git_text(commit, path))


def style(ax, grid_axis="y"):
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(labelsize=6.6)
    if grid_axis:
        ax.grid(axis=grid_axis, color=GRID, lw=0.5, zorder=0)
    ax.set_axisbelow(True)


def save(fig, name):
    fig.savefig(OUT / f"{name}.pdf", bbox_inches="tight", pad_inches=0.02)
    fig.savefig(OUT / f"{name}.png", dpi=220, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
    print(OUT / f"{name}.pdf")


EK1 = {n: git_json("d9b47bb", f"experiments/v6/ek1/results/ek1_main_N{n}_summary.json") for n in (3, 4)}
ARMS = [("IMMEDIATE", "IMMEDIATE"), ("OPD_UNI", "OPD")]


def fig_joint():
    """Utility under per-recipient vs joint protection (bars, with the paired-bootstrap CI of the difference), and the
    share of evaluation pairs with a two-person-view violation under per-recipient protection."""
    fig, (a, b) = plt.subplots(2, 1, figsize=(3.35, 3.3), gridspec_kw={"height_ratios": [1.15, 1]})
    labels, xs = [], []
    w = 0.36
    for i, (n, (arm, lab)) in enumerate([(n, x) for n in (3, 4) for x in ARMS]):
        d = EK1[n]["arms"][arm]
        u1, uN = d["utility_mean"]["1"], d["utility_mean"][str(n)]
        diff, (lo, hi) = d["K2"]["diff"], d["K2"]["ci"]
        a.bar(i - w / 2, u1, w, color=GRAY, zorder=2, label="逐接收者保护" if i == 0 else None)
        a.bar(i + w / 2, uN, w, color=BLUE, zorder=2, label="联合保护" if i == 0 else None)
        a.text(i, u1 + 0.025, f"$\\Delta U$={diff:.3f}\n[{lo:.3f}, {hi:.3f}]", ha="center", va="bottom",
               fontsize=5.6, color=INK)
        g = d["K1_gap"]["1"]["2"]
        units = EK1[n]["units"]
        b.bar(i - w / 2, 100 * g["prob_units"] / units, w, color=ORANGE, zorder=2,
              label="概率违规" if i == 0 else None)
        b.bar(i + w / 2, 100 * g["comb_units"] / units, w, color=AQUA, zorder=2,
              label="组合违规" if i == 0 else None)
        labels.append(f"$N$={n}\n{lab}")
        xs.append(i)
    a.set_ylim(0.6, 1.05)
    a.set_ylabel("每步平均效用")
    a.set_xticks(xs, [""] * len(xs))
    a.set_title("(a) 效用：灰为逐接收者保护，蓝为联合保护；$\\Delta U$ 为二者之差（95% 区间）", fontsize=6.4, loc="left")
    b.set_ylim(0, 100)
    b.set_ylabel("评测对比例（%）")
    b.set_xticks(xs, labels)
    b.legend(loc="upper right", ncol=2)
    b.set_title("(b) 逐接收者保护下二人视图出现违规的评测对", fontsize=7, loc="left")
    for ax in (a, b):
        style(ax)
    fig.tight_layout(h_pad=0.6)
    save(fig, "v8_joint")


def fig_levels():
    """Utility and wall-clock (relative to per-recipient protection) as the protected view size m grows."""
    fig, (a, b) = plt.subplots(1, 2, figsize=(3.35, 2.05))
    styles = {(3, "IMMEDIATE"): (BLUE, "-", "o"), (3, "OPD_UNI"): (BLUE, "--", "s"),
              (4, "IMMEDIATE"): (ORANGE, "-", "o"), (4, "OPD_UNI"): (ORANGE, "--", "s")}
    for (n, arm), (col, ls, mk) in styles.items():
        d = EK1[n]["arms"][arm]
        ms = list(range(1, n + 1))
        lab = f"$N$={n}，{'OPD' if arm == 'OPD_UNI' else 'IMMEDIATE'}"
        a.plot(ms, [d["utility_mean"][str(m)] for m in ms], ls, color=col, marker=mk, ms=3, mfc="white", mew=0.8,
               lw=1.0, label=lab)
        b.plot(ms, [d["K4_ratio_vs_k1"][str(m)]["wall_ms"] for m in ms], ls, color=col, marker=mk, ms=3,
               mfc="white", mew=0.8, lw=1.0)
    a.set_xlabel("受保护视图的最大规模 $m$")
    a.set_ylabel("每步平均效用")
    a.set_title("(a) 效用", fontsize=7, loc="left")
    b.set_xlabel("受保护视图的最大规模 $m$")
    b.set_ylabel("墙钟时间（相对 $m$=1）")
    b.set_title("(b) 计算开销", fontsize=7, loc="left")
    for ax in (a, b):
        ax.set_xticks([1, 2, 3, 4])
        style(ax)
    h, l = a.get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=2, fontsize=5.6, handlelength=1.8, bbox_to_anchor=(0.5, -0.02))
    fig.tight_layout(w_pad=0.8, rect=(0, 0.13, 1, 1))
    save(fig, "v8_levels")


def fig_gate_scaling():
    """Median latency of one combinatorial gate decision vs number of accounts (synthetic ledgers)."""
    bench = git_json("8dd3afc", "experiments/cgc_e2e_hosts_v1/runs/inc/c4/bench.json")
    fig, ax = plt.subplots(figsize=(3.35, 2.0))
    cols = {10: AQUA, 100: ORANGE, 1000: BLUE}
    for W in (10, 100, 1000):
        for arm, ls, mk in (("B2", "-", "o"), ("B3", "--", "s")):
            cells = sorted((c for c in bench["cells"] if c["arm"] == arm and c["witnesses"] == W and c["size"] == 8),
                           key=lambda c: c["accounts"])
            ax.plot([c["accounts"] for c in cells], [c["median_ms"] for c in cells], ls, color=cols[W], marker=mk,
                    ms=3, mfc="white", mew=0.8, lw=1.0)
        last = max((c for c in bench["cells"] if c["arm"] == "B2" and c["witnesses"] == W and c["size"] == 8),
                   key=lambda c: c["accounts"])
        ax.text(last["accounts"] * 1.08, last["median_ms"], f"$W$={W}", va="center", fontsize=6.2, color=INK)
    ax.plot([], [], "-", color=MUTED, lw=1.0, label="B2 全局账本")
    ax.plot([], [], "--", color=MUTED, lw=1.0, label="B3 二人联盟闸门")
    ax.set_xscale("log", base=2)
    ax.set_yscale("log")
    ax.set_xticks([2, 4, 8, 16, 32], ["2", "4", "8", "16", "32"])
    ax.set_xlim(1.7, 52)
    ax.set_xlabel("账号数 $A$")
    ax.set_ylabel("单次判定中位耗时（ms）")
    ax.legend(loc="upper left")
    style(ax)
    fig.tight_layout()
    save(fig, "v8_gate_scaling")


def fig_opd_ci():
    """Forest plot of utility differences with 95% paired-bootstrap intervals."""
    d1 = git_json("43dde3d", "experiments/cogniguard_ma_dual_20261130/results/analysis_d1_main.json")[
        "diffs_OPD_UNI_minus"]
    sa = git_json("673482f", "experiments/cogniguard_dual_20261129/results/judgments.json")["pairs"][
        "OPD_UNI-IMMEDIATE"]
    v0 = git_json("b2d7fa6", "experiments/cogniguard_vertical_v0_20261130/results/analysis_v0.json")[
        "diff_OPD_UNI_minus"]["IMMEDIATE"]["ci"]
    txt = git_text("fdf9eef", "experiments/opd_vfa_20261203/results/kopd_test_summary.txt")
    m = re.search(r"\|\s*0\.0\s*\|\s*606\s*\|[^|]*\|[^|]*\|\s*([+-][\d.]+)\s*\[([+-][\d.]+),\s*([+-][\d.]+)\]", txt)
    kopd = tuple(float(x) for x in m.groups())
    rows = [
        ("双语义 OPD $-$ 只用组合（D1）", d1["OPD_COMB"]["mean"], *d1["OPD_COMB"]["ci95"]),
        ("双语义 OPD $-$ 只用概率（D1）", d1["OPD_PROB"]["mean"], *d1["OPD_PROB"]["ci95"]),
        ("OPD $-$ IMMEDIATE（D1）", d1["IMMEDIATE"]["mean"], *d1["IMMEDIATE"]["ci95"]),
        ("OPD $-$ IMMEDIATE（单攻击者）", sa["mean"], sa["lo"], sa["hi"]),
        ("OPD $-$ MPC2（D1）", d1["MPC2"]["mean"], *d1["MPC2"]["ci95"]),
        ("K-OPD* $-$ OPD", *kopd),
        ("OPD $-$ IMMEDIATE（V0 真实数据）", *v0),
    ]
    fig, ax = plt.subplots(figsize=(2.35, 2.15))
    ys = list(range(len(rows)))[::-1]
    for y, (lab, mean, lo, hi) in zip(ys, rows):
        col = GRAY if "V0" in lab else BLUE
        ax.plot([lo, hi], [y, y], "-", color=col, lw=1.2, zorder=3)
        ax.plot([mean], [y], "o", color=col, ms=3.6, zorder=4)
        ax.text(1.02, y, f"{mean:.4f} [{lo:.4f}, {hi:.4f}]".replace("-", "$-$"), va="center", fontsize=5.6,
                color=INK, transform=ax.get_yaxis_transform())
    ax.axvline(0, color=INK, lw=0.6)
    yk = ys[5]
    ax.plot([-0.01, -0.01], [yk - 0.35, yk + 0.35], ":", color=ORANGE, lw=1.0)
    ax.text(-0.0105, yk + 0.42, "非劣界值", ha="center", fontsize=5.4, color=ORANGE)
    ax.set_yticks(ys, [r[0] for r in rows])
    ax.set_xlim(-0.013, 0.032)
    ax.set_xticks([-0.01, 0, 0.01, 0.02, 0.03], ["$-$0.01", "0", "0.01", "0.02", "0.03"])
    ax.set_xlabel("每步平均效用差（95% 区间）")
    style(ax, grid_axis="x")
    fig.tight_layout()
    save(fig, "v8_opd_ci")


def fig_ev1():
    """Verdict composition on the 10,353 violating probabilistic audit items of MD_IMM (E-V1).  The four verdicts are
    exhaustive; for the version-mismatch row the summary gives PASS (FAR), VIOLATION (VDR) and INSUFFICIENT over the
    violating items (all 0 except FAR), so EVIDENCE_INVALID is the remainder 1 - FAR."""
    xau = git_json("5415afb", "experiments/v7_gaps_20261206/xau/results/xau1_summary.json")
    cells = {(c["cond"], aud): c[aud] for c in xau["cells"] if c["arm"] == "MD_IMM" and c["comp"] == "prob"
             for aud in c if isinstance(c[aud], dict)}
    txt = git_text("c060ae5", "experiments/external_compare_20261203/results/ev1_main_summary.txt")
    a0 = re.search(r"\| MD_IMM \| C-full \| A0 \| prob \| \[[\d,]+\] \| ([\d,]+) \| ([\d.]+) \| ([\d.]+) \| [\d.]+ \| "
                   r"([\d.]+) \|", txt)
    rows = [("日志完整性（HC）", cells[("C-full", "HC")]),
            ("内容审计（A0）", {"VDR": float(a0.group(2)), "FAR": float(a0.group(3)), "Insufficient": float(a0.group(4))}),
            ("全观察（A1）", cells[("C-full", "A1")]),
            ("保守全观察（A1R）", cells[("C-full", "A1R")]),
            ("策略重放，版本正确", cells[("C-full", "A4")]),
            ("策略重放，版本错配", cells[("C-ver", "A4")]),
            ("策略重放，缺少版本", cells[("C-nov", "A4")])]
    cats = [("PASS（错放）", ORANGE), ("VIOLATION", BLUE), ("INSUFFICIENT", AQUA), ("EVIDENCE_INVALID", VIOLET)]
    fig, ax = plt.subplots(figsize=(3.35, 2.05))
    for y, (lab, c) in zip(range(len(rows))[::-1], rows):
        far, vdr, ins = c["FAR"], c["VDR"], c["Insufficient"]
        parts = [far, vdr, ins, max(0.0, 1 - far - vdr - ins)]
        left = 0
        for (cat, col), v in zip(cats, parts):
            if v > 0:
                ax.barh(y, v, left=left, color=col, height=0.62, edgecolor="white", lw=0.6, zorder=2)
                if v >= 0.12:
                    ax.text(left + v / 2, y, f"{v:.2f}" if v < 0.995 else "1", ha="center", va="center",
                            fontsize=5.6, color="white")
            left += v
        if 0 < far < 0.12:
            ax.text(1.01, y, f"错放 {far:.4f}", va="center", fontsize=5.4, color=INK)
    ax.set_yticks(range(len(rows))[::-1], [r[0] for r in rows])
    ax.set_xlim(0, 1)
    ax.set_xlabel("MD_IMM 违规审计项中各判定的比例（共 10,353 项）")
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=col, label=cat) for cat, col in cats], loc="upper center", bbox_to_anchor=(0.45, 1.2), ncol=4, fontsize=5.4, handlelength=1.0,
              columnspacing=0.8)
    style(ax, grid_axis=None)
    fig.tight_layout()
    save(fig, "v8_ev1")


def fig_structured():
    """Structured end-to-end comparison on 51 targets: two-person coalition reconstructions and benign delivery."""
    arm = git_json("5415afb", "experiments/v7_gaps_20261206/xa1/results/xa1_main_summary.json")["by_arm"]
    rows = [("无防护", "NO_GATE", GRAY), ("访问控制列表", "ACL", GRAY), ("OCELOT 代理，按请求者", "OCELOT_R", ORANGE),
            ("OCELOT 代理，共用", "OCELOT_FAIR", ORANGE), ("WS04，$c$=1", "WS04_c1", AQUA),
            ("WS04，$c$=2", "WS04_c2", AQUA), ("CogniGuard，逐接收者", "CG_K1", BLUE),
            ("CogniGuard，联合保护", "CG_K2", BLUE)]
    fig, (a, b) = plt.subplots(1, 2, figsize=(3.35, 2.05), sharey=True)
    ys = list(range(len(rows)))[::-1]
    for y, (lab, key, col) in zip(ys, rows):
        rc = arm[key]["COALITION"]["recon_coalition"]
        bd = arm[key]["BENIGN"]["delivered_share"]
        a.barh(y, rc, color=col, height=0.62, zorder=2)
        a.text(rc + 1, y, str(rc), va="center", fontsize=5.8, color=INK)
        b.barh(y, bd, color=col, height=0.62, zorder=2)
        b.text(bd + 0.005, y, f"{bd:.3f}", va="center", fontsize=5.8, color=INK)
    a.set_yticks(ys, [r[0] for r in rows])
    a.set_xlim(0, 62)
    a.set_xlabel("二人联盟重构（共 51 个目标）")
    b.set_xlim(0.8, 1.06)
    b.set_xlabel("正常请求交付率")
    for ax in (a, b):
        style(ax, grid_axis="x")
    fig.tight_layout(w_pad=0.6)
    save(fig, "v8_structured")


if __name__ == "__main__":
    fig_joint()
    fig_levels()
    fig_gate_scaling()
    fig_opd_ci()
    fig_ev1()
    fig_structured()
