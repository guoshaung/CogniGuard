"""v30 隐私保护主表导出（论文正文横向汇总表 + 完整版 CSV）。
工作点只来自冻结的 SELECTED_POINTS.json / 开发宇宙匹配表（不在测试集上重新选择）。
正文表：行 = 7 个方法，列 = 4 个"数据集 × 敏感属性"，每格 ΔR↓ 与 U↑（开发宇宙 U ≥ 0.75 选定的参数在评价宇宙上的值）。
若评价宇宙上实际 U < 0.75，标记"†"（未达开发阶段服务下限），不重新选择、不宣称严格匹配；U 不适用时写 "n/a"。
完整版：每个单元、每个方法、每个已登记目标的工作点：参数、ΔR、U、区间、P2 − 该方法的配对差、全部次要指标。
    <python> -B experiments/v30_real_privacy/main_table.py --universe formal
"""
import argparse
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROWS = [("NONE", "No Protection", "—"),
        ("STATIC", "Static Suppression", "常见做法：按训练集互信息固定粗化/抑制前 k 个单元"),
        ("E1", "Ratio-based Control (E1)", "依据 Calmon & Fawaz 2012 ε-information privacy；本文序贯多接收者重实现"),
        ("E2", "MI-based Control (E2)", "依据 Calmon & Fawaz 2012 / Salamatian 等 2013–2015 平均互信息型；本文序贯重实现，预算分配开发集选定"),
        ("E3", "Knowledge-based Policy (E3)", "依据 Mardziel 等 2013 知识型策略（可模拟）；本文精确后验、联盟化适配"),
        ("P1", "Individual Control (P1)", "CogniGuard 隐私组件的逐接收者消融（内部消融，非外部基线）"),
        ("P2", "CogniGuard-P (P2)", "CogniGuard 隐私组件：≤2 人联盟视图 Bayes 脆弱性上限")]
COLS = [("oulad_S1_main", "OULAD Academic Outcome"), ("oulad_S2_main", "OULAD Disability"),
        ("uci_S1_main", "UCI Student Final Grade"), ("uci_S2_main", "UCI Student Weekend Alcohol Consumption")]
TARGET = "U>=0.75"


def load_csv(p):
    return list(csv.DictReader(open(p))) if p.exists() else []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--universe", default="formal")
    a = ap.parse_args()
    sd = HERE / "results" / a.universe / "summary"
    dev = HERE / "results" / "dev" / "summary"
    full, cells = [], {}
    for cell, _ in COLS + [("oulad_S1_no_withdrawn", ""), ("oulad_S1_lag28", ""), ("oulad_S1_svc_submitted", "")]:
        curve = {(r["meth"], r["param"]): r for r in load_csv(sd / f"{cell}_curve.csv")}
        boot = {}
        for r in load_csv(sd / f"{cell}_boot.csv"):
            boot[(r["meth"], r["param"], r["stat"])] = (r["ci_lo"], r["ci_hi"])
        paired = {}
        for r in load_csv(sd / f"{cell}_paired.csv"):
            paired[(r["a_param"], r["b"], r["b_param"], r["stat"])] = (r["diff"], r["ci_lo"], r["ci_hi"])
        sel = load_csv(dev / f"{cell}_matched.csv")
        p2_main = next((r["param"] for r in sel if r["meth"] == "P2" and r["target"] == TARGET), None)
        for r in sel:
            k = (r["meth"], r["param"])
            c = curve.get(k)
            rec = {"cell": cell, "meth": r["meth"], "target": r["target"], "param": r["param"],
                   "dev_dR": r["R"], "dev_U": r["U"]}
            if r["param"] == "unreachable" or c is None:
                rec["status"] = "unreachable_on_dev" if r["param"] == "unreachable" else "missing"
            else:
                rec.update({"dR": c["R"], "dR_lo": boot.get(k + ("dR",), ("", ""))[0], "dR_hi": boot.get(k + ("dR",), ("", ""))[1],
                            "U": c["U"], "U_lo": boot.get(k + ("U",), ("", ""))[0], "U_hi": boot.get(k + ("U",), ("", ""))[1],
                            "U_status": c["U_status"]})
                for x in ("R_signed", "R_all3", "R_size1", "R_size2", "R_size3", "worst_coalition", "worst_attacker",
                          "worst_auroc_raw", "worst_auroc_none_same_pair", "max_auroc_raw", "auprc_worst_pair", "prevalence",
                          "svc_auroc", "svc_auroc_d_none", "release_score", "R_LR", "R_HGB", "R_BG", "R_model",
                          "inmodel_cap_excess", "inmodel_max_mi_protected",
                          "cov_pos_0.75", "prec_pos_0.75", "hit_pos_0.75", "cov_pos_0.90", "prec_pos_0.90", "cov_pos_0.95",
                          "prec_pos_0.95", "cov_any_0.75", "acc_any_0.75", "brier_worst_pair", "ece_worst_pair"):
                    rec[x] = c.get(x, "")
                tgt_u = float(r["target"].split(">=")[1]) if r["target"].startswith("U>=") else None
                rec["status"] = ("below_dev_service_floor" if tgt_u is not None and c["U"] not in ("", "nan") and
                                 float(c["U"]) == float(c["U"]) and float(c["U"]) < tgt_u else "ok")
                if p2_main and r["meth"] != "P2":
                    for stat in ("dR", "U"):
                        d = paired.get((p2_main, r["meth"], r["param"], stat))
                        if d:
                            rec[f"P2_minus_{stat}"], rec[f"P2_minus_{stat}_lo"], rec[f"P2_minus_{stat}_hi"] = d
            full.append(rec)
            if r["target"] == TARGET:
                cells[(cell, r["meth"])] = rec
    keys = sorted({k for r in full for k in r}, key=lambda k: (k not in ("cell", "meth", "target", "param", "status"), k))
    with open(sd / "MAIN_TABLE_FULL.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(full)

    def fmt(rec, k):
        if rec is None or rec.get("status") in ("unreachable_on_dev", "missing"):
            return "不可达"
        v = rec.get(k, "")
        if v in ("", "nan") or float(v) != float(v):
            return "n/a"
        s = f"{float(v):.3f}"
        if k == "U" and rec.get("status") == "below_dev_service_floor":
            s += "†"
        return s
    lines = ["| 方法 | " + " | ".join(f"{t} ΔR↓ | {t} U↑" for _, t in COLS) + " | 依据与适配 |",
             "|---" * (2 * len(COLS) + 2) + "|"]
    with open(sd / "MAIN_TABLE_TEXT.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["method"] + [f"{t} {m}" for _, t in COLS for m in ("dR", "U")] + ["basis"])
        for m, name, note in ROWS:
            vals = []
            for cell, _ in COLS:
                rec = cells.get((cell, m))
                vals += [fmt(rec, "dR"), fmt(rec, "U")]
            w.writerow([name] + vals + [note])
            lines.append(f"| {name} | " + " | ".join(vals) + f" | {note} |")
    (sd / "MAIN_TABLE_TEXT.md").write_text(
        "工作点：开发宇宙上 U ≥ 0.75 的事先选定参数；† = 评价宇宙上实际 U 低于 0.75（未达开发阶段服务下限，未重新选择）；"
        "n/a = U 分母过小不适用；不可达 = 开发宇宙上无参数满足。\n\n" + "\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
