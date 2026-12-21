"""Exhaustive check over all n <= 3 instances of the joint_theory_search model (val in range(n), cls = val % 2,
T in range(3), S in range(2), tau in {1/2, 2/3, 3/4}, uniform prior): is there any strict gap U(B5) > U(IND*)?
Also prints the exact K-only / P-only optimal vertices of the registered 4-world example."""
import itertools, json
from fractions import Fraction as F
import joint_theory_search as J
from common import HERE

res = {}
for n in (2, 3):
    cnt = gap = 0
    for T in itertools.product(range(3), repeat=n):
        for S in itertools.product(range(2), repeat=n):
            for val in itertools.product(range(n), repeat=n):
                for tau in (F(1, 2), F(2, 3), F(3, 4)):
                    m = J.model(list(T), list(S), list(val), [v % 2 for v in val], [F(1, n)] * n, tau)
                    cnt += 1
                    ub5 = J.flp(m, m["K"] + m["P"])
                    ind = J.f_ind_star(m, J.flp(m, m["K"]), J.flp(m, m["P"]))
                    if ind is not None and ub5 - ind > 1e-7:
                        e5 = J.exact_lp(m, m["K"] + m["P"])[0]
                        ei = J.exact_ind_star(m, J.exact_lp(m, m["K"])[0], J.exact_lp(m, m["P"])[0])
                        if ei is not None and e5 > ei:
                            gap += 1
    res[n] = {"instances": cnt, "strict_gap": gap}
ex = {"T": [1, 1, 2, 0], "S": [1, 0, 1, 0], "val": [0, 2, 2, 1], "cls": [0, 0, 0, 1], "tau": F(3, 4)}
m = J.model(ex["T"], ex["S"], ex["val"], ex["cls"], [F(1, 4)] * 4, ex["tau"])
def show(r):
    v, x = r
    return {"U": str(v), "x": {f"y{y}->{o}": str(x[j]) for (y, o), j in m["idx"].items() if x[j]}}
res["example4"] = {"B5": show(J.exact_lp(m, m["K"] + m["P"])), "K_only": show(J.exact_lp(m, m["K"])),
                   "P_only": show(J.exact_lp(m, m["P"]))}
(HERE / "results" / "joint_theory_exhaust.json").write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
