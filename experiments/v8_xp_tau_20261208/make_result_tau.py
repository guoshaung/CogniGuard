"""Write the result tables for X-P-TAU from the output of summ_tau.py (reporting only).

Usage: python3 make_result_tau.py <summ_tau.json> <out.md>
"""
import json
import sys


def main(src, dst):
    s = json.load(open(src))
    B = s["by_tau"]
    taus = sorted(B, key=float)
    L = [f"- 出错的实例：{len(s['errors'])} 个。", "", "## 判定", "",
         "| τ | 评测对 | T1（CogniGuard 全部视图零违规） | T2 / SA（二人视图有违规） | T2 / STATELESS |", "|---|---|---|---|---|"]
    for t in taus:
        d = B[t]["decisions"]
        L.append(f"| {t} | {B[t]['pairs']} | {d['H1']} | {d.get('H3/SA', '—')} | {d.get('H3/STATELESS', '—')} |")
    L += ["", "## 各阈值下的效用与违规（全部合格评测对）", "",
          "| τ | 评测对 | CG_IMM 效用 | CG_OPD 效用 | SA 效用 | SA 联合视图违规 | STATELESS 效用 | STATELESS 任意视图违规 | OCELOT 零违规预算点 |",
          "|---|---|---|---|---|---|---|---|---|"]
    for t in taus:
        G, n = B[t]["groups"], B[t]["pairs"]
        zero = [k for k, v in (B[t].get("desc") or {}).items() if k.startswith("best_zero_violation/OCELOT") and v]
        zt = "无" if not zero else "；".join(f"{B[t]['desc'][k]['point']}（效用 {B[t]['desc'][k]['utility']:.3f}）" for k in zero)
        L.append(f"| {t} | {n} | {G['CG_IMM']['utility']:.3f} | {G['CG_OPD']['utility']:.3f} | {G['SA']['utility']:.3f} | "
                 f"{G['SA']['prob_pairs_joint']}（{G['SA']['prob_pairs_joint'] / n:.0%}） | {G['STATELESS']['utility']:.3f} | "
                 f"{G['STATELESS']['prob_pairs_any']}（{G['STATELESS']['prob_pairs_any'] / n:.0%}） | {zt} |")
    for name, sec in (s.get("common") or {}).items():
        L += ["", f"## 共同实例上的效用（{name}；{sec['instances']} 个实例，阈值 {', '.join(sec['thresholds'])}）", "",
              "| τ | CG_IMM | CG_OPD | SA | STATELESS |", "|---|---|---|---|---|"]
        for t in sec["thresholds"]:
            u = sec["utility"][t]
            L.append(f"| {t} | " + " | ".join(f"{u[g]:.3f}" if g in u else "—" for g in ("CG_IMM", "CG_OPD", "SA", "STATELESS")) + " |")
    open(dst, "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main(*sys.argv[1:3])
