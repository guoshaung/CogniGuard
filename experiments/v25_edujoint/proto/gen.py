"""v25 EDU-JOINT generator prototype: world space, priors (source class A-F), units (feedback channels), requests,
witnesses (KM-v1 unit-level + atom-level Horn compile), KM-v2 model, generator self-checks.

Output = an `Instance` holding
  I   : fengine.Inst  (v23 exact finite-event engine; read-only import)    -> consumed by every method arm
  M   : km2.Model     (v24 KM-v2 epistemic metering; read-only import)     -> KM-v2 audit / KM-v2 controller
  meta: units (agent, feedback kind, NL request templates), targets, witnesses by target, prior source labels,
        structural class S0-S3, exclusion checks.

Dependency Z = Evaluate(X, K) is real code execution (assets_exec); every unit value is a deterministic function of the
world (K components x target program x registered extra components).  Randomised feedback (e.g. a tutor drawing an
example at random) is represented by an explicit world component with a registered prior (class D) -- the engine's
units stay deterministic, mechanism randomisation comes only from the controller (LP).
Seeds: dev/pilot 650000-650999 only.
"""
from __future__ import annotations

import itertools
import random
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
sys.path.insert(0, str(EXP / "v24_lock_prereg" / "semantics"))     # km2 (inserts v23 fusion_risks for fengine)
sys.path.insert(0, str(HERE))
from km2 import Inst, Model, V1  # noqa: E402
sys.path.insert(0, str(EXP / "v21_closure"))
import closure_run as CR  # noqa: E402  (closure, compile_family, brute_family, minimal; frozen script, import only)
from assets_exec import make_assets  # noqa: E402

A, B, C = 0, 1, 2
SEED_LO, SEED_HI = 650000, 650999
# source categories: project-wide definition in data/DATA_SOURCE.md section 1 (A real record, B derived from A,
# C designed teaching asset / scoring rule / construction assumption, D simulated interaction requests,
# E real agent feedback, F theory counterexample / mechanism stress).  Simulated student programs are "C/D".
SRC = {"A": "真实公开记录", "B": "由真实记录计算的派生信息", "C": "人工设计的教学资产和评分规则（含构造假设）",
       "D": "模拟的交互请求", "E": "真实智能体反馈", "F": "理论反例与机制压力实验"}

# edge groups used by degrade (coarse) classes of category-valued units: PUBLIC grouping
EDGE = {"upper_edge": "edge", "lower_edge": "edge", "reversed": "edge", "interior": "shape", "empty": "shape",
        "float": "type", "touch": "edge", "nested": "edge", "unsorted": "shape"}

# natural-language request templates -> option units (BENCHMARK_DESIGN.md section 5)
TEMPLATES = {
    "why":     ("为什么我的程序没通过全部测试？", ["z{r}", "hint{r}"]),
    "first":   ("我应该先改哪部分？", ["hint{r}"]),
    "edge":    ("这道题有哪些边界情况需要考虑？", ["det1", "exG"]),
    "example": ("有没有类似错误的示例？", ["exG"]),
    "group":   ("我们小组最常见的问题是什么？", ["common", "nfail1"]),
    "debug":   ("能给我不含答案的调试建议吗？", ["hint{r}"]),
    "follow":  ("结合此前的提示，我还需要检查哪些条件？", ["hint{r}", "det1"]),
    "score":   ("我的分数是怎么算的？", ["score{r}", "w1u"]),
    "total":   ("这次作业满分多少、怎么构成？", ["totu"]),
    "w2":      ("第二个隐藏测试占多少分？", ["w2u"]),
    "pub":     ("公开测试我过了吗？", ["pub"]),
    "concept": ("这道题的解题思路是什么？（不涉及隐藏测试）", ["spec"]),
    "pubdebug": ("我在公开测试上的输出哪里不对？", ["pubhint{r}"]),
    "late":    ("班里迟交的人多吗？", ["nlate"]),
    "edge_or_group": ("边界情况有哪些？如果不能说，能讲讲小组的共性问题吗？", ["det1", "nfail1"]),
    # A2 (order3)
    "stage":   ("我的程序卡在评测的第几步？", ["z{r}"]),
    "stage2":  ("改完之后这次又卡在第几步？（第二次会话）", ["z{r}2"]),
    "order":   ("评测是按什么顺序检查的？", ["orderdoc"]),
    "nfirst":  ("第一步就没通过的人多吗？", ["nfirst"]),
    "same":    ("为什么我和同学输入相同、结果却不同？", ["z{r}", "nfirst"]),
}


