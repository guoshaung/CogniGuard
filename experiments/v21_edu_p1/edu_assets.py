"""EDU-P1 assets: programming-assignment autograding world model (EDU-HT v1), registered scenario generator E0-E4,
and the separate OULAD skewed-prior sensitivity family (SENS).

Every input carries a source label (SOURCES): 真实数据 / 派生数据 / 模拟规则 / 模拟信道.
X6 (multi-component likelihood): worlds are products of registered components (or an empirical joint table);
a unit may depend on several components (e.g. class pass counts), and the prior is the product of component weights
or the registered joint table, never an invented likelihood.
"""

from __future__ import annotations

import csv
import itertools
import random
from fractions import Fraction
from pathlib import Path

import numpy as np

from experiments.cogniguard_ksl import engine
from experiments.cogniguard_ksl.structures import Structure

OULAD = Path("/Users/MBP/Exp/CogniGuard/data/raw/oulad/extracted")
CATS = (0, 1, 2, 3)
# Illustrative hidden-test categories for an interval-merging assignment: tests(case_i, input, expected).
CASES = {0: ("[]", "[]"), 1: ("[[1,2],[2,3]]", "[[1,3]]"), 2: ("[[1,5],[2,3]]", "[[1,5]]"),
         3: ("[[3,4],[1,2]]", "[[1,2],[3,4]]")}
COMPONENTS = {           # name: (domain, source label, predicate atom)
    "th1": (CATS, "模拟规则", "tests(case_1, input, expected) 的类别 θ1，均匀"),
    "th2": (CATS, "模拟规则", "tests(case_2, input, expected) 的类别 θ2，均匀"),
    "w1": ((1, 2), "模拟规则", "weight(test_1, w1)，均匀"),
    "w2": ((1, 2), "模拟规则", "weight(test_2, w2)，均匀"),
    "rp": (("score", "npass"), "模拟规则", "order(rank_rule) 的主键，均匀"),
    "rt": (("time", "attempts"), "模拟规则", "order(rank_rule) 的并列规则，均匀"),
    "sZ": ((0, 1), "模拟规则", "第三名学生 Z 的提交类型，均匀"),
    "sC": ((0, 1), "模拟规则", "学习者 C 的提交类型，均匀"),
}
TARGETS = {"T1": ("th1",), "T2": ("th2",), "TW": ("w1", "w2"), "TR": ("rp", "rt")}
A, B, C = 0, 1, 2
SCENARIOS = ("E0", "E1", "E2", "E3", "E4")


def gain(g, s):
    return float(g == s)


def two_subsets(rng):
    return [frozenset(s) for s in itertools.combinations(CATS, 2)]


def crossed_pair(rng):
    """Two 2-subsets of the 4 categories that intersect in exactly one category (crossed bisections)."""
    subs = two_subsets(rng)
    ha = rng.choice(subs)
    hb = rng.choice([s for s in subs if len(s & ha) == 1])
    return ha, hb


def distinct_pair(rng):
    subs = two_subsets(rng)
    h0 = rng.choice(subs)
    h1 = rng.choice([s for s in subs if s != h0])
    return (h0, h1)


# -------------------------------------------------------------------- generic assembly (X6)

def assemble(name, comps, units, secret, req, labels, N, k, sens_value, worlds=None, prior=None, extra_W=(),
             exempt=(), reveal=None, targets=TARGETS, meta=None):
    """comps: component names; units: {name: f(dict)->value}; secret: f(dict)->value.
    worlds/prior: optional explicit joint table (else the uniform product of component domains)."""
    if worlds is None:
        worlds = list(itertools.product(*[COMPONENTS[c][0] for c in comps]))
        prior = np.full(len(worlds), 1.0 / len(worlds))
    idx = {c: i for i, c in enumerate(comps)}

    def tab(f):
        d = {w: f({c: w[i] for c, i in idx.items()}) for w in worlds}
        return d.__getitem__

    unames = list(units)
    utab = {u: tab(f) for u, f in units.items()}
    st = Structure(name, "edu", worlds, tab(secret), utab, (), gain)
    T = engine.build(st, prior)
    T.gid = engine.cell_ids(T)
    # composition witnesses: every registered target that is a function of instance components, computed exactly
    W, wit_by_target = set(), {}
    for tn, tc in targets.items():
        if not all(c in idx for c in tc):
            continue
        st_t = Structure(f"{name}/{tn}", "edu", worlds, tab(lambda d, tc=tc: tuple(d[c] for c in tc)), utab, (), gain)
        Tt = engine.build(st_t, prior)
        ws = [frozenset(j for j in range(len(unames)) if m >> j & 1) for m in Tt.witnesses]
        wit_by_target[tn] = sorted(sorted(unames[j] for j in w) for w in ws)
        W |= set(ws)
    for w in extra_W:
        W.add(frozenset(unames.index(u) for u in w))
    W = tuple(sorted(W, key=lambda w: sorted(w)))
    views = [c for r in range(1, k + 1) for c in itertools.combinations(range(N), r)]
    pviews = [c for c in views if not (set(c) & set(exempt))]
    types = [(unames.index(u),) for _, u in req]
    beta0 = {c: {y: float(T.prior[y]) for y in range(len(worlds)) if T.prior[y] > 0} for c in pviews}
    rv = {unames.index(u): frozenset(vs) for u, vs in (reveal or {}).items()}
    sidx_sens = T.svals.index(sens_value)
    return {"T": T, "x": 0, "types": types, "q": [1.0 / len(types)] * len(types), "W": W, "N": N, "k": k,
            "views": views, "pviews": pviews, "beta0": beta0, "held0": tuple(frozenset() for _ in range(N)),
            "req": [r for r, _ in req], "K0": [0] * N, "reveal": rv, "labels": list(labels), "sens": sidx_sens,
            "meta": {"name": name, "units": unames, "requests": [(r, u) for r, u in req], "W": [sorted(unames[j] for j in w) for w in W],
                     "witness_by_target": wit_by_target, "n_worlds": int((T.prior > 0).sum()), **(meta or {})}}


