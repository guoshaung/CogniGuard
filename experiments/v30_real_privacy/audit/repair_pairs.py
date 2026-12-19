"""v30 交稿前审计 · 第 1–2 项：按同一开发目标重新连接 P2 配对结果（派生导出，不改冻结文件与旧表）。

原 main_table.py 把每个单元的 P2 参数固定为开发宇宙 U ≥ 0.75 的选定值（p2_main），其他目标的"P2 − 对照"因此错位。
本脚本：
  * 对每个 (单元, 目标)，从冻结的 results/dev/summary/<cell>_matched.csv 取该目标的 P2 参数，并与 SELECTED_POINTS.json 交叉校验；
  * 以 (单元, P2 参数, 对照方法, 对照参数, stat) 在 results/formal/summary/<cell>_paired.csv 中唯一连接，直接取原差值与两端区间
    （不对区间做减法，不使用 formal 下重新匹配的 *_matched.csv）；
  * 任一方在开发宇宙不可达 → 配对值与区间留空并写明原因；
  * 标注开发选点在测试上是否仍达标：服务下限（U ≥ 目标）与风险上限（ΔR ≤ 目标）两类，不因失配换点。
输出：results/formal/summary/MAIN_TABLE_FULL_v2.csv、audit/pair_repair_check.csv（与交接附件 252 行逐行比对）。
"""
import csv
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
DEV = HERE / "results/dev/summary"
FS = HERE / "results/formal/summary"
CELLS = ["oulad_S1_main", "oulad_S2_main", "uci_S1_main", "uci_S2_main",
         "oulad_S1_no_withdrawn", "oulad_S1_lag28", "oulad_S1_svc_submitted"]
BODY = {"oulad_S1_main", "oulad_S2_main", "uci_S1_main", "uci_S2_main"}
TARGETS = ["U>=0.9", "U>=0.75", "U>=0.5", "R<=0.02", "R<=0.05", "R<=0.1"]
CMP = ["NONE", "STATIC", "P1", "E1", "E2", "E3"]


def key_of(cell):
    ds, rest = cell.split("_", 1)
    sn, var = rest.split("_", 1)
    return f"{ds}:{sn}:{var}"