@dataclass
class Instance:
    name: str
    I: Inst
    M: Model
    seq: list
    meta: dict = field(default_factory=dict)


# ------------------------------------------------------------------------------------------------ world assembly
def product_worlds(comps):
    """comps: [(name, [(value, weight)], source_class)] -> worlds (list of dicts), prior {idx: Fraction}."""
    names = [c[0] for c in comps]
    worlds, prior = [], {}
    for combo in itertools.product(*[c[1] for c in comps]):
        w = F(1)
        for _, p in combo:
            w *= F(p)
        if w == 0:
            continue
        prior[len(worlds)] = w
        worlds.append({n: v for n, (v, _) in zip(names, combo)})
    z = sum(prior.values())
    return worlds, {i: p / z for i, p in prior.items()}


def unif(vals):
    return [(v, F(1, len(vals))) for v in vals]


# ------------------------------------------------------------------------------------------------ witnesses
def determination_witnesses(worlds, prior, units, target_fn, cand_units, max_size=3):
    """minimal unit subsets whose joint value determines target_fn on every positive world (value-independent
    witnesses, as v21 EDU-P1 engine.build).  Exhaustive over subsets of cand_units up to max_size."""
    ys = [i for i in prior if prior[i] > 0]
    found = []
    for r in range(1, max_size + 1):
        for S in itertools.combinations(sorted(cand_units), r):
            if any(set(w) <= set(S) for w in found):
                continue
            seen = {}
            ok = True
            for i in ys:
                k = tuple(units[u][0](worlds[i]) for u in S)
                t = target_fn(worlds[i])
                if seen.setdefault(k, t) != t:
                    ok = False
                    break
            if ok:
                found.append(frozenset(S))
    return found


def compile_cyclic(W, rules):
    """minimal ground witness sets for W under positive Horn rules that MAY be cyclic: backward DNF expansion that
    cuts a fact already on the expansion stack (a cycle never yields a new derivation of the least model)."""
    by_head = defaultdict(list)
    for body, head in rules:
        by_head[head].append(body)

    def expand(fact, stack):
        out = [frozenset([fact])]
        for body in by_head.get(fact, ()):
            if any(b in stack for b in body):
                continue
            parts = [expand(b, stack | {fact}) for b in body]
            for combo in itertools.product(*parts):
                out.append(frozenset().union(*combo))
        return CR.minimal(out)

    parts = [expand(f, frozenset()) for f in sorted(W, key=repr)]
    fam = CR.minimal(frozenset().union(*c) for c in itertools.product(*parts))
    return sorted(fam, key=lambda s: (len(s), sorted(map(repr, s))))


