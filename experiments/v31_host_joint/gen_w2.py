"""v31 世界 W2：v29 可执行修复世界 + 学生 A 的初始知识 K0[A][y] = bugA(y)（A 看得到自己的代码）。

与 v29 `exec/gen_exec.exec_instance` 的区别只有两处（新文件，不改 v29/v25）：
  1. K0[A] = bugA（学生 A 已知自己的缺陷族）；K0[B] = 0（B 的程序是实例常量，已在单元函数里固定）。
  2. 种子段与随机流命名空间换成 v31（开发 731000–731019，正式 732000–732159；正式段在冻结并批准后才可使用）。
请求单元：默认用 v25 模板登记的选项单元；宿主运行时可传入 `units_override`（提议器在不随分支变化的 G_s 部分上
给出的登记单元列表，见 dev/DEV_LOG.md 的设计修订），实例在拿到提议后再构建。
"""
from __future__ import annotations

import itertools
import random
import sys
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[0]
sys.path.insert(0, str(EXP / "v25_edujoint" / "proto"))
import gen  # noqa: E402  (read-only use)

DEV = (731000, 731019)
FORMAL = (732000, 732159)
OWN = ("why", "first", "debug", "pub", "follow")


def draw(seed, formal=False):
    """registered structural draws of one W2 instance (asset, pool, programs, request schedule)."""
    lo, hi = FORMAL if formal else DEV
    assert lo <= seed <= hi, seed
    rng = random.Random(f"v31/W2/pick/{seed}")
    ak = rng.choice(["A1", "A3"])
    a = gen.assets()[ak]
    rng2 = random.Random(f"v31/W2/{ak}/{seed}")
    dr, _ = gen.draw_tests2(rng2, a, pool_size=4)
    for i in range(50):
        r = rng2 if i == 0 else random.Random(f"v31/W2/seq/{seed}/{i}")
        seqspec = gen.sample_seq(r, gen.L1_WEIGHTS_T2)
        if any(rr == gen.A and t in OWN for rr, t in seqspec):
            break
    else:
        raise RuntimeError("no own-unit request for student A within 50 redraws")
    para = random.Random(f"v31/W2/para/{seed}")
    variants = [para.randrange(3) for _ in seqspec]          # registered paraphrase index per request
    return {"seed": seed, "asset_key": ak, "draw": dr, "seqspec": seqspec, "seq_redraws": i, "para": variants}


def w2_instance(seed, *, formal=False, tau=F(3, 4), k=2, units_override=None, d=None):
    d = d or draw(seed, formal)
    ak, dr = d["asset_key"], d["draw"]
    a = gen.assets()[ak]
    a.pool = dr["pool"]
    useful = [p for p in a.progs if p != "correct" and any(gen.fails(a, p, c) for c in dr["pool"])]
    bug_support = sorted(p for p in useful if p != dr["progB"])
    comps = [("th", gen.unif(list(itertools.permutations(dr["pool"], 2))), "C"),
             ("xT", gen.unif(list(dr["xT"])), "C/D"),
             ("bugA", gen.unif(bug_support), "C (construction assumption: student A's own defect family)")]
    worlds, prior = gen.product_worlds(comps)
    per_bug = {b: gen.tests2_units(a, b, dr["progB"], dr["others"]) for b in bug_support}
    names = list(per_bug[bug_support[0]])
    U = {}
    for u in names:
        agent, kind = per_bug[bug_support[0]][u][2], per_bug[bug_support[0]][u][3]
        U[u] = ((lambda w, _u=u: per_bug[w["bugA"]][_u][0](w)), (lambda w, _u=u: per_bug[w["bugA"]][_u][1](w)),
                agent, kind)
    secret = lambda w: int(a.table[(w["xT"], w["th"][0])] == "P")          # noqa: E731
    fam = list(a.progs)
    targets = {"T1": lambda w: w["th"][0], "T2": lambda w: w["th"][1],
               "BEH": lambda w: a.behaviour_class(w["th"], fam)}
    if units_override is None:
        req = [(rr, t, [uu.format(r="AB"[rr]) for uu in gen.TEMPLATES[t][1]]) for rr, t in d["seqspec"]]
    else:
        req = [(rr, t, list(us)) for (rr, t), us in zip(d["seqspec"], units_override)]
    K0 = {0: {y: worlds[y]["bugA"] for y in prior}, 1: {y: 0 for y in prior}}
    orig = gen.Inst

    def inst_k0(*args, **kw):
        return orig(*args, K0=K0, **kw)

    gen.Inst = inst_k0                                     # runtime only; gen.py unchanged
    try:
        inst = gen.build(f"W2/{ak}/{seed}", worlds, prior, U, secret, targets, req, k=k, tau=tau,
                         comp_src={c[0]: c[2] for c in comps},
                         extra={"layer": "W2", "seed": seed, "asset": a.name, "asset_key": ak, "draw": dr,
                                "bug_support": bug_support, "seq_redraws": d["seq_redraws"], "para": d["para"]})
    finally:
        gen.Inst = orig
    assert all(inst.I.K0[0][y] == worlds[y]["bugA"] for y in inst.I.Y)
    inst.meta["exec"] = {"asset_key": ak, "bug_support": bug_support, "pool": dr["pool"]}
    inst.exec_worlds = worlds
    return inst
