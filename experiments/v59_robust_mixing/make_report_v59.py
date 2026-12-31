"""tables of REPORT_V59.md from results/formal_*; also drops the V0 column from formal_per_instance.csv."""
import csv
import json
from pathlib import Path

H = Path(__file__).resolve().parent
R = H / "results"
rd = lambda f: list(csv.DictReader(open(R / f)))  # noqa: E731
S, P = rd("formal_summary.csv"), rd("formal_paired.csv")
PI = rd("formal_per_instance.csv")
if "V0" in PI[0]:
    with open(R / "formal_per_instance.csv", "w", newline="") as f:
        w = csv.DictWriter(f, [k for k in PI[0] if k != "V0"], extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(PI)
C = {"refactory": "Refactory", "introclass": "IntroClass", "openmaic": "OpenMAIC"}
NAME = {"R-CG-C": "鲁棒 CogniGuard", "RMIX": "鲁棒选项内混合", "RSEL": "鲁棒候选择优", "RSEP": "鲁棒分别优化", "V41-CG-C": "默认模式",
        "ALLX": "拒绝所有请求", "NONE": "无保护"}
V = {(r["set"], r["view"], r["method"], r["metric"]): r["value"] for r in S}
D = {(r["set"], r["pair"], r["metric"]): r for r in P if r["view"] == "test"}
pc = lambda x, s="": f"{100 * float(x):{s}.1f}".replace("-", "−")  # noqa: E731
iv = lambda r: f"{pc(r['diff'], '+')} [{pc(r['lo'], '+')}, {pc(r['hi'], '+')}]"  # noqa: E731


def g(k):
    v = V.get(k)
    return "—" if v in (None, "", "nan") else pc(v)


def tab(h, rows, left=2):
    return "\n".join("| " + " | ".join(r) + " |" for r in [h, ["---"] * left + ["---:"] * (len(h) - left)] + rows)


K = ("gain", "SSU", "any0", "any5", "cap0", "priv0")
HD = ["服务增益", "安全服务", "任一上限越界", "超出 0.05", "资产越界", "隐私越界"]


def big(part, cs):
    return tab(["数据", "方法"] + HD, [[C[c], NAME[m]] + [g((f"{part}/{c}/all", "test", m, k)) for k in K] for c in cs for m in NAME])


def pairs(part, cs, by_q):
    rows = []
    for c in cs:
        for s in [f"{part}/{c}/all"] + ([x for x in dict.fromkeys(r["set"] for r in S) if x.startswith(f"{part}/{c}/") and not x.endswith("/all")] if by_q else []):
            q = s.split("/")[2]
            rows.append([C[c], "合计" if q == "all" else q, D[s, "R-CG-C minus RMIX", "gain"]["n"]] + [iv(D[s, "R-CG-C minus RMIX", k]) for k in K[:4]])
    return tab(["数据", "题", "n", "服务增益差", "安全服务差", "任一越界差", "超出 0.05 差"], rows)


J = json.loads((R / "formal_primary.json").read_text())
pt = lambda x: f"{pc(x['diff'], '+')} [{pc(x['ci'][0], '+')}, {pc(x['ci'][1], '+')}]"  # noqa: E731
row = lambda n, k, t: [n, pt(J[k]), f"{J[k]['p_holm']:.4f}", t]  # noqa: E731
assert J["H1_gain"]["met"] and J["H2_SSU"]["opposite"]
prim = tab(["鲁棒 CogniGuard − 鲁棒选项内混合", "差（百分点，95% 区间）", "Holm 校正后 p", "结果"],
           [row("H1 服务增益", "H1_gain", "成立"), row("H2 安全服务", "H2_SSU", "不成立，方向相反且显著"),
            *[[n, pt(J["with"][k]), "不检验", ""] for n, k in (("资产越界率", "cap0"), ("隐私越界率", "priv0"), ("任一上限越界率", "any0"), ("超出 0.05 的占比", "any5"))]], 1)
ref = tab(["数据", "方法", "− 拒绝所有请求", "− 默认模式"],
          [[C[c], NAME[m], iv(D[f"new/{c}/all", f"{m} minus ALLX", "SSU"]), iv(D[f"new/{c}/all", f"{m} minus V41-CG-C", "SSU"])]
           for c in ("refactory", "introclass") for m in ("R-CG-C", "RMIX", "RSEL", "RSEP")])


def sec(c, m):
    s = f"new/{c}/all"
    st = next((v for (a, _, b, k), v in V.items() if (a, b, k) == (s, m, "step_utility_same_state")), None)
    cpu = next((v for (a, _, b, k), v in V.items() if (a, b, k) == (s, m, "cpu_s")), None)
    return [f"{float(st):.3f}" if st else "—"] + [g((s, "test", m, k)) for k in ("asset_guess", "attr_guess", "refuse")] + [f"{float(cpu):.2f}" if cpu else "—"]


secd = tab(["数据", "方法", "单步效用", "资产推断", "属性推断", "拒绝率", "CPU 秒"], [[C[c], NAME[m]] + sec(c, m) for c in ("refactory", "introclass") for m in NAME])
dv = lambda c, m: pc(D[f"new/{c}/all", f"{m} minus V41-CG-C", "SSU"]["diff"])  # noqa: E731
t = (H / "REPORT_V59.template.md").read_text()
for k, v in {"PRIMARY": prim, "NEW": big("new", ("refactory", "introclass")), "NEWPAIR": pairs("new", ("refactory", "introclass"), True), "REF": ref,
             "SEC": secd, "OLD": big("published", C), "OLDPAIR": pairs("published", C, False), "R1": dv("refactory", "RMIX"), "R2": dv("introclass", "RMIX"),
             "R3": dv("refactory", "R-CG-C"), "R4": dv("introclass", "R-CG-C"), "H2": pc(J["H2_SSU"]["diff"])}.items():
    t = t.replace(f"@{k}@", v)
assert "@" not in t
(H / "REPORT_V59.md").write_text(t)
