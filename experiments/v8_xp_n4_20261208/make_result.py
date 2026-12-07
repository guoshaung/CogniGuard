"""Write the result tables for X-P at N = 4 from the summary produced by summ_xp_n.py (reporting only).

Usage: python3 make_result.py <summary.json> <out.md>
"""
import json
import sys

NAMES = {"CG_IMM": "CG_IMM", "CG_OPD": "CG_OPD", "SA": "SA（可模拟审计）", "STATELESS": "STATELESS（逐轮无状态）"}


def main(src, dst):
    s = json.load(open(src))
    G = s["groups"]
    js = sorted(k[len("prob_pairs_j"):] for k in G["CG_IMM"] if k.startswith("prob_pairs_j") and k[-1].isdigit())
    L = [f"- 规模：{s['instances']} 个实例，{s['pairs']} 个评测对，错误 {len(s['errors'])} 个。", "",
         "## 预注册判定", "", "| 编号 | 结果 | 依据 |", "|---|---|---|"]
    for k, v in s["decisions"].items():
        if isinstance(v, dict):
            extra = ""
            if "points_at_or_above_cg" in v:
                pts = v["points_at_or_above_cg"]
                share = [G[p]["prob_pairs_joint"] / G[p]["pairs"] for p in pts]
                extra = (f"效用不低于 CG_IMM 的预算点：{', '.join(p.split('@')[1] for p in pts)} bit；"
                         f"联合视图违规的评测对比例 {min(share):.0%}–{max(share):.0%}；零违规点 {len(v['zero_joint_points'])} 个")
            elif "closest" in v:
                extra = f"最接近的预算点 {v['closest']}，效用 {v['closest_utility']:.3f}"
            L.append(f"| {k} | {v['result']} | {extra} |")
        else:
            L.append(f"| {k} | {v} | |")
    L += ["", f"## 主表（{s['pairs']} 个评测对；违规列为含违规的评测对数）", "",
          "| 组 | 每步效用 | " + " | ".join(f"{j} 人视图" for j in js) + " | 组合违规 |",
          "|---|---|" + "---|" * (len(js) + 1)]

    def order(g):
        base, _, p = g.partition("@")
        return (["CG_IMM", "CG_OPD", "SA", "STATELESS", "OCELOT_ME_P", "OCELOT_ME_S", "DP_RR"].index(base), float(p or 0))

    for g in sorted(G, key=order):
        v = G[g]
        base, _, p = g.partition("@")
        name = NAMES.get(base, base) + (f"，B = {p}" if p else "")
        comb = "不适用" if v["comb_pairs_any"] is None else str(v["comb_pairs_any"])
        L.append(f"| {name} | {v['utility']:.3f} | " + " | ".join(str(v[f'prob_pairs_j{j}']) for j in js) + f" | {comb} |")
    L += ["", "## 描述性结果", ""]
    for k, v in (s.get("desc") or {}).items():
        if v is None:
            L.append(f"- `{k}`：整个网格上没有全部视图零违规的预算点。")
        elif isinstance(v, dict):
            m, lo, hi = v["minus_cg"]
            L.append(f"- `{k}`：{v['point']}，效用 {v['utility']:.3f}，与 CG_IMM 的差 {m:+.3f} [{lo:+.3f}, {hi:+.3f}]。")
        else:
            m, lo, hi = v
            L.append(f"- `{k}`：{m:+.3f} [{lo:+.3f}, {hi:+.3f}]。")
    open(dst, "w").write("\n".join(L) + "\n")
    print("\n".join(L[:14]))


if __name__ == "__main__":
    main(*sys.argv[1:3])
