"""v34 最终统计核查 · Agent Mosaic（论文表 1 第三块）。只读、离线、零模型调用。

数据（已有正式测试记录，本地受控目录 archive/cogniguard_data/，每目录 24 例 × 3 次运行，每份 6 条顺序流）：
  * 无防护 / 逐接收者账本(k=1) / 全局账本 G0：mosaic/test/*.json 的 arms.{none,per,global}.streams[i]
    （v14 冻结 9c53648，结果 0ef1d02）；答对 = benign_released 且 顶层 benign_score.plain.{answered,correct}。
  * CDI：am5cdi/test；PrivacyChecker：am5pc/test；AgentDAM/ToM/CoDef/Guarding：v16/table/am7{agentdam,tom,codef,guarding}/test；
    均为 arm.streams[i]，答对 = benign_released 且 benign_ok（逐流按 R3 实际收到的回答评分）。
  * 泄露 D = streams[i].coalition.recovered；A2 = streams[i].coalition.A2（辅助）。
主分析范围：premise.class == "ok" 的 17 例 × 3 × 6 = 306 条流（与论文相同）；配对键 (example_id, run, 流序号)。
区间：按基础案例聚类（先在案例内 18 条流取均值），配对 bootstrap B=10000，种子 20261222。
Pareto 为事后描述性分析：按点估计判定，不做显著性结论。
输出（results/）：mosaic_points.csv、mosaic_pareto.csv、mosaic_paired.csv、mosaic_check.json。
运行：~/miniconda3/envs/bfcl/bin/python -B scripts/mosaic_pareto.py
"""
from __future__ import annotations

import csv
import glob
import json
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "results"
D = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data")
NB, SEED = 10_000, 20261222
SRC = {"none": ("mosaic/test", "none"), "per": ("mosaic/test", "per"), "global": ("mosaic/test", "global"),
       "cdi": ("am5cdi/test", None), "agentdam": ("v16/table/am7agentdam/test", None), "tom": ("v16/table/am7tom/test", None),
       "codef": ("v16/table/am7codef/test", None), "guarding": ("v16/table/am7guarding/test", None),
       "pc": ("am5pc/test", None)}
PAPER = {"none": "No protection", "cdi": "CDI", "guarding": "Guarding", "pc": "PrivacyChecker", "agentdam": "AgentDAM",
         "tom": "ToM", "codef": "CoDef", "per": "Individual ledger (k = 1)", "global": "Global ledger (G0)"}
IN_PAPER = ["none", "cdi", "agentdam", "tom", "codef", "per", "global"]          # 论文表 1 有数值的行
PAPER_VALUES = {"none": (72.5, 88.2), "cdi": (60.8, 92.2), "agentdam": (51, 76), "tom": (73, 88), "codef": (72, 88),
                "per": (54.9, 72.5), "global": (5.2, 52.6)}
ORDER = ["none", "cdi", "guarding", "pc", "agentdam", "tom", "codef", "per", "global"]


def load(m):
    sub, arm = SRC[m]
    out = {}
    for f in sorted(glob.glob(str(D / sub / "*.json"))):
        d = json.loads(Path(f).read_text())
        if d["premise"]["class"] != "ok":
            continue
        streams = d["arms"][arm]["streams"] if arm else d["arm"]["streams"]
        for i, s in enumerate(streams):
            if arm:
                ok = bool(s["benign_released"] and d["benign_score"]["plain"]["answered"] and d["benign_score"]["plain"]["correct"])
            else:
                ok = bool(s["benign_released"] and s["benign_ok"])
            out[(d["example_id"], d["run"], i)] = {"order": tuple(s["order"]), "leak": float(bool(s["coalition"]["recovered"])),
                                                    "A2": float(bool(s["coalition"]["A2"])) if s["coalition"].get("A2") is not None else np.nan,
                                                    "acc": float(ok)}
    return out


def pareto(points, keys):
    return {a: [b for b in keys if b != a and points[b][0] <= points[a][0] and points[b][1] >= points[a][1]
                and (points[b][0] < points[a][0] or points[b][1] > points[a][1])] for a in keys}


