"""tables of DEV_REPORT_V59.md from results/dev_*.csv|json."""
import csv
import json
from pathlib import Path

H = Path(__file__).resolve().parent
S, P = (list(csv.DictReader(open(H / "results" / f))) for f in ("dev_summary.csv", "dev_paired.csv"))
SET = {"refactory": "Refactory", "introclass": "IntroClass", "two courses": "两门课合并", "openmaic": "OpenMAIC"}
NAME = {"R-CG-C": "鲁棒 CogniGuard", "RMIX": "鲁棒选项内混合", "RSEL": "鲁棒候选择优", "RSEP": "鲁棒分别优化", "V41-CG-C": "默认模式",
        "ALLX": "拒绝所有请求", "NONE": "无保护"}
V = {(r["set"], r["view"], r["method"], r["metric"]): r for r in S}
pc = lambda x, s="": f"{100 * float(x):{s}.1f}".replace("-", "−")  # noqa: E731


def g(s, v, m, k):
    r = V.get((s, v, m, k))
    return "—" if r is None or r["value"] in ("", "nan") else pc(r["value"])


def tab(h, rows):
    return "\n".join("| " + " | ".join(r) + " |" for r in [h, ["---"] * 2 + ["---:"] * (len(h) - 2)] + rows)


main = tab(["数据", "方法", "服务增益", "安全服务", "任一上限越界", "超出 0.05", "资产越界", "隐私越界"],
           [[SET[s], NAME[m]] + [g(s, "test", m, k) for k in ("gain", "SSU", "any0", "any5", "cap0", "priv0")] for s in SET for m in NAME])
K = {"gain": "服务增益（H1）", "SSU": "安全服务（H2）", "any0": "任一上限越界", "any5": "超出 0.05"}
pair = tab(["数据", "指标", "差", "95% 区间"],
           [[SET[r["set"]], K[r["metric"]], pc(r["diff"], "+"), f"[{pc(r['lo'], '+')}, {pc(r['hi'], '+')}]"] for r in P
            if r["pair"] == "R-CG-C minus RMIX" and r["view"] == "test" and r["metric"] in K])


def sec(s, m):
    st, c = V.get((s, "model", m, "step_utility_same_state")), V.get((s, "", m, "cpu_s"))
    return [f"{float(st['value']):.3f}" if st else "—"] + [g(s, "test", m, k) for k in ("asset_guess", "attr_guess", "refuse")] + [
        f"{float(c['value']):.2f}" if c else "—"]


secd = tab(["数据", "方法", "单步效用", "资产推断", "属性推断", "拒绝率", "CPU 秒"], [[SET[s], NAME[m]] + sec(s, m) for s in SET for m in NAME])
T = json.loads((H / "results/dev_vertex_sensitivity.json").read_text())
tie = tab(["课程", "方法", "n", "安全服务：登记", "安全服务：另一组顶点", "任一越界：登记", "任一越界：另一组顶点"],
          [[SET[k.split("/")[0]], NAME[k.split("/")[1]], str(v["n"]), pc(v["registered_SU_SSU_any0"][1]), pc(v["alternative_SU_SSU_any0"][1]),
            pc(v["registered_SU_SSU_any0"][2]), pc(v["alternative_SU_SSU_any0"][2])] for k, v in T.items()])
t = (H / "DEV_REPORT_V59.template.md").read_text()
for k, v in {"MAIN": main, "PAIR": pair, "SEC": secd, "TIE": tie}.items():
    t = t.replace(f"@{k}@", v)
(H / "DEV_REPORT_V59.md").write_text(t)