def main():
    selected = json.loads((HERE / "SELECTED_POINTS.json").read_text())
    out, issues = [], []
    for cell in CELLS:
        sel = {(r["meth"], r["target"]): r["param"] for r in csv.DictReader(open(DEV / f"{cell}_matched.csv"))}
        selset = {tuple(x) for x in selected[key_of(cell)]}
        for (m, t), p in sel.items():
            if p != "unreachable" and (m, p) not in selset:
                issues.append(f"{cell} {m} {t} {p} not in SELECTED_POINTS.json")
        curve = {(r["meth"], r["param"]): r for r in csv.DictReader(open(FS / f"{cell}_curve.csv"))}
        boot = {(r["meth"], r["param"], r["stat"]): r for r in csv.DictReader(open(FS / f"{cell}_boot.csv"))}
        paired = {}
        for r in csv.DictReader(open(FS / f"{cell}_paired.csv")):
            k = (r["a_param"], r["b"], r["b_param"], r["stat"])
            if k in paired:
                issues.append(f"{cell} duplicate paired key {k}")
            paired[k] = r
        for t in TARGETS:
            p2 = sel.get(("P2", t), "unreachable")
            for m in CMP:
                bp = sel.get((m, t), "unreachable")
                rec = {"cell": cell, "table": "body" if (cell in BODY and t == "U>=0.75") else "supplement",
                       "dev_target": t, "comparison_method": m, "method_param": bp, "P2_param": p2}
                if bp == "unreachable" and p2 == "unreachable":
                    rec["pair_status"] = "both_unreachable"
                elif bp == "unreachable":
                    rec["pair_status"] = "baseline_unreachable"
                elif p2 == "unreachable":
                    rec["pair_status"] = "P2_unreachable"
                else:
                    rec["pair_status"] = "paired"
                    for st in ("dR", "U"):
                        r = paired.get((p2, m, bp, st))
                        if r is None:
                            rec["pair_status"] = "missing_in_paired_file"
                            continue
                        rec[f"P2_minus_{st}"], rec[f"P2_minus_{st}_lo"], rec[f"P2_minus_{st}_hi"] = r["diff"], r["ci_lo"], r["ci_hi"]
                # 测试集达标标注（两端各自）
                thr = float(t.split("=")[1])
                for side, par in (("P2", p2), ("cmp", bp)):
                    c = curve.get(("P2" if side == "P2" else m, par))
                    if c is None:
                        rec[f"{side}_test_flag"] = "unreachable_on_dev"
                        continue
                    u, d = float(c["U"]), float(c["R"])
                    rec[f"{side}_test_dR"], rec[f"{side}_test_U"] = d, u
                    b = boot.get(("P2" if side == "P2" else m, par, "dR"))
                    if b:
                        rec[f"{side}_test_dR_lo"], rec[f"{side}_test_dR_hi"] = b["ci_lo"], b["ci_hi"]
                    if t.startswith("U>="):
                        rec[f"{side}_test_flag"] = "ok" if u >= thr else "below_dev_service_floor"
                    else:
                        rec[f"{side}_test_flag"] = "ok" if d <= thr else "above_dev_risk_ceiling"
                out.append(rec)
    keys = ["cell", "table", "dev_target", "comparison_method", "method_param", "P2_param", "pair_status",
            "P2_minus_dR", "P2_minus_dR_lo", "P2_minus_dR_hi", "P2_minus_U", "P2_minus_U_lo", "P2_minus_U_hi",
            "P2_test_dR", "P2_test_dR_lo", "P2_test_dR_hi", "P2_test_U", "P2_test_flag",
            "cmp_test_dR", "cmp_test_dR_lo", "cmp_test_dR_hi", "cmp_test_U", "cmp_test_flag"]
    with open(FS / "MAIN_TABLE_FULL_v2.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(out)
    # 与交接附件逐行比对
    ho = {(r["cell"], r["dev_target"], r["comparison_method"]): r
          for r in csv.DictReader(open(HERE / "audit/handoff_pair_audit.csv"))}
    chk, agree = [], Counter()
    old = {}
    for r in csv.DictReader(open(FS / "MAIN_TABLE_FULL.csv")):
        old[(r["cell"], r["target"], r["meth"])] = r
    for r in out:
        k = (r["cell"], r["dev_target"], r["comparison_method"])
        h = ho.get(k)
        o = old.get(k, {})
        mine_has = r["pair_status"] == "paired"
        his_has = h is not None and h["same_target_dR"] not in ("", None)
        same = mine_has == his_has
        if mine_has and his_has:
            for st in ("dR", "U"):
                for suf in ("", "_lo", "_hi"):
                    a = float(r[f"P2_minus_{st}{suf}"])
                    b = float(h[f"same_target_{st}{suf}"])
                    same &= abs(a - b) < 1e-12
        old_val = o.get("P2_minus_dR", "")
        changed = (old_val or "") != (r.get("P2_minus_dR", "") or "")
        agree[(r["table"], r["pair_status"], "agree_handoff" if same else "DISAGREE", "changed_vs_old" if changed else "unchanged_vs_old")] += 1
        chk.append({"cell": k[0], "target": k[1], "cmp": k[2], "table": r["table"], "my_status": r["pair_status"],
                    "handoff_status": h["pair_status"] if h else "absent", "agree": int(same),
                    "old_exported_dR": old_val, "new_dR": r.get("P2_minus_dR", ""), "changed_vs_old": int(changed)})
    with open(HERE / "audit/pair_repair_check.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(chk[0].keys()))
        w.writeheader()
        w.writerows(chk)
    print("rows", len(out), "issues", issues)
    for k, v in sorted(agree.items()):
        print(k, v)
    print(Counter(r["pair_status"] for r in out))
    flags = Counter((r["table"], r.get("P2_test_flag"), r.get("cmp_test_flag")) for r in out if r["pair_status"] == "paired")
    print(flags)


if __name__ == "__main__":
    main()
