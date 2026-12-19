"""v30 风险—效用曲线与匹配比较（事先登记的规则；开发宇宙上选参数，正式测试只报告这些点与完整曲线）。

主要风险 ΔR = 对所有方法共用的评价集合（全部 ≤ 2 人联盟 × 独立攻击者 LR、HGB、BG），
             取 [AUROC(方法) − AUROC(全部拒绝 STATIC X3)] 的最大值（同一联盟、同一攻击者相减），下限截为 0。
             含义：机制释放带来的、超出公开信息（课程学期）与攻击者自有背景的推断优势。
             （开发阶段修订：原定义用 AUROC − 0.5，在全部拒绝时也有 0.115 的下限，且 P1 只在单人联盟上计算，不可比。）
次要风险    = 绝对量 R_abs = max(AUROC − 0.5)；三人联盟的 ΔR_all3；精度增益；平衡精度；AUPRC 相对基线；Brier；ECE；
             经验高置信率 amp_cap、amp_cap_pos、hc_0.9（同一评价集合上的最大值）；模型内参照。
服务保持 U  = (服务 AUROC − 全部拒绝的服务 AUROC) / (无保护 − 全部拒绝)，全部拒绝 = STATIC X3。另报释放得分。
匹配：
  效用目标 U* ∈ {0.9, 0.75, 0.5}：每个方法取 U ≥ U* 的参数中 R 最小者（并列取 U 大者）；
  风险目标 R* ∈ {0.02, 0.05, 0.10}：每个方法取 R ≤ R* 的参数中 U 最大者（并列取 R 小者）；
  没有任何参数满足时记"不可达"，不插值、不外推。
E2 的预算分配（greedy / uniform）在开发宇宙上按风险—效用曲线下面积（U 对 R 的上包络，R ∈ [0, 0.25]）较大者选定。
    <python> -B experiments/v30_real_privacy/curves.py --universe dev
"""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
U_TARGETS = (0.9, 0.75, 0.5)
R_TARGETS = (0.02, 0.05, 0.10)
IND = ("LR", "HGB", "BG")


def load(universe):
    cells = {}
    for f in sorted((HERE / "results" / universe).glob("*.jsonl")):
        rows = [json.loads(line) for line in f.read_text().splitlines() if line.strip()]
        cells[f.stem] = rows
    return cells


EVAL_SET = {"0", "1", "2", "01", "02", "12"}


def summarize(rows):
    by = defaultdict(list)
    for r in rows:
        by[(r["meth"], r["param"])].append(r)
    floor = {(r["coalition"], r["attacker"]): r["auroc"] for r in by.get(("STATIC", "('X', 3)"), [])}
    out = []
    base = {}
    for k, L in by.items():
        r0 = L[0]
        ev = [r for r in L if r["coalition"] in EVAL_SET and r["attacker"] in IND]
        all3 = [r for r in L if r["coalition"] == "012" and r["attacker"] in IND]
        mdl = [r for r in L if r["coalition"] in EVAL_SET and r["attacker"] == "MODEL"]

        def worst(rs, m, f=max):
            vals = [r[m] for r in rs if r[m] == r[m]]
            return f(vals) if vals else float("nan")

        def delta(rs):
            vals = [r["auroc"] - floor.get((r["coalition"], r["attacker"]), 0.5) for r in rs if r["auroc"] == r["auroc"]]
            return max(0.0, max(vals)) if vals else float("nan")
        out.append({
            "meth": k[0], "param": k[1], "svc_auroc": r0["svc_auroc"], "svc_acc": r0["svc_acc"],
            "svc_bal_acc": r0["svc_bal_acc"], "release_score": r0["release_score"],
            "R": delta(ev), "R_all3": delta(all3), "R_abs": max(0.0, worst(ev, "auroc") - 0.5),
            "acc_gain": worst(ev, "acc_gain"), "bal_acc": worst(ev, "bal_acc"),
            "auprc_lift": worst(ev, "auprc") - ev[0]["auprc_base"] if ev else float("nan"),
            "brier": worst(ev, "brier", min), "ece": worst(ev, "ece"),
            "amp_cap": worst(ev, "amp_cap"), "amp_cap_pos": worst(ev, "amp_cap_pos"), "hc_0.9": worst(ev, "hc_0.9"),
            "R_model": max(0.0, worst(mdl, "auroc") - 0.5),
            "inmodel_cap_excess": r0["inmodel_cap_excess"], "inmodel_max_mi_protected": r0["inmodel_max_mi_protected"],
            "cpu_s": r0.get("cpu_s", float("nan")),
        })
        if k[0] == "NONE":
            base["none"] = r0["svc_auroc"]
        if k == ("STATIC", "('X', 3)"):
            base["allx"] = r0["svc_auroc"]
    den = base.get("none", 1) - base.get("allx", 0.5)
    for s in out:
        s["U"] = (s["svc_auroc"] - base.get("allx", 0.5)) / den if den > 1e-9 else float("nan")
    return out


def envelope_area(pts, rmax=0.25, n=251):
    pts = sorted(pts)
    area = 0.0
    for i in range(n):
        r = rmax * i / (n - 1)
        u = max([p[1] for p in pts if p[0] <= r] or [0.0])
        area += u * rmax / (n - 1)
    return area


def choose_e2_alloc(summ):
    areas = {}
    for al in ("greedy", "uniform"):
        pts = [(s["R"], s["U"]) for s in summ if s["meth"] == "E2" and al in s["param"]]
        areas[al] = envelope_area(pts)
    return max(areas, key=areas.get), areas


def matched(summ, e2_alloc):
    rows = []
    meths = ["NONE", "STATIC", "P1", "P2", "E1", "E2", "E3"]
    for m in meths:
        cand = [s for s in summ if s["meth"] == m and (m != "E2" or e2_alloc in s["param"])]
        for ut in U_TARGETS:
            ok = [s for s in cand if s["U"] >= ut]
            best = min(ok, key=lambda s: (s["R"], -s["U"])) if ok else None
            rows.append({"meth": m, "target": f"U>={ut}", "param": best["param"] if best else "unreachable",
                         "R": best["R"] if best else "", "U": best["U"] if best else ""})
        for rt in R_TARGETS:
            ok = [s for s in cand if s["R"] <= rt]
            best = max(ok, key=lambda s: (s["U"], -s["R"])) if ok else None
            rows.append({"meth": m, "target": f"R<={rt}", "param": best["param"] if best else "unreachable",
                         "R": best["R"] if best else "", "U": best["U"] if best else ""})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--universe", default="dev")
    a = ap.parse_args()
    out = HERE / "results" / a.universe / "summary"
    out.mkdir(parents=True, exist_ok=True)
    sel = {}
    for cell, rows in load(a.universe).items():
        summ = summarize(rows)
        al, areas = choose_e2_alloc(summ)
        sel[cell] = {"e2_alloc": al, "areas": areas}
        keys = list(summ[0].keys())
        with open(out / f"{cell}_curve.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            w.writerows(summ)
        with open(out / f"{cell}_matched.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["meth", "target", "param", "R", "U"])
            w.writeheader()
            w.writerows(matched(summ, al))
    (out / "selection.json").write_text(json.dumps(sel, indent=1))
    print(json.dumps(sel, indent=1))


if __name__ == "__main__":
    main()