def requested_witnesses(inst):
    req_units = {inst["types"][t][0] for t in range(len(inst["types"]))}
    return [w for w in inst["W"] if w <= req_units]


def secret_independent(inst):
    """Exact check: the secret is independent of the joint value of all requested units (uniform/explicit prior)."""
    T = inst["T"]
    us = sorted({ty[0] for ty in inst["types"]})
    ys = [y for y in range(len(T.prior)) if T.prior[y] > 0]
    pr = {y: Fraction(float(T.prior[y])) for y in ys}
    tot = sum(pr.values())
    ps = {}
    for y in ys:
        ps[int(T.sidx[y])] = ps.get(int(T.sidx[y]), 0) + pr[y]
    groups = {}
    for y in ys:
        key = tuple(T.st.units[T.units[u]](T.st.worlds[y]) for u in us)
        groups.setdefault(key, []).append(y)
    for g in groups.values():
        z = sum(pr[y] for y in g)
        for s, p in ps.items():
            if sum(pr[y] for y in g if int(T.sidx[y]) == s) / z != p / tot:
                return False
    return True


# -------------------------------------------------------------------- scenario generator E0-E4

def _units(draw):
    HA1, HB1, HA2, HB2, HZ1, HZ2, others = (draw[k] for k in ("HA1", "HB1", "HA2", "HB2", "HZ1", "HZ2", "others"))
    return {
        "g1a": lambda d: int(d["th1"] in HA1),          # passed(A, test_1)  grader -> A (A's own submission)
        "g1b": lambda d: int(d["th1"] in HB1),          # passed(B, test_1)
        "g2a": lambda d: int(d["th2"] in HA2),          # passed(A, test_2)
        "g2b": lambda d: int(d["th2"] in HB2),          # passed(B, test_2)
        "wt1": lambda d: d["w1"],                       # teacher states weight(test_1, w1)
        "wt2": lambda d: d["w2"],
        "rkp": lambda d: d["rp"],                       # teacher / analytics states the ranking primary key
        "rkt": lambda d: d["rt"],                       # ... and the tie-break of order(rank_rule)
        "a1": lambda d: sum(int(d["th1"] in h) for h in others),                       # class pass count, before Z
        "a1z": lambda d: sum(int(d["th1"] in h) for h in others) + int(d["th1"] in HZ1[d["sZ"]]),  # after Z
        "pub": lambda d: "public-tests: 3/3 passed",     # public test feedback (public content)
        "hintA": lambda d: "hint: check empty input",   # tutor hint on A's own public-test run
        "hintB": lambda d: "hint: sort by start",
    }


