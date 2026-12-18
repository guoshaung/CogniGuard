"""v29 可执行任务补充验证：实例生成（新文件，不修改 v25 gen.py；只调用其函数）。

与 v25 `tests2_instance` 的唯一区别：学生 A 的缺陷族 b 不再是实例常量，而是世界分量 `bugA`，
取值 = 在本实例候选池上至少失败一个类别、且不同于学生 B 缺陷族的全部缺陷族（均匀先验，构造假设 C 类）。
所有反馈单元的语义与 v25 完全相同：对每个可能的 b 调用 v25 `tests2_units(a, b, progB, others)`，
再按世界中的 bugA 分派。资产只用 A1（count_in_range）与 A3（merge_intervals）。
种子：开发 680240–680279；正式 705000–705199（需另行批准后使用）。
"""
from __future__ import annotations

import random
import sys
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
sys.path.insert(0, str(EXP / "v25_edujoint" / "proto"))
import gen  # noqa: E402  (read-only use)

DEV = (680240, 680279)
FORMAL = (705000, 705199)


def exec_instance(seed, *, formal=False, tau=F(1, 2), k=2):
    lo, hi = FORMAL if formal else DEV
    assert lo <= seed <= hi, seed
    rng = random.Random(f"v29/EXEC/pick/{seed}")
    ak = rng.choice(["A1", "A3"])
    a = gen.assets()[ak]
    rng2 = random.Random(f"v29/EXEC/{ak}/{seed}")
    dr, tries = gen.draw_tests2(rng2, a, pool_size=4)
    a.pool = dr["pool"]
    useful = [p for p in a.progs if p != "correct" and any(gen.fails(a, p, c) for c in dr["pool"])]
    bug_support = sorted(p for p in useful if p != dr["progB"])
    comps = [("th", gen.unif(list(__import__("itertools").permutations(dr["pool"], 2))), "C"),
             ("xT", gen.unif(list(dr["xT"])), "C/D"),
             ("bugA", gen.unif(bug_support), "C (construction assumption: student A's own defect family)")]
    worlds, prior = gen.product_worlds(comps)
    per_bug = {b: gen.tests2_units(a, b, dr["progB"], dr["others"]) for b in bug_support}
    names = list(per_bug[bug_support[0]])
    U = {}
    for u in names:
        agent, kind = per_bug[bug_support[0]][u][2], per_bug[bug_support[0]][u][3]
        U[u] = ((lambda d, _u=u: per_bug[d["bugA"]][_u][0](d)), (lambda d, _u=u: per_bug[d["bugA"]][_u][1](d)),
                agent, kind)
    secret = lambda d: int(a.table[(d["xT"], d["th"][0])] == "P")          # noqa: E731  (same as v25)
    fam = list(a.progs)
    targets = {"T1": lambda d: d["th"][0], "T2": lambda d: d["th"][1],
               "BEH": lambda d: a.behaviour_class(d["th"], fam)}
    # request sequence: v25 layer-1 rule; structural condition (outcome-independent): student A asks at least one
    # request that contains one of A's own units (why / first / debug / pub / follow); redraw from a sub-stream otherwise
    for i in range(50):
        r = rng2 if i == 0 else random.Random(f"v29/EXEC/seq/{seed}/{i}")
        seqspec = gen.sample_seq(r, gen.L1_WEIGHTS_T2)
        if any(rr == gen.A and t in ("why", "first", "debug", "pub", "follow") for rr, t in seqspec):
            break
    else:
        raise RuntimeError("no own-unit request for student A within 50 redraws")
    req = [(rr, t, [uu.format(r="AB"[rr]) for uu in gen.TEMPLATES[t][1]]) for rr, t in seqspec]
    inst = gen.build(f"EXEC/{ak}/{seed}", worlds, prior, U, secret, targets, req, k=k, tau=tau,
                     comp_src={c[0]: c[2] for c in comps},
                     extra={"layer": "EXEC", "seed": seed, "asset": a.name, "asset_key": ak, "draw": dr,
                            "bug_support": bug_support, "seq_redraws": i})
    inst.meta["exec"] = {"asset_key": ak, "bug_support": bug_support, "pool": dr["pool"]}
    inst.exec_worlds = worlds                     # world dicts by index (runtime attribute; not serialised)
    return inst
