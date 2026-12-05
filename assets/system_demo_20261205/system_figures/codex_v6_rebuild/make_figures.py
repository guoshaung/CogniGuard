"""Generate the manuscript's vector figures from audited numeric results."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from matplotlib.ticker import MultipleLocator
import numpy as np

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "results/v6_evidence_rebuild/local_cpu_20261205/analysis.json"
BLUE, TEAL, INK = "#1453A0", "#007C75", "#192735"
PURPLE = "#68469A"


def establish_style(chinese_font):
    font_manager.fontManager.addfont(chinese_font)
    family = font_manager.FontProperties(fname=chinese_font).get_name()
    plt.rcParams.update({
        "font.family": [family, "DejaVu Sans"],
        "font.size": 10,
        "text.color": INK,
        "axes.labelcolor": INK,
        "axes.edgecolor": "#A0AAB5",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.titlelocation": "left",
        "axes.titleweight": "bold",
        "svg.fonttype": "path",
        "pdf.fonttype": 42,
        "axes.unicode_minus": False,
    })


def save(figure, directory, name):
    for suffix in ("pdf", "svg", "png"):
        filename = directory / f"{name}.{suffix}"
        figure.savefig(filename, dpi=200, facecolor="white")
        if suffix == "svg":
            lines = filename.read_text().splitlines()
            filename.write_text("\n".join(line.rstrip() for line in lines) + "\n")
    plt.close(figure)


def architecture(directory):
    fig = plt.figure(figsize=(11.6, 6.25))
    ax = fig.add_axes((.025, .025, .95, .95), xlim=(0, 12), ylim=(0, 6.35))
    ax.axis("off")

    def card(x, y, w, h, title, subtitle, state, size=14):
        line, color, fill = {
            "live": ("-", BLUE, "#EDF5FC"),
            "offline": ("--", TEAL, "#E9F6F3"),
            "design": (":", PURPLE, "#F3EFF9"),
            "scope": ("-", "#8996A2", "#F3F6F8"),
        }[state]
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=.06,rounding_size=.11",
                                    facecolor=fill, edgecolor=color, linewidth=1.4, linestyle=line))
        ax.text(x+.16, y+h-.19, title, color=INK, fontsize=size, weight="bold", va="top")
        ax.text(x+.16, y+.14, subtitle, color=INK, fontsize=10.8, va="bottom", linespacing=1.17)

    def arrow(start, end, color=INK, style="-"):
        ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=12,
                                    color=color, linestyle=style, linewidth=1.35))

    ax.text(.08, 6.0, "资产与治理职责", weight="bold", fontsize=14)
    card(.08, 4.78, 3.7, .88, "个人属性隐私", "MM-FOPD 画像保护 · 平台背景", "scope")
    card(4.15, 4.78, 3.7, .88, "教学知识保护与许可", "C²-RAG 受控检索与候选 · 平台背景", "scope")
    card(8.22, 4.78, 3.7, .88, "执行与审计治理", "CGC 执行 · HSW-ST 水印为独立扩展", "scope")
    for x in (1.93, 6, 10.07):
        arrow((x, 4.69), (x, 4.51), "#71808D")
    card(.08, 3.66, 11.84, .77, "资产策略与累计持有", "接收主体身份  ·  用途授权  ·  保护上限 k  ·  登记见证  ·  受信持有记录", "scope")
    arrow((6.0, 3.6), (6.0, 3.28))
    ax.text(.08, 3.09, "已验证的交付路径", weight="bold", fontsize=13, color=BLUE)
    card(.08, 1.97, 3.3, .88, "宿主产生候选", "OpenMAIC 的受管文本与提示", "live")
    card(4.35, 1.97, 3.3, .88, "CGC 组合闸门", "词面计量 · 允许或固定拒绝", "live")
    card(8.62, 1.97, 3.3, .88, "实际交付与核验", "决策回执 · 宿主发送 · 客户端捕获", "live")
    arrow((3.46, 2.4), (4.26, 2.4), BLUE)
    arrow((7.73, 2.4), (8.53, 2.4), BLUE)
    ax.text(.08, 1.43, "实验验证与设计", weight="bold", fontsize=13, color=TEAL)
    card(.08, .27, 3.7, .9, "单观察者", "结构化运行时验证\n有限事件概率约束与 OPD", "offline")
    card(4.15, .27, 3.7, .9, "有界多主体", "离线验证联合概率约束与 OPD\nK-OPD 生存核另限单观察者", "offline")
    card(8.22, .27, 3.7, .9, "宿主扩展", "动态 k · 概率与 OPD 接入\n审计结论回写在线状态", "design")
    save(fig, directory, "architecture")


def ek1(directory, data):
    fig, axes = plt.subplots(2, 2, figsize=(9.9, 6.3), layout="constrained")
    symbols = {"IMMEDIATE": ("即时选择", "o", BLUE), "OPD_UNI": ("OPD 联合前瞻", "s", TEAL)}
    for col, n in enumerate((3, 4)):
        for row, key in enumerate(("utility", "wall_ratio")):
            ax = axes[row, col]
            for arm, (label, marker, color) in symbols.items():
                stats = data[f"ek1_n{n}"]["arms"][arm]["by_k"]
                y, lower, upper = np.asarray([stats[str(k)][key] for k in range(1, n+1)]).T
                ax.errorbar(range(1, n+1), y, yerr=[y-lower, upper-y], label=label,
                            marker=marker, color=color, lw=1.7, capsize=3, markersize=4.5)
            ax.set_xticks(range(1, n+1))
            ax.set_xlabel(r"保护上限 $k$")
            ax.set_title(f"({chr(97+row*2+col)})   {n} 个接收主体")
            ax.grid(axis="y", alpha=.19)
            if key == "utility":
                ax.set_ylim(.73, .94)
                ax.yaxis.set_major_locator(MultipleLocator(.05))
                if col == 0:
                    ax.set_ylabel("平均效用")
            else:
                ax.set_ylim(.72, 4.55)
                ax.yaxis.set_major_locator(MultipleLocator(1))
                if col == 0:
                    ax.set_ylabel("墙钟中位数比")
    axes[0, 1].legend(frameon=False, loc="lower left", ncols=2, fontsize=9)
    save(fig, directory, "ek1")


def feedback(directory, data):
    labels = [("AFFIRM", "肯定"), ("NO", "否定"), ("DEFER", "推迟"), ("OTHER", "其他")]
    counts = data["ec2"]["groups"]
    fig, ax = plt.subplots(figsize=(8, 3.25), layout="constrained")
    xs = np.arange(len(labels))
    for group, name, step, color in (("true", "真值候选", -.19, BLUE),
                                     ("false", "错误候选", .19, "#D38A42")):
        bars = ax.bar(xs+step, [counts[group][key] for key, _ in labels], width=.34,
                      color=color, label=name)
        ax.bar_label(bars, padding=3, color=INK)
    ax.set_xticks(xs, [name for _, name in labels])
    ax.set_ylabel("回答数")
    ax.set_ylim(0, 104)
    ax.grid(axis="y", alpha=.2)
    ax.legend(frameon=False, ncols=2, loc="upper left")
    save(fig, directory, "feedback")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chinese-font", required=True)
    parser.add_argument("--output", type=Path, default=HERE / "figures")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    establish_style(args.chinese_font)
    data = json.loads(DATA.read_text())
    architecture(args.output)
    ek1(args.output, data)
    feedback(args.output, data)


if __name__ == "__main__":
    main()
