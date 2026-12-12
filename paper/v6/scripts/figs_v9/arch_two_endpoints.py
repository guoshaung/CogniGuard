"""Figure 2 (draft): one formalism at two endpoints, with the implementation status of every component.

Run from paper/v6:  python3 scripts/figs_v9/arch_two_endpoints.py
A schematic, not a data figure.  Status of each box (border style) follows the evidence on 2026-12-10:
  solid  = implemented and evaluated in a real system or in the official benchmark loop
           (OpenMAIC: lexical meter, global ledger arm B2, delivery receipts, audit of the host ledgers;
           Sum Leaks official loop: semantic meter, X-B2 v2; Agent Mosaic adaptation: semantic meter + global ledger)
  dashed = verified offline only (inference constraint: exact finite model, host smoke did not pass the text
           mapping; user-side mediator: X-R1 closed-world smoke, preregistration not frozen)
  dotted = proposed deployment, not implemented (profile kept on the user side; profiles are server-side today),
           or outside the protection scope
Output: figures/zh/v10_arch.{pdf,png}
"""
import sys
from pathlib import Path

V6 = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(V6 / "scripts" / "figs_v8"))
import make_figs as MF  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402

LS = {"real": "-", "offline": (0, (4, 2)), "design": (0, (1, 1.6))}
FS = 6.6


def box(ax, x, y, w, h, text, status, fc="white", fs=FS, weight="normal"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.006,rounding_size=0.012", fc=fc, ec=MF.INK,
                                lw=0.9, ls=LS[status], zorder=2))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=MF.INK, zorder=3,
            linespacing=1.35, fontweight=weight)


def group(ax, x, y, w, h, title):
    ax.add_patch(Rectangle((x, y), w, h, fc="#f4f4f2", ec=MF.GRAY, lw=0.6, zorder=1))
    ax.text(x + 0.01, y + h - 0.012, title, ha="left", va="top", fontsize=FS + 0.6, color=MF.INK, fontweight="bold", zorder=3)


def arrow(ax, p, q, text, dy=0.018):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=7, lw=0.9, color=MF.INK, zorder=4))
    ax.text((p[0] + q[0]) / 2, (p[1] + q[1]) / 2 + dy, text, ha="center", va="bottom", fontsize=FS - 0.2, color=MF.INK)


def main():
    fig, ax = plt.subplots(figsize=(6.9, 3.75))
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")

    # user side
    group(ax, 0.01, 0.30, 0.33, 0.68, "用户侧（C 端）")
    box(ax, 0.025, 0.74, 0.30, 0.13, "用户本地画像（拟议部署）\n字段登记为单元\n准标识符组合登记为见证", "design")
    box(ax, 0.025, 0.47, 0.30, 0.21, "用户侧中介\n原值 / 粗化 / 不提供 / 随机化\n组合约束 + 推断约束\n决定只依赖下游可见的信息", "offline")
    box(ax, 0.025, 0.33, 0.30, 0.09, "请求账本（按下游接收方累计）", "offline")

    # service side
    group(ax, 0.66, 0.30, 0.33, 0.68, "服务侧（B 端）")
    box(ax, 0.675, 0.815, 0.30, 0.07, "受保护资产库（单元与见证）", "real")
    box(ax, 0.675, 0.73, 0.30, 0.07, "智能体（教师、助教等）生成候选回答", "real")
    box(ax, 0.675, 0.60, 0.30, 0.115, "计量模块（文本 → 单元）\n宿主中为词面计量\n语义计量：Sum Leaks、Agent Mosaic", "real", fs=FS - 0.3)
    box(ax, 0.675, 0.515, 0.30, 0.07, "组合约束：全局账本", "real")
    box(ax, 0.675, 0.43, 0.30, 0.07, "推断约束：逐视图后验", "offline")
    box(ax, 0.675, 0.315, 0.30, 0.10, "交付事务 CGC、回执与审计\n（组合侧）", "real")

    # middle: messages
    arrow(ax, (0.34, 0.60), (0.66, 0.60), "请求（经中介筛选的上下文）")
    arrow(ax, (0.66, 0.45), (0.34, 0.45), "答复（原文 / 降级 / 拒绝 / 随机化）")
    ax.text(0.50, 0.86, "同一套形式化用于两个端点", ha="center", va="center", fontsize=FS + 1.0, fontweight="bold", color=MF.INK)
    ax.text(0.50, 0.735, "消息离开披露方之前，\n按观察者及其联盟累计可见的内容\n检查组合与推断两类约束", ha="center", va="center",
            fontsize=FS, color=MF.MUTED, linespacing=1.4)

    # observers
    group(ax, 0.01, 0.02, 0.98, 0.25, "按观察方向区分的两个端点")
    box(ax, 0.025, 0.05, 0.30, 0.14, "正向：观察者是用户及其任意联盟\n看到答复、降级与拒绝\n保护知识资产与登记的受保护属性", "real")
    box(ax, 0.35, 0.05, 0.30, 0.14, "反向：观察者是下游服务方与其智能体\n及其任意联盟，看到请求序列与“不提供”\n保护用户画像", "offline", fs=FS - 0.4)
    box(ax, 0.675, 0.05, 0.30, 0.14, "正向不在保护范围：\n服务侧调用的模型服务方与 API 中转\n看到提示词与闸门前的候选回答", "design", fc="#efefef")

    h = [Line2D([], [], color=MF.INK, lw=0.9, ls=LS[k]) for k in ("real", "offline", "design")]
    ax.legend(h, ["已在真实系统或官方基准循环中实现并评测", "仅离线验证", "拟议部署（尚未实现）/ 不在保护范围"], loc="upper center",
              bbox_to_anchor=(0.5, 1.075), ncol=3, fontsize=FS - 0.2, frameon=False, handlelength=2.6, columnspacing=1.6)
    MF.save(fig, "v10_arch")


if __name__ == "__main__":
    main()
