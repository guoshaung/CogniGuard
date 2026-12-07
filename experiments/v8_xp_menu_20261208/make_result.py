"""Write RESULT_XPMENU.md from the summary produced by summ_menu.py (decisions follow PREREG_XPMENU.md §3).

Usage: python3 make_result.py <summary.json> <out.md> [<run-log note file>]
"""
import json
import sys


def ci(v):
    return f"{v[0]:+.4f} [{v[1]:+.4f}, {v[2]:+.4f}]"


def direction(v):
    return "下降" if v[2] < 0 else ("上升" if v[1] > 0 else "无显著差异")


def main(src, dst, note=None):
    d = json.load(open(src))
    V, P = d["variants"], d["paired"]
    m0 = d["full_matches_frozen_CG_IMM"] and d["full_cells_missing_in_frozen"] == 0 and d["frozen_cells_not_run"] == 0
    m1 = all(v["zero_violations"] for v in V.values())
    L = ["# RESULT_XPMENU：候选回应菜单的消融（OFFLINE）", "",
         "- **协议：** `PREREG_XPMENU.md`（冻结于 `ada3e1f`）；运行前哈希核对一致。冻结代码 `5415afb`，未修改。",
         f"- **数据：** `results/xp_menu_summary.json`（由 `summ_menu.py` 生成）；原始结果 `results/xp_menu_{{FULL,DET,RX}}_raw.json.gz`。",
         f"- **规模：** N = 3，种子 410000–410399，{V['FULL']['pairs']} 个评测对；只运行 CogniGuard（IMMEDIATE）。"]
    if note:
        L.append("- **运行记录：** " + open(note, encoding="utf8").read().strip())
    L += ["", "## 判定", "", "| 编号 | 结果 | 依据 |", "|---|---|---|",
          f"| M0（实现核对） | **{'一致' if m0 else '不一致'}** | FULL 与 X-P 冻结结果中的 CG_IMM 逐评测对比较"
          f"（审计分支数、违规数、历史树节点数相同，效用差不超过 1e-9）；冻结结果中未运行的评测对 {d['frozen_cells_not_run']} 个 |"]
    if not m0:
        L += ["", "M0 不一致。按预注册，停止解释其余结果。"]
    else:
        L += [f"| M1 | **{'成立' if m1 else 'FAIL'}** | 三个变体在全部视图上的概率违规与组合违规"
              f"{'都为 0' if m1 else '不全为 0，见下表'} |",
              f"| M2（DET − FULL） | **{direction(P['DET-FULL']['diff_ci'])}** | {ci(P['DET-FULL']['diff_ci'])} |",
              f"| M3（RX − DET） | **{direction(P['RX-DET']['diff_ci'])}** | {ci(P['RX-DET']['diff_ci'])} |",
              "", "## 各变体", "", "| 变体 | 菜单 | 每步平均效用 | 概率违规评测对（单人 / 二人 / 三人视图） | 组合违规评测对（同） |",
              "|---|---|---|---|---|"]
        menu = {"FULL": "LP、R、D、X", "DET": "R、D、X", "RX": "R、X"}
        for k in ("FULL", "DET", "RX"):
            v = V[k]
            L.append(f"| {k} | {menu[k]} | {v['utility']:.4f} | {v['prob_pairs_j1']} / {v['prob_pairs_j2']} / {v['prob_pairs_j3']} | "
                     f"{v['comb_pairs_j1']} / {v['comb_pairs_j2']} / {v['comb_pairs_j3']} |")
        L += ["", "## 配对效用差（bootstrap 95% 区间，10,000 次）", "",
              "| 比较 | 差值与区间 | 差为负 / 为零 / 为正的评测对数 |", "|---|---|---|"]
        for k in ("DET-FULL", "RX-DET", "RX-FULL"):
            p = P[k]
            L.append(f"| {k.replace('-', ' − ')} | {ci(p['diff_ci'])} | {p['n_negative']} / {p['n_zero']} / {p['n_positive']} |")
        L += ["", "## 解读与限制", "",
              "- 判定只针对本生成器、N = 3、IMMEDIATE 选择规则。降级回应的效用取冻结值 β，β 不同，RX 与 DET 的差距也会不同。",
              "- 三个变体的安全性来自同一个认证步骤：过滤只减少可选回应，剩下的每一项都经过精确认证。",
              "- 墙钟时间在并发负载下测得，不用于比较。"]
    open(dst, "w", encoding="utf8").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main(*sys.argv[1:])