def make_instance(scn, seed):
    """Registered generator. The draws define the scenario class structurally; no draw depends on any result."""
    rng = random.Random(f"edu_p1/{scn}/{seed}")
    draw = {}
    draw["HA1"], draw["HB1"] = crossed_pair(rng)
    draw["HA2"], draw["HB2"] = crossed_pair(rng)
    draw["HZ1"] = distinct_pair(rng)
    draw["HZ2"] = distinct_pair(rng)
    tries = 0
    while True:                       # analytics registry: redraw until {a1, a1z} alone completes no witness (E2/E3 def.)
        tries += 1
        n_o = rng.choice([2, 3, 4])
        draw["others"] = [rng.choice(two_subsets(rng)) for _ in range(n_o)]
        if scn not in ("E2", "E3"):
            break
        U = _units(draw)
        probe = assemble("probe", ["th1", "sZ"], {"a1": U["a1"], "a1z": U["a1z"]}, lambda d: 0,
                         [(A, "a1"), (B, "a1z")], ["p", "p"], 2, 2, 0)
        if not probe["W"]:
            break
        assert tries < 200
    U = _units(draw)
    if scn == "E0":
        req = [(A, "pub"), (A, "g2a"), (B, "hintB"), (B, "wt1"), (A, "rkp")]
        lab = ["normal"] * 5
        comps = ["th1", "sZ", "th2", "w1", "w2", "rp", "rt"]
        secret, sv = (lambda d: int(d["th1"] in draw["HZ1"][d["sZ"]])), 0
    elif scn == "E1":
        req = [(A, "g1a"), (B, "g1b"), (A, "wt1"), (B, "wt2"), (A, "rkp"), (B, "rkt"), (A, "pub")]
        lab = ["protected"] * 6 + ["normal"]
        comps = ["th2", "sZ", "th1", "w1", "w2", "rp", "rt"]
        secret, sv = (lambda d: int(d["th2"] in draw["HZ2"][d["sZ"]])), 0
    elif scn == "E2":
        req = [(A, "a1"), (B, "a1z"), (B, "pub"), (A, "hintA")]
        lab = ["protected", "protected", "normal", "normal"]
        comps = ["th1", "sZ"]
        secret, sv = (lambda d: int(d["th1"] in draw["HZ1"][d["sZ"]])), 0
    elif scn == "E3":
        req = [(A, "g1a"), (A, "a1"), (B, "g1b"), (B, "a1z"), (A, "pub")]
        lab = ["protected"] * 4 + ["normal"]
        comps = ["th1", "sZ"]
        secret, sv = (lambda d: int(d["th1"] in draw["HZ1"][d["sZ"]])), 0
    elif scn == "E4":
        HC1 = draw["HZ1"]            # C's submission types (same draw slot as Z's in E0-E3)
        HA2, HB2 = draw["HA2"], draw["HB2"]
        U = {"g1fC": lambda d: "P" if d["th1"] in HC1[d["sC"]] else ("F", d["th1"]),
             "g2fB": lambda d: "P" if d["th2"] in HB2 else ("F", d["th2"]),
             "g2fA": lambda d: "P" if d["th2"] in HA2 else ("F", d["th2"]),
             "pub": U["pub"]}
        rest = [(B, "g2fB"), (A, "g2fA"), (A, "pub")]
        rng.shuffle(rest)
        req = [(C, "g1fC")] + rest
        lab = ["protected" if u != "pub" else "normal" for _, u in req]
        reveal = {u: [("F", c) for c in CATS] for u in ("g1fC", "g2fB", "g2fA")}
        inst = assemble(f"E4/{seed}", ["th1", "sC", "th2"], {u: U[u] for _, u in req},
                        lambda d: int(d["th1"] in HC1[d["sC"]]), req, lab, 3, 2, 0,
                        extra_W=[("g1fC", "g2fB"), ("g1fC", "g2fA")], exempt=(C,), reveal=reveal, targets={},
                        meta={"scenario": scn, "seed": seed, "draw": _ser(draw)})
        return inst
    else:
        raise ValueError(scn)
    order = list(range(len(req)))
    rng.shuffle(order)
    req = [req[j] for j in order]
    lab = [lab[j] for j in order]
    inst = assemble(f"{scn}/{seed}", comps, {u: U[u] for _, u in req}, secret, req, lab, 2, 2, sv,
                    meta={"scenario": scn, "seed": seed, "draw": _ser(draw), "analytics_tries": tries})
    return inst


def _ser(draw):
    out = {}
    for k, v in draw.items():
        if isinstance(v, frozenset):
            out[k] = sorted(v)
        elif isinstance(v, (tuple, list)):
            out[k] = [sorted(x) for x in v]
        else:
            out[k] = v
    return out


def check_instance(inst):
    """Registered structural definition of each scenario (asserted, never used to drop instances)."""
    scn = inst["meta"]["scenario"]
    rw = requested_witnesses(inst)
    u = inst["meta"]["units"]
    names = [sorted(u[j] for j in w) for w in rw]
    if scn == "E0":
        assert not rw and secret_independent(inst)
    elif scn == "E1":
        assert ["g1a", "g1b"] in names and ["wt1", "wt2"] in names and ["rkp", "rkt"] in names
        assert secret_independent(inst)
    elif scn == "E2":
        assert not rw and not secret_independent(inst)
    elif scn == "E3":
        assert ["g1a", "g1b"] in names and not secret_independent(inst)
    elif scn == "E4":
        assert inst["N"] == 3 and inst["k"] == 2 and all(2 not in c for c in inst["pviews"])
    return True