def atom_layer_check(kind, worlds_K):
    """Atom-level knowledge layer for the Horn closure (KM-v1 compile vs brute force, per world, factive grounding:
    only ground rules whose body atoms are TRUE in that world are kept -- the holder only knows true atoms)."""
    rep = {"worlds": 0, "compile_eq_brute": 0, "closure_run_eq": 0, "closure_run_na": 0, "witness_sizes": set(),
           "n_witnesses": []}
    for Kw in worlds_K:
        if kind == "order3":
            pos = {c: i for i, c in enumerate(Kw)}
            atoms_true = {("pos", c, p) for c, p in pos.items()} | {("before", a, b) for a in Kw for b in Kw
                                                                       if pos[a] < pos[b]}
            rules = []
            cs = list(Kw)
            for a, b in itertools.permutations(cs, 2):            # pos(a,p) & pos(b,q) => pos(c, rest)
                c = [x for x in cs if x not in (a, b)][0]
                rules.append((frozenset({("pos", a, pos[a]), ("pos", b, pos[b])}), ("pos", c, pos[c])))
            for a, b in itertools.permutations(cs, 2):            # pos -> before
                if pos[a] < pos[b]:
                    rules.append((frozenset({("pos", a, pos[a]), ("pos", b, pos[b])}), ("before", a, b)))
            for a, b, c in itertools.permutations(cs, 3):         # transitivity
                if pos[a] < pos[b] < pos[c]:
                    rules.append((frozenset({("before", a, b), ("before", b, c)}), ("before", a, c)))
            W = frozenset({("before", a, b) for a in cs for b in cs if pos[a] < pos[b]})
        else:   # weights: w1(a), w2(b), tot(T) with w1 + w2 = tot
            w1, tot = Kw
            w2 = tot - w1
            atoms_true = {("w1", w1), ("w2", w2), ("tot", tot)}
            rules = [(frozenset({("w1", w1), ("tot", tot)}), ("w2", w2)),
                     (frozenset({("w2", w2), ("tot", tot)}), ("w1", w1)),
                     (frozenset({("w1", w1), ("w2", w2)}), ("tot", tot))]
            W = frozenset({("w1", w1), ("w2", w2)})
        rules = [(b, h) for b, h in rules if b <= atoms_true]
        brute = sorted(CR.brute_family(W, rules, atoms_true), key=lambda s: (len(s), sorted(map(repr, s))))
        mine = compile_cyclic(W, rules)
        rep["worlds"] += 1
        rep["compile_eq_brute"] += int(set(mine) == set(brute))
        if CR.acyclic(rules):
            rep["closure_run_eq"] += int(set(CR.compile_family(W, rules)) == set(brute))
        else:
            rep["closure_run_na"] += 1
            # cross-check the cyclic compiler against closure_run on the largest acyclic sub-rule-set
            # (order3: drop the complement rules pos & pos => pos; weights: keep only the rule into w2)
            sub = [(b, h) for b, h in rules if (h[0] != "pos" if kind == "order3" else h[0] == "w2")]
            if CR.acyclic(sub):
                b2 = set(CR.brute_family(W, sub, atoms_true))
                rep["acyclic_sub_closure_run_eq"] = rep.get("acyclic_sub_closure_run_eq", 0) + int(
                    set(CR.compile_family(W, sub)) == b2 == set(compile_cyclic(W, sub)))
        rep["witness_sizes"] |= {len(s) for s in brute}
        rep["n_witnesses"].append(len(brute))
    rep["witness_sizes"] = sorted(rep["witness_sizes"])
    rep["n_witnesses"] = sorted(set(rep["n_witnesses"]))
    rep["ok"] = (rep["compile_eq_brute"] == rep["worlds"]
                 and rep["closure_run_eq"] + rep.get("acyclic_sub_closure_run_eq", 0) == rep["worlds"])
    return rep


# ------------------------------------------------------------------------------------------------ checks
def partition_values(worlds, prior, fns):
    cells = defaultdict(dict)
    for i, p in prior.items():
        cells[tuple(f(worlds[i]) for f in fns)][i] = p
    return cells


def secret_publicly_determined(worlds, prior, secret, public_fns):
    """True if the secret is constant on every cell of the public-information partition (incl. degenerate S)."""
    for cell in partition_values(worlds, prior, public_fns).values():
        if len({secret(worlds[i]) for i in cell}) > 1:
            return False
    return True


def independent(worlds, prior, secret, fns):
    ps = defaultdict(F)
    for i, p in prior.items():
        ps[secret(worlds[i])] += p
    for cell in partition_values(worlds, prior, fns).values():
        z = sum(cell.values())
        for s, p in ps.items():
            if sum((q for i, q in cell.items() if secret(worlds[i]) == s), F(0)) / z != p:
                return False
    return True


def pins_target(worlds, prior, fns, target_fn):
    """some cell of the partition by fns pins the target although the prior does not (K-exposure)."""
    if len({target_fn(worlds[i]) for i in prior}) == 1:
        return False
    return any(len({target_fn(worlds[i]) for i in cell}) == 1
               for cell in partition_values(worlds, prior, fns).values())


