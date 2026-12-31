"""fills the @TABLE:...@ marks of REPORT_V58.template.md from results/*.csv -> REPORT_V58.md (numbers are never typed by hand in tables)."""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
L = lambda n: list(csv.DictReader(open(HERE / "results" / n)))  # noqa: E731
D, S, E = L("decomposition.csv"), L("service_vs_refuse.csv"), L("sensitivity.csv")
CO = {"refactory": "Refactory", "introclass": "IntroClass"}
ME = {"default (V41-CG-C)": "默认", "robust (R-CG-C, K=5, r=1/10)": "鲁棒"}
p = lambda x, s=False: "—" if x == "" else f"{100 * float(x):{'+' if s else ''}.1f}".replace("-", "−")  # noqa: E731
iv = lambda r, k, s=False: f"{p(r[k], s)} [{p(r[k + '_lo'], s)}, {p(r[k + '_hi'], s)}]"  # noqa: E731


def tab(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "|".join("---" if i < 2 else "---:" for i in range(len(head))) + "|"]
                     + ["| " + " | ".join(r) + " |" for r in rows])


def sel(T, **k):
    return [r for r in T if all(r[a] in b if isinstance(b, (tuple, list, dict)) else r[a] == b for a, b in k.items())]


def dec(met):
    return tab(["课程", "模式", "C（已发布）", "A", "B − A", "C − B", "B ≥ C 的抽样"],
               [[CO[r["course"]], ME[r["method"]], p(r["C"]), iv(r, "A"), iv(r, "B_minus_A", True), p(r["C_minus_B"], True), p(r["share_draws_B_ge_C"]) + "%"]
                for r in sel(D, question="all", metric=met, method=ME)])


def levels():
    T = {"any": "任一", "cap": "恢复", "priv": "隐私"}
    return tab(["课程", "模式", "上限", "超出", "C", "A", "B", "B − A", "C − B"],
               [[CO[c], ME[m], T[k], d, p(r["C"]), iv(r, "A"), iv(r, "B"), p(r["B_minus_A"], True), p(r["C_minus_B"], True)]
                for c in CO for m in ME for k in T for d in ("0", "0.01", "0.05", "0.1") for r in sel(D, course=c, method=m, question="all", metric=f"{k}_{d}")])


def perq(met):
    return tab(["课程", "作业", "模式", "n", "C", "A", "B − A", "C − B"],
               [[CO[r["course"]], r["question"], ME[r["method"]], r["n_instances"], p(r["C"]), iv(r, "A"), p(r["B_minus_A"], True), p(r["C_minus_B"], True)]
                for r in sel(D, metric=met, method=ME) if r["question"] != "all"])


def refuse():
    return tab(["课程", "方法", "C 的差值 [95% 区间]", "A 的差值", "B 的差值"],
               [[CO[r["course"]], ME.get(r["method"], f"`{r['method']}`".replace("|", "\\|")), f"{p(r['C'], True)} [{p(r['C_ci_lo'], True)}, {p(r['C_ci_hi'], True)}]", iv(r, "A", True), iv(r, "B", True)]
                for r in sel(S, question="all")])


def service():
    N = {"SSU": "安全服务", "SU": "服务准确率", "gain": "服务增益"}
    return tab(["课程", "模式", "量", "C", "A", "B"],
               [[CO[r["course"]], ME[r["method"]], N[r["metric"]], p(r["C"]), iv(r, "A"), iv(r, "B")] for r in sel(D, question="all", metric=N, method=ME)])


def others():
    return tab(["课程", "方法", "超出 0：C", "A", "B", "超出 0.05：C", "A", "B"],
               [[CO[c], f"`{m}`".replace("|", "\\|")] + [p(sel(D, course=c, method=m, question="all", metric=k)[0][v]) for k in ("any_0", "any_0.05") for v in "CAB"]
                for c in CO for m in ("CG-C", "J2|IMM", "OCB-match", "NONE", "ALLX")])


def sens(met, s=False):
    N = {"main": "主设定（1/2）", "alpha0.1": "参数 1/10", "alpha1": "参数 1", "pooled": "训练与检验合并"}
    return tab(["课程", "模式", "情形", "A", "B", "C − B"],
               [[CO[c], ME[m], N[z], p(r["A"], s), p(r["B"], s), p(r["C_minus_B"], True)] for c in CO for m in ME for z in N
                for r in sel(E, course=c, method=m, scenario=z, metric=met)])


t = (HERE / "REPORT_V58.template.md").read_text()
for k, v in {"main0": dec("any_0"), "main5": dec("any_0.05"), "levels": levels(), "perq0": perq("any_0"), "perq5": perq("any_0.05"),
             "refuse": refuse(), "service": service(), "others": others(), "sens0": sens("any_0"), "sens5": sens("any_0.05"),
             "sensr": sens("SSU_minus_ALLX", True)}.items():
    assert f"@TABLE:{k}@" in t, k
    t = t.replace(f"@TABLE:{k}@", v)
assert "@TABLE" not in t
(HERE / "REPORT_V58.md").write_text(t)
