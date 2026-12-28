"""Render REPORT_V49_TABLES.md from results/joint_table.csv (aggregates only; written after the formal run, not frozen)."""
import csv, pathlib
HERE = pathlib.Path(__file__).parent
r = list(csv.DictReader(open(HERE / "results/joint_table.csv")))
I = {(x["method"], x["question"], x["stratum"], x["tau_P"], x["view"], x["metric"]): x for x in r}
M = ["NONE", "K2|IMM", "P|IMM", "MOD", "J1|IMM", "J2|IMM", "GP-C", "CG-A", "CG-B", "CG-C", "V41-CG-C",
     "R-CG-C[K=5,r=1/10]", "OCB-match", "SEP-Cert", "SEP-Select", "B4mix-same", "ALLX"]
MET = ["bgT_post", "PVR", "PVR_gt_0.1", "R_C0.75x3:viol", "SSU_viol_task", "SSU_exact_task", "SSU_abs0.9_task",
       "SSU_newge_task", "U_ret", "refuse"]
def f(k):
    x = I.get(k)
    return "—" if not x or x["mean"] == "" else f"{float(x['mean']):.3f}"
out = ["# V49 附表：每题 × 每层 × 每档 τ_P × 两种口径\n",
       "由 `make_tables_v49b.py` 从 `results/joint_table.csv` 生成，只含汇总均值；区间见 CSV。",
       "bgT_post = 资产猜中率；PVR = 隐私越界比例（>0）；PVR_gt_0.1 = 超出 10 个百分点以上；",
       "R_C0.75x3:viol = 越过资产上限 C(3/4,3)；SSU_* = 安全服务四种判定；U_ret = 服务保留；refuse = 拒绝率。\n"]
for v in ["test", "model"]:
    for t in ["3/4", "1/2", "rel"]:
        for q in ["all", "q1", "q2", "q3", "q4"]:
            for s in ["margin", "middle", "none", "all_strata"]:
                x = I.get(("NONE", q, s, t, v, "bgT_post"))
                if not x:
                    continue
                out.append(f"## {v} 口径 / τ_P={t} / {q} / {s}（n={x['n_units']}，平均隐藏状态 {x['mean_hidden_states']}）\n")
                out.append("| 方法 | " + " | ".join(MET) + " |")
                out.append("|" + "---|" * (len(MET) + 1))
                for m in M:
                    out.append(f"| {m} | " + " | ".join(f((m, q, s, t, v, mm)) for mm in MET) + " |")
                d = I.get(("CG-C minus NONE", q, s, t, v, "bgS_post_diff"))
                if d and d["mean"]:
                    out.append(f"\n属性猜中率配对差 CG-C − NONE：{float(d['mean']):.3f} "
                               f"[{float(d['ci_lo']):.3f}, {float(d['ci_hi']):.3f}]")
                out.append("")
(HERE / "REPORT_V49_TABLES.md").write_text("\n".join(out) + "\n")