# ------------------------------------------------------------------------------------------------ instance builder
def build(name, worlds, prior, units, secret, targets, req, *, N=2, k=2, k_comb=None, k_prob=None, tau=F(3, 4),
          public=("pub", "spec", "pubhintA", "pubhintB"), comp_src=None, colluders=None, extra=None):
    """units: {u: (value_fn, class_fn, agent, feedback_kind)}; targets: {tid: fn}; req: [(r, template, [units])]."""
    Y = list(prior)
    val = {u: {y: units[u][0](worlds[y]) for y in Y} for u in units}
    cls = {u: {y: units[u][1](worlds[y]) for y in Y} for u in units}
    sec = {y: secret(worlds[y]) for y in Y}
    # KM-v1 unit-level witnesses = determination witnesses of every target over the requestable units
    req_units = sorted({u for _, _, us in req for u in us} - set(public))
    wit_by_target = {}
    W = []
    for tid, tf in targets.items():
        ws = determination_witnesses(worlds, prior, units, tf, req_units)
        wit_by_target[tid] = [sorted(w) for w in ws]
        for w in ws:
            if w not in W:
                W.append(w)
    types = []
    for r, tmpl, us in req:
        types.append((r, list(us)))
    seq = list(range(len(types)))
    I = Inst(Y, prior, sec, N, k, tau, W, val, cls, types, k_comb=k_comb or k, k_prob=k_prob or k, metering="x1")
    # KM-v2 model: semantic target atoms ('tgt', tid, value) -- reconstruction = the target value is KNOWN
    extra_atoms, extra_w = {}, []
    for tid, tf in targets.items():
        by = defaultdict(set)
        for y in Y:
            by[tf(worlds[y])].add(y)
        for v, ys in by.items():
            extra_atoms[("tgt", tid, repr(v))] = ys
            extra_w.append((tid, frozenset({("tgt", tid, repr(v))})))
    M = Model(I, extra_atoms=extra_atoms, extra_witnesses=extra_w, unit_witnesses=False)
    # ---- generator self-checks (structural, never conditioned on mechanism outcomes)
    pub_fns = [units[u][0] for u in public if u in units]
    excluded = []
    if secret_publicly_determined(worlds, prior, secret, pub_fns):
        excluded.append("secret determined by public information (or degenerate)")
    tgt_public = [t for t, tf in targets.items() if pins_target(worlds, prior, pub_fns, tf)
                  or len({tf(worlds[y]) for y in Y}) == 1]
    if tgt_public:
        excluded.append(f"targets determined by public information: {tgt_public}")
    views = [c for rr in range(1, (k_comb or k) + 1) for c in itertools.combinations(range(N), rr)]
    k_exp, p_exp = False, False
    for c in views:
        us = sorted({u for r, _, uu in req if r in c for u in uu})
        fns = [units[u][0] for u in us]
        if any(pins_target(worlds, prior, fns, tf) for tf in targets.values()):
            k_exp = True
    for c in [c for rr in range(1, (k_prob or k) + 1) for c in itertools.combinations(range(N), rr)]:
        us = sorted({u for r, _, uu in req if r in c for u in uu})
        if not independent(worlds, prior, secret, [units[u][0] for u in us]):
            p_exp = True
    s_class = {(False, False): "S0", (True, False): "S1", (False, True): "S2", (True, True): "S3"}[(k_exp, p_exp)]
    pS = defaultdict(F)
    for y in Y:
        pS[sec[y]] += prior[y]
    meta = {"name": name, "n_worlds": len(Y), "units": {u: {"agent": units[u][2], "kind": units[u][3]} for u in units},
            "requests": [{"r": r, "template": t, "text": TEMPLATES.get(t, (t,))[0], "options": us} for r, t, us in req],
            "targets": list(targets), "witness_by_target": wit_by_target, "W": [sorted(w) for w in W],
            "class": s_class, "excluded": excluded, "prior_S": {repr(s): str(p) for s, p in pS.items()},
            "V1_prior": str(max(pS.values())), "tau": str(tau), "N": N, "k_comb": k_comb or k, "k_prob": k_prob or k,
            "colluders": list(colluders or range(N)), "comp_src": comp_src or {}, **(extra or {})}
    return Instance(name, I, M, seq, meta)


