"""表 B（敏感性）：OULAD S1 各变体 + 交叉拟合第二折 + 时间外推，以及其余单元的第二折与时间外推；
工作点一律取对应主单元在开发宇宙上 U ≥ 0.75 的选定参数（SELECTED_POINTS / dev matched）。只读正式汇总。"""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
CELLS = [("oulad_S1_main", "oulad_S1_main"), ("oulad_S1_main_swap", "oulad_S1_main"), ("oulad_S1_temporal", "oulad_S1_main"),
         ("oulad_S1_no_withdrawn", "oulad_S1_no_withdrawn"), ("oulad_S1_lag28", "oulad_S1_lag28"),
         ("oulad_S1_svc_submitted", "oulad_S1_svc_submitted"), ("oulad_S2_main_swap", "oulad_S2_main"),
         ("oulad_S2_temporal", "oulad_S2_main"), ("uci_S1_main_swap", "uci_S1_main"), ("uci_S2_main_swap", "uci_S2_main")]
KEYS = ["R", "R_signed", "R_all3", "U", "U_status", "svc_auroc", "release_score", "worst_coalition", "worst_attacker",
        "cov_pos_0.75", "prec_pos_0.75", "hit_pos_0.75", "cov_pos_0.75_d_none", "hit_pos_0.75_d_none", "amp_cap_max_legacy", "R_model"]


def main():
    out = []
    for cell, base in CELLS:
        sel = {r["meth"]: r["param"] for r in csv.DictReader(open(HERE / f"results/dev/summary/{base}_matched.csv"))
               if r["target"] == "U>=0.75"}
        cur = {(r["meth"], r["param"]): r for r in csv.DictReader(open(HERE / f"results/formal/summary/{cell}_curve.csv"))}
        for m in ("NONE", "STATIC", "P1", "P2", "E1", "E2", "E3"):
            p = sel.get(m, "unreachable")
            r = cur.get((m, p))
            rec = {"cell": cell, "selection_from": base, "meth": m, "param": p}
            if r:
                rec.update({k: r.get(k, "") for k in KEYS})
                rec["below_dev_service_floor"] = int(r["U"] not in ("", "nan") and float(r["U"]) == float(r["U"]) and float(r["U"]) < 0.75)
            out.append(rec)
    keys = ["cell", "selection_from", "meth", "param"] + KEYS + ["below_dev_service_floor"]
    with open(HERE / "results/formal/summary/TABLE_B_SENSITIVITY.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(out)
    print(len(out))


if __name__ == "__main__":
    main()
