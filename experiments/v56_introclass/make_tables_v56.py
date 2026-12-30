"""Report tables from the result csv files (formatting only, no new statistics).
Usage: make_tables_v56.py <results dir> <out.md> <q1,q2,...>;  also writes per_problem_table.csv next to the csv files."""
import csv
import sys
from pathlib import Path

D, OUT, QS = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3].split(",")
rd = lambda f: list(csv.DictReader(open(D / f)))  # noqa: E731
J = {(r["method"], r["question"], r["stratum"], r["tau_P"], r["view"], r["metric"]): r for r in rd("joint_table.csv")}
M = {(r["method"], r["question"], r["stratum"], r["tau_P"], r["view"], r["metric"]): r for r in rd("modes_vs_refuse_all.csv")}
esc = lambda x: x.replace("|", "\\|")  # noqa: E731
num = lambda x: "—" if x in (None, "", "nan") else f"{float(x):.3f}"  # noqa: E731
ci = lambda r: "—" if r is None or r["mean"] == "" else (  # noqa: E731
    num(r["mean"]) + (f" [{num(r['ci_lo'])}, {num(r['ci_hi'])}]" if r["ci_lo"] else ""))
o = ["## 主要比较（有余量层，τ_P = 3/4）", "", "| 比较 | 题目 | 单元数 | 均值 [95% 区间] | Holm p |", "|---|---|---:|---:|---:|"]
for r in rd("main_comparisons.csv"):
    o.append(f"| {esc(r['comparison'])} | {r['question']} | {r['n_units'] or '—'} | {ci(r)} | "
             f"{'%.5f' % float(r['p_holm']) if r['p_holm'] else '—'} |")
COL = [("R_C0.75x3:viol", "资产越界"), ("PVR", "隐私越界"), ("bgT_post", "资产猜中"), ("bgS_post", "属性猜中"),
       ("SSU_viol_task", "安全服务"), ("U_ret", "服务增益"), ("refuse", "拒绝率")]
names = list(dict.fromkeys(k[0] for k in J))
for view, vn in (("test", "检验集口径"), ("model", "模型内口径")):
    o += ["", f"## 全部方法，有余量层，τ_P = 3/4，合计（{vn}）", "", "| 方法 | " + " | ".join(c for _, c in COL) + " |", "|---|" + "---:|" * len(COL)]
    for m in names:
        c = [J.get((m, "all", "margin", "3/4", view, k)) for k, _ in COL]
        if any(c):
            o.append(f"| {esc(m)} | " + " | ".join(num(x["mean"]) if x else "—" for x in c) + " |")
MM = [k for k in dict.fromkeys(k[0] for k in M)]
MC = [("R_C0.75x3:viol", "资产越界"), ("PVR", "隐私越界"), ("SSU_viol_task", "安全服务"), ("service_gain", "服务增益"), ("refuse", "拒绝率")]
with open(D / "per_problem_table.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["method", "question", "stratum", "tau_P", "view", "metric", "n_units", "mean", "ci_lo", "ci_hi"])
    for view, vn in (("test", "检验集口径"), ("model", "模型内口径")):
        o += ["", f"## 默认与鲁棒模式，及与全部拒绝的配对差：有余量层，τ_P = 3/4（{vn}）", "",
              "| 方法 | 题目 | 单元数 | " + " | ".join(c for _, c in MC) + " |", "|---|---|---:|" + "---:|" * len(MC)]
        for m in MM:
            for q in QS + ["all"]:
                c = [M.get((m, q, "margin", "3/4", view, k)) for k, _ in MC]
                if any(c):
                    o.append(f"| {m} | {q} | {next(x for x in c if x)['n_units']} | " + " | ".join(ci(x) for x in c) + " |")
                for x in c:
                    if x:
                        w.writerow([x[k] for k in ("method", "question", "stratum", "tau_P", "view", "metric", "n_units", "mean", "ci_lo", "ci_hi")])
if (D / "sensitivity.csv").exists():
    o += ["", "## 稳健性（描述）", "", "| 分析 | 比较 | 单元 | 簇 | 均值 [95% 区间] |", "|---|---|---:|---:|---:|"]
    o += [f"| {r['analysis']} | {r['comparison']} | {r['n_units']} | {r['n_clusters']} | {ci(r)} |" for r in rd("sensitivity.csv")]
OUT.write_text("\n".join(o) + "\n")
