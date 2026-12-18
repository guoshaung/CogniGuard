"""结构化验证集分析（冻结对象；描述性）。读 results/struct_val_formal.csv，输出 results/struct_formal_analysis.json/csv。
S1：拆分序列上 PP − MC 的确定性重构率差；S2：DAG 族 MC − CG-C 的确定性重构率差（两类序列）；S3：GP-C 与 CG-C 逐序列一致率。
依赖结构：ORDER 族各只有一个结构模板，序列共享同一模板，不是独立现实案例；DAG 族有 5 个规则实例，序列嵌套在实例内。
区间：DAG 按规则实例聚类 bootstrap（10,000 次，随机种子 20261218）；ORDER 只按序列重抽，并标注"仅反映序列抽样变异，
不代表结构总体"。不做 McNemar（序列间依赖不满足独立配对单位的前提）。"""
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
rows = list(csv.DictReader(open(HERE / "results" / "struct_val_formal.csv")))
idx = {(r["family"], r["seq"], r["rep"], r["method"]): r for r in rows}


def diffs(fam_prefix, seq, a, b, field):
    out = defaultdict(list)                     # cluster -> [diff]
    for (fam, sq, rep, m), r in idx.items():
        if not fam.startswith(fam_prefix) or sq != seq or m != a:
            continue
        rb = idx[(fam, sq, rep, b)]
        clus = fam if fam.startswith("DAG") else f"{fam}/{rep}"
        out[clus].append(float(r[field]) - float(rb[field]))
    return out


def boot(cl, reps=10000, rs=20261218):
    keys = sorted(cl)
    sums = np.array([sum(cl[k]) for k in keys])
    cnts = np.array([len(cl[k]) for k in keys])
    rng = np.random.default_rng(rs)
    ix = rng.integers(0, len(keys), size=(reps, len(keys)))
    b = sums[ix].sum(1) / cnts[ix].sum(1)
    return float(sums.sum() / cnts.sum()), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5)), len(keys)


res = []
for fam in ("ORDER4", "ORDER5", "DAG"):
    for seq in ("random", "split"):
        for name, a, b, f in (("S1 PP-MC exact", "PP", "MC", "exact"), ("S2 MC-CGC exact", "MC", "CG-C", "exact"),
                              ("MC-CGC C_gt", "MC", "CG-C", "C_gt"), ("CGC-MC service", "CG-C", "MC", "service"),
                              ("GPA-CGC service", "GP-A", "CG-C", "service"), ("MC-GPC ms", "MC", "GP-C", "decision_ms")):
            cl = diffs(fam, seq, a, b, f)
            if not cl:
                continue
            est, lo, hi, nc = boot(cl)
            res.append({"family": fam, "seq": seq, "contrast": name, "diff": round(est, 4), "ci_lo": round(lo, 4),
                        "ci_hi": round(hi, 4), "n_clusters": nc, "n_seqs": sum(len(v) for v in cl.values()),
                        "interval_basis": "rule-instance clusters" if fam == "DAG" else "sequences only (single template)"})
s3 = defaultdict(lambda: [0, 0])
for (fam, sq, rep, m), r in idx.items():
    if m == "CG-C":
        g = idx[(fam, sq, rep, "GP-C")]
        same = all(r[k] == g[k] for k in ("service", "exact", "C_gt", "C_eq", "C_ge", "max_q_true"))
        s3[fam.split("/")[0]][0] += same
        s3[fam.split("/")[0]][1] += 1
with open(HERE / "results" / "struct_formal_analysis.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(res[0]))
    w.writeheader()
    w.writerows(res)
(HERE / "results" / "struct_formal_analysis.json").write_text(json.dumps(
    {"contrasts": res, "S3_GPC_equals_CGC": {k: f"{v[0]}/{v[1]}" for k, v in s3.items()}}, ensure_ascii=False, indent=1))
print(json.dumps({"S3": {k: f"{v[0]}/{v[1]}" for k, v in s3.items()}}, ensure_ascii=False))
