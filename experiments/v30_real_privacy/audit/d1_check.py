"""v30 交稿前审计 · 第 6 项：偏离 D1（OULAD 残障第二折，BBB-2013J，联盟 {B,C}，P2 τ ≤ 0.85）的局部检查。
  1 重建该实例的 P2 策略（与正式运行相同代码与数据），计算各步约束行在解处的残差（最大正残差、所在行的视图）；
  2 用有理数（Fraction，精确表示同一组浮点 q）重算越界视图的后验，排除事后计算的浮点误差；
  3 测试权重：正式测试学生（第二折测试 = 原控制器训练集）中，该视图的期望出现次数与概率质量；
  4 越界视图在其他 τ 下是否相同。只读，不改冻结结果。"""
import json
import os
import sys
from collections import defaultdict
from fractions import Fraction as Fr
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "rp"))
import numpy as np  # noqa: E402
import evalx as E  # noqa: E402
import mech as M  # noqa: E402

S = E.prepare("oulad", "S2", "formal", "main_swap")
INST = "BBB-2013J"
w = S["worlds"][INST]
out = {"model_prior": [float(x) for x in w.ps]}
for tau in (0.5, 0.75, 0.85, 0.9):
    pol = M.build_lp_policy(w, "cap", tau, M.coalitions(2))
    cap = max(tau, float(w.ps.max()))
    tab = M.joint_tables(w, pol)
    post = M.coalition_posteriors(w, tab, (1, 2))
    bad = [(v, pv, a0, a1) for v, (pv, a0, a1) in post.items() if pv > 0 and max(a0, a1) / pv > cap + 1e-7]
    rec = {"cap": cap, "n_violating_views": len(bad)}
    if bad:
        v, pv, a0, a1 = bad[0]
        # 精确有理数重算：P(s, v) = Σ_x p(x, s) P(view = v | x)，P(view | x) 由同一组浮点 q 的精确有理表示连乘得到
        num = [Fr(0), Fr(0)]
        for xi, x in enumerate(M.XS):
            pv_x = Fr(0)
            cur = {(): Fr(1)}
            for t in range(M.N_UNITS):
                nxt = defaultdict(Fr)
                for h, p in cur.items():
                    for a, q in pol.steps[t][(h, xi)].items():
                        if q > 0:
                            nxt[h + (M.out_symbol(a, x[t]),)] += p * Fr(q)
                cur = nxt
            for tr, p in cur.items():
                if M.view(tr, (1, 2)) == v:
                    pv_x += p
            for s in (0, 1):
                num[s] += Fr(float(w.pxs[xi, s])) * pv_x
        tot = num[0] + num[1]
        rec.update({"view": str(v), "model_mass_float": pv, "posterior_float": max(a0, a1) / pv,
                    "model_mass_exact": float(tot), "posterior_exact": float(max(num) / tot),
                    "excess_exact": float(max(num) / tot) - cap})
        # 测试权重：第二折测试学生中该视图的期望次数
        exp_n = 0.0
        n_inst = 0
        for r in S["parts"]["test"]:
            if r["inst"] != INST:
                continue
            n_inst += 1
            for tr, p in pol.dist(r["x"]).items():
                if M.view(tr, (1, 2)) == v:
                    exp_n += p
        rec.update({"test_students_in_instance": n_inst, "expected_test_count_of_view": exp_n,
                    "test_mass_of_view_in_cell": exp_n / len(S["parts"]["test"])})
    out[f"tau={tau}"] = rec
# 约束行残差：重建第 3 步（t=2，含联盟 {1,2} 的新视图）的 LP 行并在解处求值
pol = M.build_lp_policy(w, "cap", 0.75, M.coalitions(2))
res = {}
for t in range(M.N_UNITS):
    reach, var = M._step_vars(w, pol, t)
    q = np.array([pol.steps[t][(h, xi)].get(a, 0.0) for (h, xi, a, phx) in var])
    groups = M._view_rows(w, var, t, M.coalitions(2))
    rows, cols, vals, nrow = M._cap_rows(w, groups, "cap", 0.75)
    if nrow:
        A = np.zeros(nrow)
        np.add.at(A, rows, np.array(vals) * q[cols])
        res[f"step{t}"] = {"rows": nrow, "max_positive_residual": float(A.max()), "n_rows_gt_0": int((A > 0).sum()),
                           "n_rows_gt_1e-9": int((A > 1e-9).sum())}
out["lp_row_residuals_tau0.75"] = res
(HERE / "audit/d1_check.json").write_text(json.dumps(out, indent=1, default=str))
print(json.dumps(out, indent=1, default=str))
