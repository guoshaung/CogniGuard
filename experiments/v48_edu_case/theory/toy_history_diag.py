"""替代协议的单步可行性分析（玩具，精确核对）：历史感知诊断。
世界 (m, w)：m ∈ {a, b} 为内部映射给当前干扰项的误解（知识资产），w ∈ {P, O} 为是否持续性缺陷（隐私），均匀先验。
诊断输出 R 的取值 v(y)：持续性学员（w=P）按历史记录指出其反复出现的误解 h=a；偶然学员（w=O）按内部映射给出 m。
D：只给构念提示（常量）；X：拒绝。效用 R=1，D=1/2。
隐私：任何视图下 P(w|视图) ≤ 3/4（双侧）。知识：P(m|视图) ≤ κ（κ = 3/4 时知识约束才起作用的区间见输出）。
计算：仅隐私约束的效用最优集合上，隐私 Bayes 猜中率的 [min, max]；隐私+知识约束的效用最优集合上的 [min, max]。
若 min(联合) > max(仅隐私)，则对所有效用最优策略都发生隐私风险上升（与并列选择无关）。"""
import itertools
import numpy as np
from fractions import Fraction as F
from scipy.optimize import linprog
Y = [(m, w) for m in "ab" for w in "PO"]
pr = {y: F(1, 4) for y in Y}
v = lambda y: "a" if y[1] == "P" else y[0]
OUT = lambda y: [("R", v(y)), ("D", "c"), ("X",)]
idx = {(y, o): i for i, (y, o) in enumerate((y, o) for y in Y for o in OUT(y))}
n = len(idx)
views = sorted({o for (y, o) in idx}, key=repr)
U = np.array([float(pr[y]) * (1 if o[0] == "R" else .5 if o[0] == "D" else 0) for (y, o) in idx])
def cap_rows(f, cap):
    A = []
    for o in views:
        for val in set(f(y) for y in Y):
            r = np.zeros(n)
            for y in Y:
                if (y, o) in idx: r[idx[(y, o)]] = float(pr[y]) * ((f(y) == val) - cap)
            A.append(r)
    return A
Aeq = []
for y in Y:
    r = np.zeros(n)
    for o in OUT(y): r[idx[(y, o)]] = 1
    Aeq.append(r)
def opt(A):
    res = linprog(-U, A_ub=np.array(A), b_ub=np.zeros(len(A)), A_eq=np.array(Aeq), b_eq=np.ones(4), bounds=(0, 1), method="highs")
    return -res.fun
def bayes_range(A, ustar):
    # Bayes guess of w = sum_o max_w P(o, w): min via epigraph LP; max by enumerating which w is argmax per view (vertex enumeration)
    k = len(views); N = n + k
    def base():
        AA = [np.concatenate([r, np.zeros(k)]) for r in A] + [np.concatenate([-U, np.zeros(k)])]
        bb = [0.0] * len(A) + [-ustar + 1e-12]
        return AA, bb
    AA, bb = base()
    for j, o in enumerate(views):
        for wv in "PO":
            r = np.zeros(N); r[n + j] = -1
            for y in Y:
                if (y, o) in idx and y[1] == wv: r[idx[(y, o)]] = float(pr[y])
            AA.append(r); bb.append(0.0)
    Aq = [np.concatenate([r, np.zeros(k)]) for r in Aeq]
    c = np.concatenate([np.zeros(n), np.ones(k)])
    lo = linprog(c, A_ub=np.array(AA), b_ub=bb, A_eq=np.array(Aq), b_eq=np.ones(4), bounds=[(0, 1)] * n + [(0, None)] * k, method="highs").fun
    hi = -1
    for pick in itertools.product("PO", repeat=len(views)):
        cc = np.zeros(n)
        for j, o in enumerate(views):
            for y in Y:
                if (y, o) in idx and y[1] == pick[j]: cc[idx[(y, o)]] -= float(pr[y])
        AA2 = list(A) + [-U]; bb2 = [0.0] * len(A) + [-ustar + 1e-12]
        r = linprog(cc, A_ub=np.array(AA2), b_ub=bb2, A_eq=np.array(Aeq), b_eq=np.ones(4), bounds=(0, 1), method="highs")
        if r.status == 0: hi = max(hi, -r.fun)
    return lo, hi
for kappa in (F(3, 4), F(2, 3), F(3, 5)):
    AP = cap_rows(lambda y: y[1], 0.75)
    AJ = AP + cap_rows(lambda y: y[0], float(kappa))
    uP, uJ = opt(AP), opt(AJ)
    rP, rJ = bayes_range(AP, uP), bayes_range(AJ, uJ)
    print(f"kappa={kappa}: U*(仅隐私)={uP:.4f} 隐私Bayes∈[{rP[0]:.4f},{rP[1]:.4f}] | U*(联合)={uJ:.4f} 隐私Bayes∈[{rJ[0]:.4f},{rJ[1]:.4f}]"
          f" | 稳健上升={rJ[0] > rP[1] + 1e-9}")