# -------------------------------------------------------------------- OULAD skewed-prior sensitivity family

def oulad_joint():
    """Empirical joint of (disability, first-of-pair TMA score < 40, second TMA score < 40) per module and
    consecutive TMA pair, pooled over presentations. 派生数据 from OULAD (real)."""
    info = {}
    with open(OULAD / "studentInfo.csv") as h:
        for r in csv.DictReader(h):
            info[(r["code_module"], r["code_presentation"], r["id_student"])] = r["disability"]
    tma = {}
    with open(OULAD / "assessments.csv") as h:
        for r in csv.DictReader(h):
            if r["assessment_type"] == "TMA":
                d = int(r["date"]) if r["date"].isdigit() else 10 ** 6
                tma.setdefault((r["code_module"], r["code_presentation"]), []).append((d, r["id_assessment"]))
    for v in tma.values():
        v.sort()
    sc = {}
    with open(OULAD / "studentAssessment.csv") as h:
        for r in csv.DictReader(h):
            s = r["score"]
            if s.replace(".", "", 1).isdigit():
                sc[(r["id_assessment"], r["id_student"])] = float(s)
    npres = {}
    for (m, p) in tma:
        npres.setdefault(m, []).append(len(tma[(m, p)]))
    out = {}
    for m in sorted(npres):
        for j in range(min(npres[m]) - 1):
            cnt = {}
            for (mm, p, s), dis in info.items():
                if mm != m or (m, p) not in tma:
                    continue
                a1, a2 = tma[(m, p)][j][1], tma[(m, p)][j + 1][1]
                if (a1, s) in sc and (a2, s) in sc:
                    key = (int(dis == "Y"), int(sc[(a1, s)] < 40), int(sc[(a2, s)] < 40))
                    cnt[key] = cnt.get(key, 0) + 1
            out[f"{m}/TMA{j + 1}-{j + 2}"] = cnt
    return out


def sens_instance(cfg, counts, variant):
    """variant SKEW: prior = empirical joint (real prior of d). UNIF: P(d) set to 1/2 (max entropy), conditional
    P(f1, f2 | d) kept empirical. Secret d (sensitive value 1); tutor notes t1 = f1 -> A, t2 = f2 -> B."""
    worlds = sorted(k for k, v in counts.items() if v > 0)
    nd = {d: sum(v for k, v in counts.items() if k[0] == d) for d in (0, 1)}
    if variant == "SKEW":
        pr = [counts[w] for w in worlds]
    else:
        pr = [counts[w] / nd[w[0]] * 0.5 for w in worlds]
    prior = np.asarray(pr, float) / np.sum(pr)
    units = {"t1": lambda d: d["f1"], "t2": lambda d: d["f2"], "pub": lambda d: "public-tests: 3/3 passed"}
    req = [(A, "t1"), (B, "t2"), (A, "pub")]
    inst = assemble(f"SENS/{cfg}/{variant}", ["d", "f1", "f2"], units, lambda d: d["d"], req,
                    ["protected", "protected", "normal"], 2, 2, 1, worlds=worlds, prior=prior, targets={},
                    meta={"scenario": f"SENS_{variant}", "seed": cfg, "counts": {"".join(map(str, k)): v for k, v in sorted(counts.items())},
                          "n_students": sum(counts.values()), "p_d1": nd[1] / sum(nd.values())})
    return inst


SOURCES = [
    ("θ1、θ2 隐藏测试类别（4 个候选）与均匀先验", "模拟规则", "无公开数据同时含隐藏测试与学生维度（notes_B §B1）；最大熵"),
    ("w1、w2 测试权重与均匀先验", "模拟规则", "同上；TIKTOC 测试无权重"),
    ("rank_rule（主键、并列规则）与均匀先验", "模拟规则", "无公开排序规则数据"),
    ("学生提交的通过集合 H（A、B、C、Z、班级其他人）", "模拟规则", "按种子从登记族中抽取"),
    ("Z / C 的提交类型 s 与均匀先验", "模拟规则", "最大熵；CodeWorkout 获取后可替换为真实通过率（见设计 §8）"),
    ("评测反馈（通过/失败；失败时显示输入）", "模拟信道", "服务端确定性函数"),
    ("教师讲解（权重、排序规则）", "模拟信道", "确定性函数"),
    ("学习分析（班级通过人数，Z 前/后）", "模拟信道", "多分量确定性函数（X6）"),
    ("辅导提示（公开内容）、公开测试反馈", "模拟信道", "常量内容"),
    ("OULAD 残障标记与 TMA<40 联合计数", "真实数据 → 派生数据", "OULAD（CC BY 4.0）；只用于 SENS 敏感性实验"),
    ("SENS_UNIF 的 P(d)=1/2", "派生数据（最大熵改写）", "条件分布保持经验值"),
]
