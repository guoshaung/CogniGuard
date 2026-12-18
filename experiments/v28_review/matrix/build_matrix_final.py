"""合并历史实验盘点（inventory/matrix_draft.csv）与 EduJoint v27 的本次离线计算，输出 EXISTING_DATA_MATRIX.csv（长表）
与 EXISTING_DATA_MATRIX_wide.csv（实验 × 7 指标的分类字母）。EduJoint 数值取自 near_certainty/results/summary_nc.csv。"""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
draft = list(csv.DictReader(open(ROOT / "inventory" / "matrix_draft.csv")))
S = {(r["layer"], r["method"], r["metric"]): r for r in csv.DictReader(open(ROOT / "near_certainty" / "results" / "summary_nc.csv"))}


def v(lay, m, k, pct=False):
    r = S[(lay, m, k)]
    e = float(r["est"])
    s = f"{e:.4f}"
    if r["ci_lo"]:
        s += f" [{float(r['ci_lo']):.4f}, {float(r['ci_hi']):.4f}]"
    return s


def arms(lay, k):
    ms = ("J2|IMM", "J1|IMM", "MOD", "P|IMM", "K2|IMM") + (("NONE",) if lay == "A" else ())
    return "; ".join(f"{m} {v(lay, m, k)}" for m in ms)


NCF = "experiments/v28_review/near_certainty/results/per_unit.csv.gz; summary_nc.csv"
src = "experiments/v27/prereg/results/phase1/units.jsonl.gz + raw_v27/phase1 执行树（仓库外）"
out = []
for lay, name, nunit in (("A", "EduJoint v27 主段 A", "2,000 单位 / 1,000 种子"),
                         ("ANF", "EduJoint v27 补充层 A-NF", "1,000 单位 / 500 种子")):
    base = {"experiment": name, "denominator": nunit + "（单位 = 种子 × τ；资产等权）", "cluster_unit": "种子（两 τ 单位同进同出）",
            "controller_version": "KM-v2（J2/K2，κ=0.999）与 KM-v1（J1/MOD/P）分臂报告", "env_type": "纯合成（模拟分布层）",
            "joint_trace": "是（同一执行树叶 = 同一交互轨迹）"}
    rows = [
        ("ARR", "A", "确定性（KM-v2 事件）轨迹概率 K^1：" + arms(lay, "K1") + "。θ 版本（B，本次已算）K^0.99：" + arms(lay, "K99"),
         src, "km2_mass / asset.rec；K1、K99", "正式审计 + 本次离线逐叶重算（22,000 行与正式记录 0 不一致）"),
        ("PVR", "A", "正式越界质量 Pf：" + arms(lay, "Pf"), src, "p_mass；Pf", "正式后验审计 V1(post) > max(τ, V1(pre))"),
        ("SU", "E", "释放得分均值（R=1, D=β, X=0；代理）：" + arms(lay, "SU"), src, "U_b；SU",
         "代理：释放得分不是任务完成质量；EduJoint 无学习效果判定器"),
        ("SSU", "E", "逐轨迹 U·(1−K)(1−P)（确定性 K、正式 P）：" + arms(lay, "SSU_formal") + "。风险敏感 K^0.99：" + arms(lay, "SSU99"),
         NCF, "SSU_formal；SSU99；JTS_b（二值任务成功特例）", "联合记录真实存在；U 为代理，所以整体为 E"),
        ("资产猜中率", "B", "最坏视图最优猜测成功率（先验 0.206）：" + arms(lay, "bgT_post"), NCF, "bgT_post, bgT_prior, bgT_gain",
         "本次已离线算出（只读执行树）"),
        ("隐私猜中率", "B", "最坏隐私视图最优猜测成功率：" + arms(lay, "bgS_post"), NCF, "bgS_post, bgS_prior", "本次已离线算出"),
        ("高置信风险", "B", "存在比例 ex_K99：" + arms(lay, "ex_K99") + "；轨迹概率见 ARR 的 K^0.99", NCF,
         "ex_K{θ}, K{θ}, hcT_worstview{θ}, θ∈{0.75,0.9,0.95,0.99,0.999,1}", "本次已离线算出；存在比例 ≠ 发生率"),
    ]
    for met, cls, val, df, fields, basis in rows:
        out.append({**base, "metric": met, "class": cls, "value": val, "data_file": df, "fields": fields, "basis": basis})
allrows = draft + out
keys = list(draft[0].keys())
with open(ROOT / "EXISTING_DATA_MATRIX.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=keys)
    w.writeheader()
    w.writerows(allrows)
order = ["ARR", "PVR", "SU", "SSU", "AssetGuess", "PrivacyGuess", "HighConfRisk"]
alias = {"资产猜中率": "AssetGuess", "隐私猜中率": "PrivacyGuess", "高置信风险": "HighConfRisk"}
wide = {}
meta = {}
for r in allrows:
    m = alias.get(r["metric"], r["metric"])
    wide.setdefault(r["experiment"], {})[m] = r["class"]
    meta[r["experiment"]] = (r["controller_version"], r["env_type"], r["joint_trace"])
with open(ROOT / "EXISTING_DATA_MATRIX_wide.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["实验", "ARR", "PVR", "SU", "SSU", "资产猜中率", "隐私猜中率", "高置信风险", "控制器版本", "环境类型", "逐轨迹联合记录"])
    for e, d in wide.items():
        w.writerow([e] + [d.get(m, "?") for m in order] + list(meta[e]))
print(len(allrows), "rows;", len(wide), "experiments")
for e, d in wide.items():
    print(e.ljust(28), " ".join(d.get(m, "?").ljust(3) for m in order))
