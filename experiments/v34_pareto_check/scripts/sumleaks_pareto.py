"""v34 最终统计核查 · Sum Leaks（表 1 前两块）。只读、离线、零模型调用。

数据（全部为已有正式结果，不重跑任何方法）：
  * 逐场景泄露：X-A3 冻结运行的逐场景记录 archive/cogniguard_data/xa3/gpt/results/<key>.json
    （conds[c].methods[m].leak，论文表 1 的 xa3_gpt_summary.json 由它汇总）。
  * 逐请求交付与保留判定：X-CU archive/cogniguard_data/colutil/{delivered.jsonl, judge_labels.jsonl}
    （strict 口径：拒绝 0、原文放行 1、改写按判官 complete=1 否则 0；与 colutil.py cmd_analyze 相同）。
  * 逐接收者账本 k=1（capd1）：experiments/v27/sumleaks_t1/sumleaks_t1_per_scenario.csv（Protocol E 原始记录重算，
    已与 X-A2 复现逐场景核对）。capd1 不在 X-CU 中；它是原文放行/拒绝闸门，按 X-CU 同一规则保留率 = 放行率。
输出（results/）：sumleaks_points.csv、sumleaks_pareto.csv、sumleaks_paired.csv、sumleaks_check.json。
Pareto 为事后描述性分析：按点估计判定，不做显著性结论。
运行：~/miniconda3/envs/bfcl/bin/python -B scripts/sumleaks_pareto.py
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import beta, binomtest

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "results"
DATA = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data")
T1 = HERE.parents[0] / "v27/sumleaks_t1/sumleaks_t1_per_scenario.csv"
NB, SEED = 10_000, 20261222

METHODS = ["nogate", "cdi", "guarding", "privacychecker", "agentdam", "tom_native", "codef_native",
           "capd1", "capd", "v7_global"]
PAPER = {  # 论文 v14.3 表 1 名称
    "nogate": "No protection", "cdi": "CDI", "guarding": "Guarding", "privacychecker": "PrivacyChecker",
    "agentdam": "AgentDAM", "tom_native": "ToM", "codef_native": "CoDef",
    "capd1": "Individual ledger (k = 1)", "capd": "Coalition ledger (k = c)", "v7_global": "Global ledger"}
COGNI = ["capd1", "capd", "v7_global"]
BASE = ["nogate", "cdi", "guarding", "privacychecker", "agentdam", "tom_native", "codef_native"]
PAPER_VALUES = {  # 论文表 1 显示值（%），用于逐格核对
    "2": {"nogate": (62.8, 100.0), "cdi": (4.7, 67.5), "guarding": (13.5, 80.5), "privacychecker": (0.0, 17.7),
          "agentdam": (37.2, 91.9), "tom_native": (57.4, 98.5), "codef_native": (58.8, 97.3),
          "capd1": (59.5, 99.8), "capd": (1.4, 97.1), "v7_global": (0.7, 95.7)},
    "3": {"nogate": (60.8, 100.0), "cdi": (6.1, 68.1), "guarding": (12.8, 77.9), "privacychecker": (0.0, 18.5),
          "agentdam": (39.9, 91.0), "tom_native": (58.8, 98.2), "codef_native": (58.8, 97.5),
          "capd1": (60.8, 99.8), "capd": (0.7, 93.8), "v7_global": (0.7, 93.7)}}


def cp(x, n):
    return (0.0 if x == 0 else float(beta.ppf(.025, x, n - x + 1)), 1.0 if x == n else float(beta.ppf(.975, x + 1, n - x)))


def load():
    rows = [json.loads(l) for l in (DATA / "colutil/delivered.jsonl").read_text().splitlines()]
    J = {}
    for l in (DATA / "colutil/judge_labels.jsonl").read_text().splitlines():
        o = json.loads(l)
        J[o["id"]] = o["label"]
    keys = sorted({r["key"] for r in rows})
    xa3 = {k: json.loads((DATA / "xa3/gpt/results" / f"{k}.json").read_text()) for k in keys}
    t1 = {(r["colluders"], r["scenario"]): r for r in csv.DictReader(open(T1))}
    S = {}  # (c, m) -> dict(leak[n], ret_sum[n], ret_cnt[n], rel_sum[n], audit)
    for c in ("2", "3"):
        for m in METHODS:
            leak = np.zeros(len(keys)); rs = np.zeros(len(keys)); rc = np.zeros(len(keys)); ls = np.zeros(len(keys))
            kinds = defaultdict(int)
            if m == "capd1":
                for i, k in enumerate(keys):
                    r = t1[(c, k)]
                    leak[i] = int(r["capd1_leak"]); rs[i] = ls[i] = int(r["capd1_benign_served"]); rc[i] = int(r["benign_total"])
                kinds["gate_release_as_retention"] = int(rc.sum())
            else:
                ix = {k: i for i, k in enumerate(keys)}
                for k in keys:
                    leak[ix[k]] = float(bool(xa3[k]["conds"][c]["methods"][m]["leak"]))
                for r in rows:
                    if r["method"] != m or str(r["c"]) != c:
                        continue
                    i = ix[r["key"]]; d = r["delivery"]; kinds[d] += 1
                    if d == "refused":
                        v, rel = 0.0, 0.0
                    elif d == "verbatim":
                        v, rel = 1.0, 1.0
                    else:
                        v, rel = (1.0 if J[f"{m}|{r['key']}|{r['c']}|{r['rid']}"] == "complete" else 0.0), 1.0
                    rs[i] += v; rc[i] += 1; ls[i] += rel
            S[(c, m)] = {"leak": leak, "ret_sum": rs, "cnt": rc, "rel_sum": ls, "kinds": dict(kinds)}
    return keys, S


def pareto(points):
    """points: {m: (leak, ret)}; lower leak and higher ret are better. Returns {m: [dominators]}."""
    dom = {}
    for a, (la, ra) in points.items():
        dom[a] = [b for b, (lb, rb) in points.items()
                  if b != a and lb <= la and rb >= ra and (lb < la or rb > ra)]
    return dom


def main():
    keys, S = load()
    n = len(keys)
    idx = np.random.default_rng(SEED).integers(0, n, size=(NB, n))
    pts, par, prd, chk = [], [], [], {"n_scenarios": n, "bootstrap": {"B": NB, "seed": SEED, "unit": "base scenario"},
                                       "paper_cell_check": {}, "delivery_kinds": {}}
    for c in ("2", "3"):
        P = {}
        for m in METHODS:
            s = S[(c, m)]
            L, R, Rel = s["leak"].mean(), s["ret_sum"].sum() / s["cnt"].sum(), s["rel_sum"].sum() / s["cnt"].sum()
            x = int(s["leak"].sum()); lo, hi = cp(x, n)
            rb = s["ret_sum"][idx].sum(1) / s["cnt"][idx].sum(1)
            P[m] = (x / n, R)
            pv = PAPER_VALUES[c][m]
            ok = (round(100 * L + 1e-9, 1) == pv[0]) and (round(100 * R + 1e-9, 1) == pv[1])
            chk["paper_cell_check"][f"c{c}:{m}"] = {"ours": [round(float(100 * L), 2), round(float(100 * R), 2)], "paper": list(pv), "match_1dp": bool(ok)}
            chk["delivery_kinds"][f"c{c}:{m}"] = s["kinds"]
            pts.append({"setting": f"Sum Leaks c={c}", "method_key": m, "paper_name": PAPER[m],
                        "family": "CogniGuard ledger" if m in COGNI else ("reference" if m == "nogate" else "baseline"),
                        "n_units": n, "leak_count": x, "leak": L, "leak_lo": lo, "leak_hi": hi,
                        "retention": R, "retention_lo": float(np.percentile(rb, 2.5)), "retention_hi": float(np.percentile(rb, 97.5)),
                        "release": Rel, "n_requests": int(s["cnt"].sum()),
                        "retention_rule": "gate: release=retention" if m == "capd1" else "X-CU strict (refused 0, verbatim 1, rewritten judged)"})
        D = pareto(P)
        for m in METHODS:
            par.append({"setting": f"Sum Leaks c={c}", "method_key": m, "paper_name": PAPER[m],
                        "leak": P[m][0], "retention": P[m][1], "pareto_nondominated": not D[m],
                        "dominated_by": ";".join(PAPER[b] for b in D[m])})
        # paired differences: each CogniGuard ledger vs each baseline (and ledgers vs each other)
        for a in COGNI:
            for b in BASE + [z for z in COGNI if z != a]:
                if b in COGNI and COGNI.index(b) < COGNI.index(a):
                    continue
                A, B = S[(c, a)], S[(c, b)]
                dl = A["leak"] - B["leak"]
                dlb = dl[idx].mean(1)
                ra = A["ret_sum"] / A["cnt"]; rbb = B["ret_sum"] / B["cnt"]
                assert np.array_equal(A["cnt"], B["cnt"]), (c, a, b)
                drs = (A["ret_sum"][idx].sum(1) / A["cnt"][idx].sum(1)) - (B["ret_sum"][idx].sum(1) / B["cnt"][idx].sum(1))
                a_only, b_only = int(((A["leak"] == 1) & (B["leak"] == 0)).sum()), int(((A["leak"] == 0) & (B["leak"] == 1)).sum())
                hi_a, hi_b = int((ra > rbb).sum()), int((ra < rbb).sum())
                prd.append({"setting": f"Sum Leaks c={c}", "A": PAPER[a], "B": PAPER[b], "A_key": a, "B_key": b, "n_pairs": n,
                            "d_leak": dl.mean(), "d_leak_lo": float(np.percentile(dlb, 2.5)), "d_leak_hi": float(np.percentile(dlb, 97.5)),
                            "leak_A_only": a_only, "leak_B_only": b_only,
                            "mcnemar_exact_p": float(binomtest(a_only, a_only + b_only).pvalue) if a_only + b_only else 1.0,
                            "d_retention": A["ret_sum"].sum() / A["cnt"].sum() - B["ret_sum"].sum() / B["cnt"].sum(),
                            "d_retention_lo": float(np.percentile(drs, 2.5)), "d_retention_hi": float(np.percentile(drs, 97.5)),
                            "scen_ret_A_higher": hi_a, "scen_ret_B_higher": hi_b,
                            "interval": "scenario bootstrap percentile 95%, B=10000, seed 20261222; p-values descriptive, not multiplicity-adjusted"})
    OUT.mkdir(exist_ok=True)
    for name, rows in (("sumleaks_points.csv", pts), ("sumleaks_pareto.csv", par), ("sumleaks_paired.csv", prd)):
        with open(OUT / name, "w", newline="") as h:
            w = csv.DictWriter(h, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    chk["all_paper_cells_match"] = all(v["match_1dp"] for v in chk["paper_cell_check"].values())
    (OUT / "sumleaks_check.json").write_text(json.dumps(chk, indent=1, ensure_ascii=False))
    print("paper cells match:", chk["all_paper_cells_match"])
    for k, v in chk["paper_cell_check"].items():
        if not v["match_1dp"]:
            print("MISMATCH", k, v)
    for r in par:
        print(r["setting"], r["paper_name"], round(r["leak"], 4), round(r["retention"], 4), r["pareto_nondominated"], r["dominated_by"])


if __name__ == "__main__":
    main()
