"""事后敏感性（非预注册）：v26 草案的 V1<=tau 过滤、A|NF 子总体。原样调用冻结分析函数，只在输入层面筛单位。
运行（worktree 根目录）：PYTHONPATH=. .venv python -B experiments/v27/posthoc/prereg_corrections/sensitivity.py
需要本地 experiments/v27/prereg/results/phase1/units.jsonl（仓库内为 .gz，先 gunzip -k）。"""
import sys
from fractions import Fraction as F
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "prereg"))
import analyze_phase1 as A  # noqa: E402

rec, seeds = A.load("phase1")


def v1_filter(seeds):
    out = {}
    for lay, ss in seeds.items():
        out[lay] = {}
        for sd, units in ss.items():
            keep = {t: u for t, u in units.items() if "_unit" in u and F(u["_unit"]["V1_prior"]) <= F(t)}
            if keep:
                out[lay][sd] = keep
    return out


for name, S in (("formal", seeds), ("V1<=tau filtered (post hoc)", v1_filter(seeds))):
    print("==", name, {l: len(v) for l, v in S.items()})
    for r in A.h2_table(S):
        if r["scope"] == "S2∪S3":
            print(" H2", r["k"], r["n"], round(r["rate"], 4), round(r["cp_lo"], 4), round(r["cp_hi"], 4), r["verdict"])
    for r in A.s4_table(S):
        if r["primary"]:
            print(" S4", r["layer"], r["triad"], r["k_fail"], "/", r["n_eff"], r["gate"], r["verdict"])
    for r in A.s5_table(S):
        if r.get("primary"):
            print(" S5", r["layer"], r["triad"], r["k_S5"], "/", r["n"])
nf = {"A": {sd: u for sd, u in seeds["A"].items() if A.seed_meta(u) and not A.seed_meta(u)["has_full_result"]}}
for tri in ("KM1-IMM", "KM1-OPD", "MOD"):
    n, k, kK, kP = A.s4_rows(nf, "A", tri, {"S3"})
    lo, hi = A.cp_two(k, n)
    print("A|NF (post hoc)", tri, k, n, round(lo, 4), round(hi, 4))