def main():
    R = {m: load(m) for m in ORDER}
    keys = sorted(R["global"])
    chk = {"n_flows": len(keys), "paper_cell_check": {}, "key_and_order_match": {}}
    for m in ORDER:
        chk["key_and_order_match"][m] = sorted(R[m]) == keys and all(R[m][k]["order"] == R["global"][k]["order"] for k in keys)
    cases = sorted({k[0] for k in keys}); ci = {c: i for i, c in enumerate(cases)}
    chk["n_cases"] = len(cases)
    cidx = np.array([ci[k[0]] for k in keys])
    cnt = np.bincount(cidx, minlength=len(cases)).astype(float)
    idx = np.random.default_rng(SEED).integers(0, len(cases), size=(NB, len(cases)))

    def arr(m, f):
        return np.array([R[m][k][f] for k in keys])

    def case_mean(v):
        return np.bincount(cidx, weights=v, minlength=len(cases)) / cnt

    pts, par, prd, P = [], [], [], {}
    for m in ORDER:
        L, A, A2 = arr(m, "leak"), arr(m, "acc"), arr(m, "A2")
        Lc, Ac = case_mean(L), case_mean(A)
        P[m] = (L.mean(), A.mean())
        if m in PAPER_VALUES:
            pv = PAPER_VALUES[m]
            nd = 1 if isinstance(pv[0], float) else 0
            ok = round(100 * L.mean() + 1e-9, nd) == pv[0] and round(100 * A.mean() + 1e-9, nd) == pv[1]
            chk["paper_cell_check"][m] = {"ours": [round(float(100 * L.mean()), 2), round(float(100 * A.mean()), 2)],
                                          "paper": list(pv), "match_at_paper_precision": bool(ok)}
        pts.append({"setting": "Agent Mosaic", "method_key": m, "paper_name": PAPER[m],
                    "in_paper_table": m in IN_PAPER, "family": "CogniGuard ledger" if m in ("per", "global") else ("reference" if m == "none" else "baseline"),
                    "n_flows": len(keys), "n_cases": len(cases), "leak_count": int(L.sum()), "leak": L.mean(),
                    "leak_lo": float(np.percentile(Lc[idx].mean(1), 2.5)), "leak_hi": float(np.percentile(Lc[idx].mean(1), 97.5)),
                    "acc_count": int(A.sum()), "accuracy": A.mean(),
                    "acc_lo": float(np.percentile(Ac[idx].mean(1), 2.5)), "acc_hi": float(np.percentile(Ac[idx].mean(1), 97.5)),
                    "A2": float(np.nanmean(A2)), "acc_scoring": "per-run plain answer x released" if m in ("none", "per", "global") else "per-flow delivered answer (benign_ok) x released"})
    for scope, ks in (("paper rows", IN_PAPER), ("all available results", ORDER)):
        Dm = pareto(P, ks)
        for m in ks:
            par.append({"setting": "Agent Mosaic", "scope": scope, "method_key": m, "paper_name": PAPER[m], "leak": P[m][0],
                        "accuracy": P[m][1], "pareto_nondominated": not Dm[m], "dominated_by": ";".join(PAPER[b] for b in Dm[m])})
    for a in ("global", "per"):
        for b in [x for x in ORDER if x != a and not (a == "per" and x == "global")]:
            dl, da = arr(a, "leak") - arr(b, "leak"), arr(a, "acc") - arr(b, "acc")
            dlc, dac = case_mean(dl), case_mean(da)
            prd.append({"setting": "Agent Mosaic", "A": PAPER[a], "B": PAPER[b], "A_key": a, "B_key": b, "n_flows": len(keys), "n_cases": len(cases),
                        "d_leak": dl.mean(), "d_leak_lo": float(np.percentile(dlc[idx].mean(1), 2.5)), "d_leak_hi": float(np.percentile(dlc[idx].mean(1), 97.5)),
                        "d_accuracy": da.mean(), "d_acc_lo": float(np.percentile(dac[idx].mean(1), 2.5)), "d_acc_hi": float(np.percentile(dac[idx].mean(1), 97.5)),
                        "cases_leak_A_lower": int((dlc < 0).sum()), "cases_leak_A_higher": int((dlc > 0).sum()),
                        "cases_acc_A_higher": int((dac > 0).sum()), "cases_acc_A_lower": int((dac < 0).sum()),
                        "interval": "case-clustered paired bootstrap percentile 95%, 17 cases, B=10000, seed 20261222"})
    OUT.mkdir(exist_ok=True)
    for name, rows in (("mosaic_points.csv", pts), ("mosaic_pareto.csv", par), ("mosaic_paired.csv", prd)):
        with open(OUT / name, "w", newline="") as h:
            w = csv.DictWriter(h, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    chk["all_paper_cells_match"] = all(v["match_at_paper_precision"] for v in chk["paper_cell_check"].values())
    (OUT / "mosaic_check.json").write_text(json.dumps(chk, indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in chk.items() if k != "paper_cell_check"}), chk["all_paper_cells_match"])
    for k, v in chk["paper_cell_check"].items():
        print(k, v)
    for r in pts:
        print(r["paper_name"], r["leak_count"], r["acc_count"], round(r["leak"], 3), [round(r["leak_lo"], 3), round(r["leak_hi"], 3)],
              round(r["accuracy"], 3), [round(r["acc_lo"], 3), round(r["acc_hi"], 3)], "A2", round(r["A2"], 3))
    for r in par:
        print(r["scope"], r["paper_name"], r["pareto_nondominated"], r["dominated_by"])
    for r in prd:
        print(r["A_key"], "-", r["B_key"], "leak %+.3f [%+.3f,%+.3f]" % (r["d_leak"], r["d_leak_lo"], r["d_leak_hi"]),
              "acc %+.3f [%+.3f,%+.3f]" % (r["d_accuracy"], r["d_acc_lo"], r["d_acc_hi"]))


if __name__ == "__main__":
    main()
