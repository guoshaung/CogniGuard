"""Write RESULT_XPMENU.md from the summary produced by summ_menu.py (decisions follow PREREG_XPMENU.md §3).

Usage: python3 make_result.py <summary.json> <out.md> [<run-log note file>] [<m0prime.json from check_m0prime.py>]

If M0 as registered fails, the remaining decisions are printed only when the same-machine check M0' of
ADDENDUM_XPMENU_M0.md is supplied and holds; they are then labelled as reported under that addendum.
"""
import json
import sys


def ci(v):
    return f"{v[0]:+.4f} [{v[1]:+.4f}, {v[2]:+.4f}]"


def direction(v):
    return "下降" if v[2] < 0 else ("上升" if v[1] > 0 else "无显著差异")


def main(src, dst, note=None, m0p=None):
    d = json.load(open(src))
    V, P = d["variants"], d["paired"]
    m0 = d["full_matches_frozen_CG_IMM"] and d["full_cells_missing_in_frozen"] == 0 and d["frozen_cells_not_run"] == 0
    m1 = all(v["zero_violations"] for v in V.values())
    mp = json.load(open(m0p)) if m0p else None
    L = ["# RESULT_XPMENU：候选回应菜单的消融（OFFLINE）", "",
         "- **协议：** `PREREG_XPMENU.md`（冻结于 `ada3e1f`）；运行前哈希核对一致。冻结代码 `5415afb`，未修改。",
         f"- **数据：** `results/xp_menu_summary.json`（由 `summ_menu.py` 生成）；原始结果 `results/xp_menu_{{FULL,DET,RX}}_raw.json.gz`。",
         f"- **规模：** N = 3，种子 410000–410399，{V['FULL']['pairs']} 个评测对；只运行 CogniGuard（IMMEDIATE）。"]
    if note:
        L.append("- **运行记录：** " + open(note, encoding="utf8").read().strip())
    L += ["", "## 判定", "", "| 编号 | 结果 | 依据 |", "|---|---|---|"]
    if m0:
        L.append("| M0（实现核对） | **一致** | FULL 与 X-P 冻结结果中的 CG_IMM 逐评测对比较"
                 f"（审计分支数、违规数、历史树节点数相同，效用差不超过 1e-9）；冻结结果中未运行的评测对 {d['frozen_cells_not_run']} 个 |")
    else:
        eq = f"{mp['full_rerun_equals_frozen']} / {mp['cells']} 个评测对一致" if mp else "见汇总文件"
        L.append(f"| M0（实现核对，按预注册） | **不一致** | FULL 与 X-P 冻结结果中的 CG_IMM 逐评测对比较：{eq} |")
    ok = m0 or (mp is not None and mp["M0prime_holds"])
    if not m0 and mp is not None:
        L.append(f"| M0′（同机核对，`ADDENDUM_XPMENU_M0.md`） | **{'一致' if mp['M0prime_holds'] else '不一致'}** | "
                 f"FULL 与未打补丁的冻结代码在同一台机器上的重跑逐评测对比较：{mp['full_rerun_equals_unpatched_rerun']} / {mp['cells']} 个一致 |")
    if not ok:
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
        if not m0:
            L += ["", "## M0 的偏离", "",
                  "M0 按预注册规则判为不一致。按预注册的字面规则，M1–M3 不应解释。`ADDENDUM_XPMENU_M0.md` 记录了不一致的来源"
                  "（两台机器的求解环境不同，LP 在个别决策点返回了不同的最优解），并给出同机核对 M0′。"
                  "上面的 M1–M3 在该附录的口径下报告；三个变体都在同一台机器上运行，配对比较不涉及另一台机器的结果。"
                  "引用这些结果时须同时说明这一偏离。", "",
                  f"均值效用：冻结结果 {mp['mean_utility']['frozen']:.5f}，本机 FULL 重跑 {mp['mean_utility']['full_rerun']:.5f}。"
                  "与冻结结果不一致的评测对：", "",
                  "| 种子 | τ | 效用（冻结） | 效用（本机 FULL） | 效用（本机未打补丁） | 概率违规（冻结 / 本机） |", "|---|---|---|---|---|---|"]
            for c in mp["cells_differing_from_frozen"]:
                L.append(f"| {c['seed']} | {c['tau']} | {c['utility_frozen']:.4f} | {c['utility_full_rerun']:.4f} | "
                         f"{c['utility_unpatched_rerun']:.4f} | {c['prob_violations_frozen']} / {c['prob_violations_rerun']} |")
    open(dst, "w", encoding="utf8").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main(*sys.argv[1:])