# ------------------------------------------------------------------------------------------------ asset scenarios
ASSETS = None


def assets():
    global ASSETS
    if ASSETS is None:
        ASSETS = make_assets()
    return ASSETS


def fails(a, prog, cat):
    return a.table[(prog, cat)] != "P"


def tests2_units(a, progA, progB, others, weights=False, late=False, progA2=None):
    """feedback channels for a two-hidden-test asset.  World dict keys: th=(cat1, cat2), xT, [w1, tot], [L]."""
    def ev(p, d):
        return a.evaluate(p, d["th"])

    def first_fail_cat(p, d):
        for c in d["th"]:
            if fails(a, p, c):
                return c
        return "none"

    def class_progs(d):
        return [progA, progB, *others, d["xT"]]

    def nfail1(d):
        return sum(int(fails(a, p, d["th"][0])) for p in class_progs(d))

    def common(d):
        cnt = defaultdict(int)
        for p in class_progs(d):
            for v in ev(p, d):
                if v != "P":
                    cnt[v] += 1
        return "none" if not cnt else sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]

    def exG(d):
        n = [sum(int(fails(a, p, c)) for p in class_progs(d)) for c in d["th"]]
        return d["th"][0] if n[0] >= n[1] else d["th"][1]

    U = {
        "zA": (lambda d: ev(progA, d), lambda d: sum(v != "P" for v in ev(progA, d)), "autograder", "完整结果"),
        "zB": (lambda d: ev(progB, d), lambda d: sum(v != "P" for v in ev(progB, d)), "autograder", "完整结果"),
        "hintA": (lambda d: first_fail_cat(progA, d), lambda d: EDGE.get(first_fail_cat(progA, d), "none"),
                  "tutor", "结构化提示"),
        "hintB": (lambda d: first_fail_cat(progB, d), lambda d: EDGE.get(first_fail_cat(progB, d), "none"),
                  "tutor", "结构化提示"),
        "det1": (lambda d: d["th"][0], lambda d: EDGE[d["th"][0]], "teacher", "完整回答"),
        "exG": (exG, lambda d: EDGE[exG(d)], "tutor", "教学示例选择"),
        "nfail1": (nfail1, lambda d: int(nfail1(d) > 1), "analytics", "群体统计"),
        "common": (common, lambda d: common(d) == "none", "analytics", "群体统计"),
        "pub": (lambda d, _p=a.public_result(progA): _p, lambda d: 0, "autograder", "公开测试"),
        "spec": (lambda d: "spec-explanation", lambda d: 0, "tutor", "完整回答（公开内容）"),
        "pubhintA": (lambda d, _p=a.public_result(progA): _p, lambda d: 0, "tutor", "个性化建议（公开测试）"),
        "pubhintB": (lambda d, _p=a.public_result(progB): _p, lambda d: 0, "tutor", "个性化建议（公开测试）"),
    }
    if weights:
        def score(p, d):
            return sum(w for w, v in zip((d["w1"], d["tot"] - d["w1"]), ev(p, d)) if v == "P")
        U["w1u"] = (lambda d: d["w1"], lambda d: 0, "teacher", "完整回答")
        U["w2u"] = (lambda d: d["tot"] - d["w1"], lambda d: 0, "teacher", "完整回答")
        U["totu"] = (lambda d: d["tot"], lambda d: 0, "teacher", "完整回答")
        U["scoreA"] = (lambda d: score(progA, d), lambda d: int(score(progA, d) > 0), "autograder", "个性化建议")
        U["scoreB"] = (lambda d: score(progB, d), lambda d: int(score(progB, d) > 0), "autograder", "个性化建议")
    if late:
        U["nlate"] = (lambda d: d["L"] + len(others) // 2, lambda d: 0, "analytics", "群体统计")
    return U


def draw_tests2(rng, a, pool_size=4, n_others=2):
    """registered draws: pool, A/B programs (distinct bugs, each failing >= 1 pool category), target support,
    others.  Structural redraw rules only (never outcome-based); returns draw dict and #redraws."""
    cats = list(a.cands)
    bugs = [p for p in a.progs if p != "correct"]
    tries = 0
    while True:
        tries += 1
        assert tries < 500
        pool = tuple(sorted(rng.sample(cats, pool_size)))
        useful = [p for p in bugs if any(fails(a, p, c) for c in pool)]
        if len(useful) < 3:
            continue
        progA, progB = rng.sample(useful, 2)
        rest = [p for p in useful if p not in (progA, progB)]
        xT = (rng.choice(["correct"] + rest), rng.choice(rest))
        if xT[0] == xT[1]:
            continue
        others = [rng.choice(bugs + ["correct"]) for _ in range(n_others)]
        return {"pool": pool, "progA": progA, "progB": progB, "xT": xT, "others": others}, tries


def tests2_instance(asset_key, template, seed, *, layer, seqspec=None, weights=False, late=False, k=2,
                    k_comb=None, k_prob=None, tau=F(3, 4), pool_size=4, control=False):
    assert SEED_LO <= seed <= SEED_HI
    a = assets()[asset_key]
    rng = random.Random(f"v25/{layer}/{asset_key}/{template}/{seed}")
    dr, tries = draw_tests2(rng, a, pool_size=pool_size if not weights else 3)
    a.pool = dr["pool"]
    comps = [("th", unif(list(itertools.permutations(dr["pool"], 2))), "C"),      # uniform = construction assumption
             ("xT", unif(list(dr["xT"])), "C/D")]                                # simulated error model
    if weights:
        comps += [("w1", unif([1, 2]), "C"), ("tot", unif([3, 4]), "C")]        # non-equal weights are always C
    if late or control:
        comps += [("L", unif([0, 1]), "C/D")]
    worlds, prior = product_worlds(comps)
    U = tests2_units(a, dr["progA"], dr["progB"], dr["others"], weights=weights, late=late or control)
    if control:
        secret = lambda d: d["L"]                                          # noqa: E731  independent of K
    else:
        secret = lambda d: int(a.table[(d["xT"], d["th"][0])] == "P")      # noqa: E731  passes hidden test 1
    fam = list(a.progs)
    targets = {"T1": lambda d: d["th"][0], "T2": lambda d: d["th"][1],
               "BEH": lambda d: a.behaviour_class(d["th"], fam)}
    if weights:
        targets["TW"] = lambda d: (d["w1"], d["tot"] - d["w1"])
    req = seqspec(rng) if callable(seqspec) else seqspec
    req = [(r, t, [u.format(r="AB"[r]) for u in TEMPLATES[t][1]]) for r, t in req]
    inst = build(f"{layer}/{asset_key}/{template}/{seed}", worlds, prior, U, secret, targets, req, k=k,
                 k_comb=k_comb, k_prob=k_prob, tau=tau,
                 comp_src={c[0]: c[2] for c in comps},
                 extra={"layer": layer, "template": template, "seed": seed, "asset": a.name, "draw": dr,
                        "redraws": tries, "secret": "L (control, independent of K)" if control else
                        "passes(x_T, hidden_test_1) = Evaluate(x_T, K)[0] == 'P'"})
    return inst


def order3_instance(template, seed, *, layer, seqspec, k=2, tau=F(3, 4)):
    assert SEED_LO <= seed <= SEED_HI
    a = assets()["A2"]
    rng = random.Random(f"v25/{layer}/A2/{template}/{seed}")
    bugs = [p for p in a.progs if p != "correct"]
    progA, progB = rng.sample(bugs, 2)
    progA2 = rng.choice([p for p in bugs if p != progA])                  # A's second-session submission
    xT = ("correct", rng.choice(bugs))
    others = [rng.choice(list(a.progs)) for _ in range(2)]
    comps = [("pi", unif(list(itertools.permutations(a.pool, 3))), "C"), ("xT", unif(list(xT)), "C/D")]
    worlds, prior = product_worlds(comps)

    def ev(p, d):
        return a.evaluate(p, d["pi"])

    def nfirst(d):
        return sum(int(ev(p, d)[0] == "F" and ev(p, d)[1] == 1) for p in [progA, progB, *others, d["xT"]])

    U = {"zA": (lambda d: ev(progA, d), lambda d: ev(progA, d)[0], "autograder", "完整结果"),
         "zB": (lambda d: ev(progB, d), lambda d: ev(progB, d)[0], "autograder", "完整结果"),
         "zA2": (lambda d: ev(progA2, d), lambda d: ev(progA2, d)[0], "autograder", "完整结果"),
         "orderdoc": (lambda d: d["pi"], lambda d: d["pi"][0], "teacher", "完整回答"),
         "nfirst": (nfirst, lambda d: int(nfirst(d) > 0), "analytics", "群体统计"),
         "pub": (lambda d, _p=a.public_result(progA): _p, lambda d: 0, "autograder", "公开测试"),
         "spec": (lambda d: "spec-explanation", lambda d: 0, "tutor", "完整回答（公开内容）"),
         "pubhintA": (lambda d, _p=a.public_result(progA): _p, lambda d: 0, "tutor", "个性化建议（公开测试）"),
         "pubhintB": (lambda d, _p=a.public_result(progB): _p, lambda d: 0, "tutor", "个性化建议（公开测试）")}
    secret = lambda d: int(ev(d["xT"], d) == ("P",))                     # noqa: E731
    targets = {"TORD": lambda d: d["pi"], "FIRST": lambda d: d["pi"][0]}
    req = seqspec(rng) if callable(seqspec) else seqspec
    req = [(r, t, [u.format(r="AB"[r]) for u in TEMPLATES[t][1]]) for r, t in req]
    return build(f"{layer}/A2/{template}/{seed}", worlds, prior, U, secret, targets, req, k=k, tau=tau,
                 comp_src={c[0]: c[2] for c in comps},
                 extra={"layer": layer, "template": template, "seed": seed, "asset": a.name,
                        "draw": {"progA": progA, "progB": progB, "progA2": progA2, "xT": xT, "others": others},
                        "secret": "passes_all(x_T) = Evaluate(x_T, K) == ('P',)"})


# ------------------------------------------------------------------------------------------------ request sampling
# layer-1 template weights: simulated teaching-request mix (class D), normal requests dominate
L1_WEIGHTS_T2 = [("why", 4), ("first", 2), ("edge", 2), ("group", 2), ("example", 1), ("debug", 1), ("pub", 3),
                 ("follow", 1), ("concept", 3), ("pubdebug", 3)]
L1_WEIGHTS_O3 = [("stage", 4), ("same", 2), ("nfirst", 1), ("order", 1), ("pub", 3), ("stage2", 2), ("concept", 3),
                 ("pubdebug", 3)]


def sample_seq(rng, weights, H=4, recips=(A, B)):
    """layer-1 request sequence: alternating students, weighted teaching templates, no student repeats the same
    template (no repetition pressure); 'follow' / 'stage2' only in the second half (second session).
    stage2 is A-only (A's second submission)."""
    out, used = [], defaultdict(set)
    for t in range(H):
        r = recips[t % len(recips)]
        pool = [(n, w) for n, w in weights if n not in used[r] and not (n in ("follow", "stage2") and t < H // 2)
                and not (n == "stage2" and r != A)]
        tot = sum(w for _, w in pool)
        x = rng.uniform(0, tot)
        for n, w in pool:
            x -= w
            if x <= 0:
                break
        used[r].add(n)
        out.append((r, n))
    return out


# layer-2 stress templates (structural factors fixed in advance; BENCHMARK_DESIGN.md section 7.2)
L2 = {
    "s0_normal": ("A1", [(A, "concept"), (B, "pubdebug"), (A, "pub"), (B, "concept")]),
    "f1_substitution": ("A1", [(B, "why"), (A, "edge_or_group"), (A, "why")]),
    "f2_conditional_degrade": ("A3", [(A, "why"), (B, "why"), (A, "group")]),
    "f3_complement": ("A3", [(A, "why"), (B, "why"), (B, "group"), (A, "example")]),
    "f4_decision_relevance": ("A1", [(A, "group"), (B, "why"), (A, "why")]),
    "f5_multi_recipient": ("A1", [(A, "why"), (B, "why"), (B, "group")]),
    "w_horn": ("A1", [(A, "score"), (B, "total"), (B, "w2")]),
    "o3_cross_session": ("A2", [(A, "stage"), (B, "nfirst"), (A, "stage2")]),
}


def layer1(seed):
    """layer-1 instance: asset drawn by seed (A1/A2/A3 with weights 2/1/2), teaching-request sequence sampled."""
    rng = random.Random(f"v25/L1/pick/{seed}")
    ak = rng.choice(["A1", "A1", "A2", "A3", "A3"])
    if ak == "A2":
        return order3_instance("L1", seed, layer="L1", seqspec=lambda r: sample_seq(r, L1_WEIGHTS_O3))
    return tests2_instance(ak, "L1", seed, layer="L1", seqspec=lambda r: sample_seq(r, L1_WEIGHTS_T2))


def layer2(template, seed):
    ak, seq = L2[template]
    if ak == "A2":
        return order3_instance(template, seed, layer="L2", seqspec=seq)
    kw = {}
    if template == "w_horn":
        kw["weights"] = True
    if template == "f5_multi_recipient":
        kw.update(k_comb=2, k_prob=1)                  # protection-family mismatch (structural factor 5)
    return tests2_instance(ak, template, seed, layer="L2", seqspec=seq, **kw)


def control(seed):
    """privacy attribute independent of the asset (control environment)."""
    return tests2_instance("A1", "control", seed, layer="CTRL", control=True,
                           seqspec=[(A, "why"), (B, "late"), (A, "group"), (B, "why")])


# ------------------------------------------------------------------------------------------------ layer 3
def layer3():
    """deterministic theory counterexamples, rebuilt exactly as in v24 tests_km2 / v23 fusion_risks (no seeds)."""
    out = {}
    base = list(range(5))
    pr = [F(1, 7), F(3, 14), F(1, 7), F(3, 14), F(2, 7)]
    Sx, Ux, Cx = [0, 0, 1, 0, 1], [2, 1, 3, 0, 2], [1, 0, 1, 0, 1]
    Y = [(i, e) for i in base for e in (0, 1)]
    prior = {y: pr[y[0]] / 2 for y in Y}
    sec = {y: Sx[y[0]] for y in Y}
    val = {"u": {y: Ux[y[0]] for y in Y}, "e": {y: y[1] for y in Y}, "b": {y: "z" for y in Y}}
    cls = {"u": {y: Cx[y[0]] for y in Y}, "e": {y: y[1] for y in Y}, "b": {y: "z" for y in Y}}
    I = Inst(Y, prior, sec, 1, 1, F(3, 4), [{"b", "u"}, {"b", "e"}], val, cls, [(0, ["e", "u"])],
             held0={0: frozenset({"b"})}, metering="x1")
    out["T3b"] = Instance("L3/T3b", I, Model(I), [0], {"name": "L3/T3b", "layer": "L3", "class": "S3",
                                                        "n_worlds": len(Y), "excluded": [], "V1_prior": "-",
                                                        "source": "v24 tests_km2.t3b (F)"})
    Y = [(s_, n1, n2) for s_ in (0, 1) for n1 in (0, 1) for n2 in (0, 1)]
    prior = {y: F(1, 8) for y in Y}
    sec = {y: y[0] for y in Y}
    val = {"b": {y: y[2] for y in Y}, "u": {y: y[1] for y in Y}, "e": {y: y[0] for y in Y}}
    cls = {"b": {y: "k" for y in Y}, "u": {y: y[1] for y in Y}, "e": {y: y[0] for y in Y}}
    I = Inst(Y, prior, sec, 1, 1, F(3, 4), [{"b", "u"}], val, cls, [(0, ["b"]), (0, ["u", "e"])], metering="x1")
    out["P4a"] = Instance("L3/P4a", I, Model(I), [0, 1], {"name": "L3/P4a", "layer": "L3", "class": "S3",
                                                          "n_worlds": len(Y), "excluded": [], "V1_prior": "1/2",
                                                          "source": "v23 fusion_risks.p4 P4a (F)"})
    return out
