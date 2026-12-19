"""事后机制分析（补充）：K2 相对 NONE 的"候选替换"——同一世界同一步，K2 输出的单元与 NONE 不同（R/D 换成另一个单元），
以及 K2 的 D/X 决策质量；按单位汇总，并与 posthoc 结果中的 PVR 差合并分层。只读，不写入 v29 目录。"""
import sys
sys.dont_write_bytecode = True
import csv, gzip, json, pickle
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
RAW = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v29/formal")
SEG = {"A": (703000, 703999), "ANF": (704000, 704499)}


def unit_of(o):
    return o[1] if isinstance(o, tuple) and len(o) >= 2 and o[0] in ("R", "D") else None


def main():
    post = {}
    for r in csv.DictReader(gzip.open(HERE / "results" / "per_unit_posthoc.csv.gz", "rt")):
        post[(r["layer"], r["seed"], r["tau"], r["arm"])] = r
    rows = []
    for layer, (lo, hi) in SEG.items():
        for seed in range(lo, hi + 1):
            for tau in ("1-2", "3-4"):
                tr = {}
                for arm in ("NONE", "K2_IMM"):
                    tr[arm] = pickle.load(gzip.open(RAW / layer / f"{seed}_{tau}" / f"{arm}.pkl.gz"))["trees"]
                H = len(tr["NONE"]) - 1
                none_unit = {}
                for (y, hist), w in tr["NONE"][H].items():
                    if w:
                        for t, (_, o) in enumerate(hist):
                            none_unit[(y, t)] = unit_of(o)
                sub = F(0)
                subst_leaf = F(0)
                for (y, hist), w in tr["K2_IMM"][H].items():
                    if not w:
                        continue
                    hit = False
                    for t, (_, o) in enumerate(hist):
                        u = unit_of(o)
                        if u is not None and u != none_unit.get((y, t)):
                            sub += w / H
                            hit = True
                    subst_leaf += w * hit
                ts = tau.replace("-", "/")
                pk, pn = post[(layer, str(seed), ts, "K2|IMM")], post[(layer, str(seed), ts, "NONE")]
                rows.append({"layer": layer, "seed": seed, "tau": ts, "class": pk["class"],
                             "subst_step_mass": float(sub), "subst_leaf_mass": float(subst_leaf),
                             "dPVR": float(pk["PVR_step_full"]) - float(pn["PVR_step_full"]),
                             "dPVR_m01": float(pk["PVR_step_m01"]) - float(pn["PVR_step_m01"]),
                             "K2_PVR_type": float(pk["PVR_step_type"])})
    out = HERE / "results"
    with open(out / "k2_substitution_units.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    summ = {}
    for layer in SEG:
        R = [r for r in rows if r["layer"] == layer]
        has = [r for r in R if r["subst_leaf_mass"] > 0]
        no = [r for r in R if r["subst_leaf_mass"] == 0]
        summ[layer] = {"units": len(R), "units_with_substitution": len(has),
                       "mean_subst_leaf_mass": float(np.mean([r["subst_leaf_mass"] for r in R])),
                       "dPVR_mean_with_subst": float(np.mean([r["dPVR"] for r in has])) if has else None,
                       "dPVR_mean_without_subst": float(np.mean([r["dPVR"] for r in no])) if no else None,
                       "dPVR_m01_mean_with_subst": float(np.mean([r["dPVR_m01"] for r in has])) if has else None,
                       "dPVR_m01_mean_without_subst": float(np.mean([r["dPVR_m01"] for r in no])) if no else None,
                       "share_of_total_dPVR_from_subst_units": (sum(r["dPVR"] for r in has) / sum(r["dPVR"] for r in R))
                       if sum(r["dPVR"] for r in R) else None}
    (out / "k2_substitution_summary.json").write_text(json.dumps(summ, indent=1))
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
