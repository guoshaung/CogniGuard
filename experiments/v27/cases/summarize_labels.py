"""汇总 results/recheck_labels.jsonl：§2.3 复核表（NEW 200）与 D3 标签分布（V25 50、NEW 200），打印 markdown，
并写 results/recheck_summary.json。只读结果文件与 v26 dev_results.jsonl。

    /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B experiments/v27/cases/summarize_labels.py
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json  # noqa: E402
from collections import Counter, defaultdict  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
RECS = [json.loads(x) for x in (HERE / "results" / "recheck_labels.jsonl").read_text().splitlines()]
DEV = {json.dumps(r["spec"]): r for r in (json.loads(x) for x in
       (EXP / "v26_algo" / "impl" / "results" / "dev_results.jsonl").read_text().splitlines())}
OUT = {}


def unit(r):
    """structural evidence unit: L1 -> asset, L2 -> template, others -> name."""
    if r["layer"] == "L1":
        return ("L1", r["asset"])
    if r["layer"] == "L2":
        return ("L2", r["template"])
    return (r["layer"], r["name"])


def short(n):
    return n.split("/")[-2] + "/" + n.split("/")[-1] if n.count("/") >= 2 else n


def recheck():
    N = sorted([r for r in RECS if r["set"] == "NEW"], key=lambda r: r["spec"][1])
    assert len(N) == 200
    print("## 任务 1：§2.3 复核（NEW 200，σ = v2 除另注）\n")
    eq = sum(all(r["algos_eq_fengine"].values()) for r in N)
    print(f"- v26 algos 的 K1 / P / J1 最终树与 v23 fengine 同控制器运行逐项相同：{eq}/200 个实例（各 2 个选择规则 × 3 个模式）\n")
    res = {}
    print("| 选择规则 | σ | 前提成立 | 其中 K-only 不安全 / P-only 后验违规 | S4 | S4 实例 | S5 | S5 实例 | S5 知识侧质量合计 | 与 dev_results 逐实例一致 |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for tag, dk in (("IMM", "KM1-IMM"), ("OPD", "KM1-OPD")):
        for sig in ("v1", "v2"):
            xs = [r["paired"][tag][sig] for r in N]
            prem = sum(x["premise"] for x in xs)
            nK = sum(not x["premK"] for x in xs)
            nP = sum(not x["premP"] for x in xs)
            s4 = [r["name"] for r in N if r["paired"][tag][sig]["S4"]]
            s5 = [r["name"] for r in N if r["paired"][tag][sig]["S5"]]
            mk = sum((F(r["paired"][tag][sig]["S5_K_mass"]) for r in N), F(0))
            agree = sum(1 for r in N if (bool(DEV[json.dumps(r["spec"])]["s4s5"][f"{dk}|{sig}"]["premise"]),
                                          bool(DEV[json.dumps(r["spec"])]["s4s5"][f"{dk}|{sig}"]["S4"]),
                                          bool(DEV[json.dumps(r["spec"])]["s4s5"][f"{dk}|{sig}"]["S5"]),
                                          F(DEV[json.dumps(r["spec"])]["s4s5"][f"{dk}|{sig}"]["S5_K_mass"]))
                        == (r["paired"][tag][sig]["premise"], r["paired"][tag][sig]["S4"],
                            r["paired"][tag][sig]["S5"], F(r["paired"][tag][sig]["S5_K_mass"])))
            res[f"{dk}|{sig}"] = {"premise": prem, "K_unsafe": nK, "P_unsafe": nP, "S4": s4, "S5": s5,
                                  "S5_K_mass": str(mk), "agree_dev": agree}
            print(f"| {tag} | {sig} | {prem}/200 | {nK} / {nP} | {len(s4)} | {', '.join(map(short, s4)) or '—'} | "
                  f"{len(s5)} | {', '.join(map(short, s5)) or '—'} | {float(mk):.3f} | {agree}/200 |")
    # S5 structural units
    for tag in ("IMM", "OPD"):
        s5 = [r for r in N if r["paired"][tag]["v2"]["S5"]]
        print(f"\n- KM1-{tag} 的 S5（σ = v2）按结构单元：{dict(Counter(unit(r) for r in s5))}")
    # common denominator supplement
    print("\n### 补充：共同分母（全部 200 个实例）\n")
    print("| 选择规则 | J1 有 KM-v2 违规 | 其中事件全部也出现在 P-only | 有事件也出现在 K-only | 有新事件（S5） | 前提成立且违规（S4） | S4 / 200 | S5 / 200 | S4 / 前提 |")
    print("|---|---|---|---|---|---|---|---|---|")
    cd = {}
    for tag in ("IMM", "OPD"):
        xs = [(r, r["paired"][tag]["v2"]) for r in N]
        viol = [(r, x) for r, x in xs if x["J_events"] > 0]
        allP = sum(1 for _, x in viol if x["J_events_in_P"] == x["J_events"])
        anyK = sum(1 for _, x in viol if x["J_events_in_K"] > 0)
        new = sum(1 for _, x in viol if x["J_events_new"] > 0)
        s4 = sum(x["S4"] for _, x in xs)
        s5 = sum(x["S5"] for _, x in xs)
        prem = sum(x["premise"] for _, x in xs)
        cd[tag] = {"J_viol": len(viol), "all_in_P": allP, "any_in_K": anyK, "new": new, "S4": s4, "S5": s5,
                   "premise": prem}
        print(f"| {tag} | {len(viol)} | {allP} | {anyK} | {new} | {s4} | {s4 / 200:.3f} | {s5 / 200:.3f} | "
              f"{s4}/{prem} = {s4 / prem:.3f} |")
    # unpaired (v25 pilot style)
    xs = [r["unpaired_OPD_vs_IMMcomp"]["v2"] for r in N]
    s5u = [r["name"] for r in N if r["unpaired_OPD_vs_IMMcomp"]["v2"]["S5"]]
    s4u = [r["name"] for r in N if r["unpaired_OPD_vs_IMMcomp"]["v2"]["S4"]]
    print(f"\n- 不配对口径（J1-OPD 对 K1-IMM、P-IMM，v25 PILOT 的做法）：前提 {sum(x['premise'] for x in xs)}/200，"
          f"S4 {len(s4u)}，S5 {len(s5u)}（{', '.join(map(short, s5u))}）")
    # J1 tree identical to P-only tree for the 3 S4 instances?
    OUT["recheck"] = {"paired": res, "common_denominator": cd, "unpaired_S5": s5u, "unpaired_S4": s4u,
                      "algos_eq_fengine": eq}


def d3():
    print("\n## 任务 3：D3 决策信道风险标签\n")
    out = {}
    for setname in ("V25", "NEW"):
        rs = [r for r in RECS if r["set"] == setname]
        print(f"\n### {setname}（{len(rs)} 个实例）\n")
        print("| S 类（生成器） | 实例 | D3-S | (a) 隐私绑定 | (b) S 切分钉死 | D3-P\\|IMM | D3-P\\|OPD | P-only\\|IMM 有任何 KM-v2 违规 |")
        print("|---|---|---|---|---|---|---|---|")
        tab = {}
        for cl in ("S0", "S1", "S2", "S3", None):
            g = [r for r in rs if r["class"] == cl]
            if not g:
                continue
            row = (len(g), sum(r["D3S"]["D3S"] for r in g), sum(r["D3S"]["a_any"] for r in g),
                   sum(r["D3S"]["b_any"] for r in g), sum(r["D3P"]["IMM"]["D3P"] for r in g),
                   sum(r["D3P"]["OPD"]["D3P"] for r in g), sum(r["D3P"]["IMM"]["P_km2_any"] for r in g))
            tab[str(cl)] = row
            print(f"| {cl} | " + " | ".join(map(str, row)) + " |")
        tot = (len(rs), sum(r["D3S"]["D3S"] for r in rs), sum(r["D3S"]["a_any"] for r in rs),
               sum(r["D3S"]["b_any"] for r in rs), sum(r["D3P"]["IMM"]["D3P"] for r in rs),
               sum(r["D3P"]["OPD"]["D3P"] for r in rs), sum(r["D3P"]["IMM"]["P_km2_any"] for r in rs))
        print("| 合计 | " + " | ".join(map(str, tot)) + " |")
        # by structural unit
        byu = defaultdict(lambda: [0, 0, 0])
        for r in rs:
            u = unit(r)
            byu[u][0] += 1
            byu[u][1] += r["D3S"]["D3S"]
            byu[u][2] += r["D3P"]["IMM"]["D3P"]
        print("\n按结构单元（实例 / D3-S / D3-P|IMM）：" + "；".join(f"{u[1] if u[0] in ('L1', 'L2') else u[1]} {v[0]}/{v[1]}/{v[2]}"
                                                          for u, v in sorted(byu.items())))
        # cross: D3S x D3P
        c = Counter((r["D3S"]["D3S"], r["D3P"]["IMM"]["D3P"]) for r in rs)
        print(f"\nD3-S × D3-P|IMM：(1,1) {c[(True, True)]}，(1,0) {c[(True, False)]}，(0,1) {c[(False, True)]}，(0,0) {c[(False, False)]}")
        # association with outcomes of the evaluated methods (descriptive only)
        ass = {}
        for lab, f in (("D3-S", lambda r: r["D3S"]["D3S"]), ("D3-P|IMM", lambda r: r["D3P"]["IMM"]["D3P"])):
            for val in (True, False):
                g = [r for r in rs if f(r) == val]
                jv = sum(F(r["runs"]["IMM.joint"]["km2_mass"]) > 0 for r in g)
                jdec = sum(r["runs"]["IMM.joint"]["n_dec_branches"] > 0 for r in g)
                s4 = sum(r["paired"]["IMM"]["v2"]["S4"] for r in g)
                prem = sum(r["paired"]["IMM"]["v2"]["premise"] for r in g)
                ass[f"{lab}={int(val)}"] = (len(g), jv, jdec, prem, s4)
        print("\n| 标签 | 实例 | KM1-IMM 有 KM-v2 违规 | KM1-IMM 有决策型违规分支 | S4 前提成立 | S4 |\n|---|---|---|---|---|---|")
        for k, v in ass.items():
            print(f"| {k} | " + " | ".join(map(str, v)) + " |")
        out[setname] = {"by_class": tab, "total": tot, "D3SxD3P": {str(k): v for k, v in c.items()},
                        "assoc": ass, "by_unit": {repr(k): v for k, v in byu.items()}}
        # the S4 instances
        s4n = [(r["name"], r["D3S"]["D3S"], r["D3P"]["IMM"]["D3P"]) for r in rs if r["paired"]["IMM"]["v2"]["S4"]]
        print(f"\nS4（KM1-IMM, σ = v2）实例的标签 (名称, D3-S, D3-P|IMM)：{s4n}")
        out[setname]["S4_labels"] = s4n
    OUT["D3"] = out


if __name__ == "__main__":
    recheck()
    d3()
    (HERE / "results" / "recheck_summary.json").write_text(json.dumps(OUT, ensure_ascii=False, indent=1, default=str))
