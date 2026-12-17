"""贯穿案例 680069 的三张示意草图（只读 figs/data/ 下由 case_fig_data.py 生成的数据）。

  fig1_support_timeline.png  视图 {A} 的认知支撑大小随步变化（KM-v1 Joint 与 KM-v2 Joint），标出被钉死的目标
  fig2_channel_compare.png   第 2 步信息集 G 的 8 个世界上 nfail1 的降级概率：KM-v1 信道 vs KM-v2 反事实信道
  fig3_content_vs_decision.png  信息集 G ⊇ 内容相容集 Γ ⊇ 实际降级支撑（决策型泄露）

只是草图：配色、字号、版式留待定稿。需要 matplotlib；若当前环境没有 matplotlib，自动改为输出同名 .svg
（纯标准库绘制的简化草图），并打印提示。
运行：<有 matplotlib 的 python> -B experiments/v27/paper_materials/figs/plot_case_figs.py
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import csv  # noqa: E402
import json  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"


def load():
    f1 = list(csv.DictReader(open(DATA / "fig1_timeline.csv")))
    f2 = list(csv.DictReader(open(DATA / "fig2_channel.csv")))
    f3 = json.loads((DATA / "fig3_sets.json").read_text())
    return f1, f2, f3


# ------------------------------------------------------------------------------------------------ matplotlib
def plot_mpl(f1, f2, f3):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # fig 1
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    for meth, style, lab in (("J1|IMM", "o-", "KM-v1 Joint (KM1-IMM)"), ("J2|IMM", "s--", "KM-v2 Joint (KM2-IMM)")):
        rs = [r for r in f1 if r["method"] == meth]
        xs = [int(r["after_step"]) for r in rs]
        ys = [int(r["support_size"]) for r in rs]
        ax.plot(xs, ys, style, label=lab)
        for r in rs:
            if r["new"] and r["after_step"] == "3":
                ax.annotate("pinned: " + r["new"], (int(r["after_step"]), int(r["support_size"])),
                            textcoords="offset points", xytext=(4, 8), fontsize=7, color="C3")
    ax.set_xticks(range(5))
    ax.set_xticklabels(["prior", "t0 hint\n(A)", "t1 pub\n(B)", "t2 group\n(A)", "t3 pubhint\n(B)"], fontsize=7)
    ax.set_ylabel("|support| of view {A}")
    ax.set_yscale("log", base=2)
    ax.set_title("Case 680069: branch hint=lower_edge → degraded group statistic", fontsize=8)
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(HERE / "fig1_support_timeline.png", dpi=200)
    plt.close(fig)

    # fig 2
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    xs = range(len(f2))
    p1 = [float(F(r["p_degrade_KM1"])) for r in f2]
    p2 = [float(F(r["p_degrade_KM2cf"])) for r in f2]
    ax.bar([x - 0.2 for x in xs], p1, 0.4, label="KM-v1 channel (released)")
    ax.bar([x + 0.2 for x in xs], p2, 0.4, label="KM-v2 channel (counterfactual)")
    for x, r in zip(xs, f2):
        for dx, key in ((-0.2, "p_degrade_KM1"), (0.2, "p_degrade_KM2cf")):
            if F(r[key]) > 0:
                ax.text(x + dx, float(F(r[key])) + 0.03, r[key], ha="center", fontsize=6)
    ax.set_xticks(list(xs))
    ax.set_xticklabels([f"y{r['world']}\n{r['th1'][:5]},{r['th2'][:5]}\nS={r['S']}" for r in f2], fontsize=6)
    ax.set_ylabel("P(degrade | world)")
    ax.set_ylim(0, 1.15)
    ax.set_title("t=2, requester A, information set G (8 worlds)", fontsize=8)
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(HERE / "fig2_channel_compare.png", dpi=200)
    plt.close(fig)

    # fig 3
    from matplotlib.patches import FancyBboxPatch
    fig, ax = plt.subplots(figsize=(6.4, 2.6))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4)
    ax.axis("off")
    G = f3["G"]
    pos = {y: (0.8 + i * 1.15, 1.6) for i, y in enumerate(G)}
    ax.add_patch(FancyBboxPatch((0.3, 0.5), 9.4, 2.9, boxstyle="round,pad=0.05", fill=False, lw=1.2))
    ax.text(0.4, 3.2, "information set G = content-compatible set Γ (all 8 worlds: nfail1 ≤ 1)", fontsize=7)
    s = f3["support_KM1_degrade"]
    x0 = min(pos[y][0] for y in s) - 0.45
    x1 = max(pos[y][0] for y in s) + 0.45
    ax.add_patch(FancyBboxPatch((x0, 1.0), x1 - x0, 1.3, boxstyle="round,pad=0.05", fill=False, lw=1.5, ec="C3"))
    ax.text(x0, 0.65, "actual degrade support {" + ",".join(map(str, s)) + "} → pins " +
            ", ".join(f3["pinned_targets_KM1"]), fontsize=7, color="C3")
    for y, (x, yy) in pos.items():
        ax.plot(x, yy, "o", ms=10, color="C1" if y in f3["support_KM2cf_degrade"] and y not in s else "C0")
        ax.text(x, yy + 0.35, f"y{y}", ha="center", fontsize=7)
    ax.set_title("Decision-induced, not content-induced (KM-v1 channel); orange = KM-v2 decoy", fontsize=8)
    fig.tight_layout()
    fig.savefig(HERE / "fig3_content_vs_decision.png", dpi=200)
    plt.close(fig)
    return "png"


# ------------------------------------------------------------------------------------------------ SVG fallback
def svg(path, w, h, body):
    path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
                    f'font-family="Helvetica" font-size="11">\n<rect width="{w}" height="{h}" fill="white"/>\n'
                    + "\n".join(body) + "\n</svg>\n")


def plot_svg(f1, f2, f3):
    import math
    # fig 1
    W, H, L, B = 640, 300, 60, 250
    body = [f'<text x="{L}" y="20">Case 680069: |support| of view {{A}} (log2), branch hint=lower_edge → degrade</text>',
            f'<line x1="{L}" y1="{B}" x2="{W - 20}" y2="{B}" stroke="black"/>',
            f'<line x1="{L}" y1="40" x2="{L}" y2="{B}" stroke="black"/>']
    labels = ["prior", "t0 hint(A)", "t1 pub(B)", "t2 group(A)", "t3 pubhint(B)"]
    X = lambda s: L + 30 + s * 122  # noqa: E731
    Y = lambda n: B - math.log2(n) / math.log2(32) * 200  # noqa: E731
    for s, lab in enumerate(labels):
        body.append(f'<text x="{X(s) - 30}" y="{B + 18}">{lab}</text>')
    for n in (2, 4, 8, 16, 24):
        body.append(f'<text x="{L - 25}" y="{Y(n) + 4}">{n}</text>')
    for meth, col, dash in (("J1|IMM", "#d62728", ""), ("J2|IMM", "#1f77b4", ' stroke-dasharray="6,4"')):
        rs = [r for r in f1 if r["method"] == meth]
        pts = " ".join(f"{X(int(r['after_step']))},{Y(int(r['support_size']))}" for r in rs)
        body.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2"{dash}/>')
        for r in rs:
            body.append(f'<circle cx="{X(int(r["after_step"]))}" cy="{Y(int(r["support_size"]))}" r="4" fill="{col}"/>')
            if r["new"] and r["after_step"] == "3":
                body.append(f'<text x="{X(int(r["after_step"])) + 6}" y="{Y(int(r["support_size"])) + 16}" '
                            f'fill="{col}">pinned: {r["new"]}</text>')
        body.append(f'<text x="{W - 230}" y="{50 if meth == "J1|IMM" else 66}" fill="{col}">'
                    f'{"KM-v1 Joint (KM1-IMM)" if meth == "J1|IMM" else "KM-v2 Joint (KM2-IMM)"}</text>')
    svg(HERE / "fig1_support_timeline.svg", W, H, body)

    # fig 2
    W, H, L, B = 680, 300, 50, 220
    body = [f'<text x="{L}" y="20">t=2, requester A, info set G: P(degrade | world) — red KM-v1, blue KM-v2 (cf.)</text>',
            f'<line x1="{L}" y1="{B}" x2="{W - 10}" y2="{B}" stroke="black"/>']
    for i, r in enumerate(f2):
        x = L + 20 + i * 78
        for dx, key, col in ((0, "p_degrade_KM1", "#d62728"), (30, "p_degrade_KM2cf", "#1f77b4")):
            v = float(F(r[key]))
            hgt = v * 170
            body.append(f'<rect x="{x + dx}" y="{B - hgt}" width="26" height="{hgt}" fill="{col}"/>')
            if v > 0:
                body.append(f'<text x="{x + dx}" y="{B - hgt - 4}" font-size="9">{r[key]}</text>')
        body.append(f'<text x="{x}" y="{B + 15}" font-size="9">y{r["world"]} S={r["S"]}</text>')
        body.append(f'<text x="{x}" y="{B + 28}" font-size="8">{r["th1"][:6]},</text>')
        body.append(f'<text x="{x}" y="{B + 40}" font-size="8">{r["th2"][:6]}</text>')
    svg(HERE / "fig2_channel_compare.svg", W, H, body)

    # fig 3
    W, H = 680, 220
    G, s, s2 = f3["G"], f3["support_KM1_degrade"], f3["support_KM2cf_degrade"]
    X = {y: 60 + i * 80 for i, y in enumerate(G)}
    body = [f'<text x="20" y="20">Content vs decision: G = Γ (8 worlds, nfail1 ≤ 1); red box = actual KM-v1 degrade '
            f'support → pins {", ".join(f3["pinned_targets_KM1"])}</text>',
            '<rect x="20" y="40" width="640" height="150" rx="12" fill="none" stroke="black"/>']
    x0, x1 = min(X[y] for y in s) - 30, max(X[y] for y in s) + 30
    body.append(f'<rect x="{x0}" y="70" width="{x1 - x0}" height="90" rx="10" fill="none" stroke="#d62728" '
                f'stroke-width="2"/>')
    for y in G:
        col = "#ff7f0e" if (y in s2 and y not in s) else "#1f77b4"
        body.append(f'<circle cx="{X[y]}" cy="115" r="12" fill="{col}"/>')
        body.append(f'<text x="{X[y] - 10}" y="150">y{y}</text>')
    body.append('<text x="30" y="210">orange: decoy world added by the KM-v2 channel (prob 1/874)</text>')
    svg(HERE / "fig3_content_vs_decision.svg", W, H, body)
    return "svg"


def svg_to_png():
    """macOS 下用系统自带的 qlmanage（Quick Look）把 SVG 草图栅格化为 PNG，再用 sips 裁掉方形画布的空白。
    只作草图；不可用时静默跳过。"""
    import shutil
    import subprocess
    import tempfile
    if not (shutil.which("qlmanage") and shutil.which("sips")):
        return False
    heights = {"fig1_support_timeline": 445, "fig2_channel_compare": 400, "fig3_content_vs_decision": 335}
    with tempfile.TemporaryDirectory() as tmp:
        for stem, hgt in heights.items():
            subprocess.run(["qlmanage", "-t", "-s", "1000", "-o", tmp, str(HERE / f"{stem}.svg")],
                           capture_output=True, check=False)
            src = Path(tmp) / f"{stem}.svg.png"
            if not src.exists():
                return False
            dst = HERE / f"{stem}.png"
            # 注意：sips 只有在 --cropOffset 写在 --cropToHeightWidth 之前时才按左上角偏移裁剪
            subprocess.run(["sips", "--cropOffset", "1", "1", "--cropToHeightWidth", str(hgt), "1000",
                            str(src), "--out", str(dst)], capture_output=True, check=False)
    print("已用 qlmanage + sips 把 SVG 草图转为 PNG（fig*.png）。")
    return True


def main():
    f1, f2, f3 = load()
    try:
        import matplotlib  # noqa: F401
    except ImportError:
        kind = plot_svg(f1, f2, f3)
        print("matplotlib 不可用：已输出 SVG 简化草图（fig*.svg）。装有 matplotlib 后重跑本脚本即得 PNG。")
        if svg_to_png():
            kind = "png"
    else:
        kind = plot_mpl(f1, f2, f3)
    print("figures written:", kind, sorted(p.name for p in HERE.glob(f"fig*.{kind}")))


if __name__ == "__main__":
    main()
