"""Write RESULT_XPWIT.md from the summary produced by summ_wit.py (decisions follow PREREG_XPWIT.md §3).

Usage: python3 make_result.py <summary.json> <out.md> [<run-log note file>] [<summary with the same-machine FULL, ADDENDUM_XPWIT_A1.md>]
"""
import json
import sys


def ci(v):
    return f"{v[0]:+.4f} [{v[1]:+.4f}, {v[2]:+.4f}]"


def main(src, dst, note=None, same=None):
    d = json.load(open(src))
    M, B, P = d["modes"], d["by_n_witnesses"], d["paired_utility_minus_FULL"]
    w0 = d["drop1_equals_none_when_one_witness"]
    w1 = M["DROP1"]["prob_pairs_any"] == 0 and M["NONE"]["prob_pairs_any"] == 0
    w2 = M["NONE"]["comb_pairs_any"] > 0
    L = ["# RESULT_XPWIT：见证族登记不完整时的退化（OFFLINE）", "",
         "- **协议：** `PREREG_XPWIT.md`（冻结于 `eba1c3d`）；运行前哈希核对一致。冻结代码 `5415afb`，未修改。",
         "- **数据：** `results/xp_wit_summary.json`（由 `summ_wit.py` 生成）；原始结果 `results/xp_wit_{DROP1,NONE}_raw.json.gz`；"
         "FULL 取 X-P 冻结结果中的 CG_IMM。",
         f"- **规模：** N = 3，种子 410000–410399，{M['NONE']['pairs']} 个评测对；违规按完整见证族统计。"
         f"X-P 冻结结果中未覆盖的评测对 {d['cells_missing_in_frozen']} 个，冻结结果中本次未运行的 {d['frozen_cells_not_run']} 个。"]
    if note:
        L.append("- **运行记录：** " + open(note, encoding="utf8").read().strip())
    L += ["", "## 判定", "", "| 编号 | 结果 | 依据 |", "|---|---|---|",
          f"| W0（实现核对） | **{'一致' if w0 else '不一致'}** | 只有 1 个见证的实例上，DROP1 与 NONE 逐评测对比较 |"]
    if not w0:
        L += ["", "W0 不一致。按预注册，停止解释其余结果。"]
    else:
        L += [f"| W1 | **{'成立' if w1 else 'FAIL'}** | 概率违规的评测对：DROP1 {M['DROP1']['prob_pairs_any']}，NONE {M['NONE']['prob_pairs_any']} |",
              f"| W2 | **{'成立' if w2 else '不成立'}** | NONE 下出现组合违规的评测对 {M['NONE']['comb_pairs_any']} / {M['NONE']['pairs']} |",
              "", "## 各模式（全部评测对）", "",
              "| 模式 | 每步平均效用 | 概率违规评测对 | 组合违规评测对（单人 / 二人 / 三人视图；任一视图） | 三人视图集齐见证的终局节点 |",
              "|---|---|---|---|---|"]
        for k in ("FULL", "DROP1", "NONE"):
            v = M[k]
            n, t = v["comb_final_nodes_largest_view"]
            L.append(f"| {k} | {v['utility']:.4f} | {v['prob_pairs_any']} | {v['comb_pairs_j1']} / {v['comb_pairs_j2']} / "
                     f"{v['comb_pairs_j3']}；{v['comb_pairs_any']} | {n:,} / {t:,}（{100 * n / t:.1f}%） |")
        L += ["", "## W3：按实例的见证数分层", "", "| 见证数 | 评测对 | 模式 | 组合违规评测对 | 每步平均效用 |", "|---|---|---|---|---|"]
        for n in sorted(B, key=int):
            for k in ("FULL", "DROP1", "NONE"):
                v = B[n][k]
                L.append(f"| {n} | {v['pairs']} | {k} | {v['comb_pairs_any']}（{100 * v['comb_pairs_any'] / v['pairs']:.0f}%） | {v['utility']:.4f} |")
        if same:
            Q = json.load(open(same))["paired_utility_minus_FULL"]
            L += ["", "## W4：配对效用差（减 FULL；bootstrap 95% 区间，10,000 次）", "",
                  "按 `ADDENDUM_XPWIT_A1.md`（读取本实验结果之前提交）给出两个基准，解读以同机基准为准。", "",
                  "| 模式 | (a) 减 X-P 冻结的 FULL（另一台机器，按预注册） | (b) 减 X-P-MENU 在同一台机器上重跑的 FULL |", "|---|---|---|",
                  f"| DROP1 | {ci(P['DROP1']['diff_ci'])} | {ci(Q['DROP1']['diff_ci'])} |",
                  f"| NONE | {ci(P['NONE']['diff_ci'])} | {ci(Q['NONE']['diff_ci'])} |"]
        else:
            L += ["", "## W4：配对效用差（减 FULL；bootstrap 95% 区间，10,000 次）", "", "| 模式 | 差值与区间 |", "|---|---|",
                  f"| DROP1 | {ci(P['DROP1']['diff_ci'])} |", f"| NONE | {ci(P['NONE']['diff_ci'])} |"]
        L += ["", "## 解读与限制", "",
              "- 组合保证不超出已登记的见证族。推断检查不使用见证族，其保证不受登记遗漏影响（W1），但它不替组合检查兜底（W2）。",
              "- 遗漏的见证是随机选的，只代表“登记遗漏”这一种不完整；登记者没有想到的推导关系（OULAD 的 14 次违规）不在本实验范围内。",
              "- 效用差为正：登记不完整时组合检查拦下的回应变少。这部分效用伴随着组合违规，不是方法的收益。",
              "- 不得据此给出真实课程中见证遗漏的比例。"]
    open(dst, "w", encoding="utf8").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main(*sys.argv[1:])
