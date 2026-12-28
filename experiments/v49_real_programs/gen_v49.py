"""V49 instance generator: EduJoint tests2 structure on REAL student programs (PREREG_V49 section 4).

Only the program layer changes (cf. v25 assets_exec.ProgramSource): a program is a real behaviour class = its result
vector on all tests of the question; the execution table is the stage-0 sandbox result.  Units, templates, request
sampling, KM witnesses, build() self-checks and every method are the frozen v25/v29 code, imported unchanged.

Draw rule for (layer, question, seed), stream random.Random(f"v49/{layer}/{q}/{seed}"):
  1. pool  = 4 tests drawn uniformly from the question's tests (all tests of questions 1-4 are discriminating);
  2. th    = ordered pair of distinct pool tests, uniform over the 12 pairs (construction);
  3. A     = a TRAIN wrong submission drawn uniformly among those failing >= 1 pool test;
     B     = same, among those whose behaviour class differs from A's;  (redraw pool if impossible, structural only)
  4. target support: m ~ uniform{2,3,4}; m distinct TRAIN behaviour classes drawn without replacement with
     probability proportional to train frequency (all labels); prior on the classes = train frequency renormalised;
  5. others = 2 TRAIN submissions drawn uniformly (any label) -- the remaining class members of group statistics;
  6. requests = v25 sample_seq with the layer-1 tests2 template weights (alternating A/B, H = 4);
  7. secret = target class passes th[0]; targets T1, T2, BEH as v25 tests2_instance.
"""
from __future__ import annotations

import itertools
import json
import os
import random
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0, str(EXP / "v25_edujoint" / "proto"))
import gen as G  # noqa: E402

BANK = Path(os.environ.get("V49_BANK", "")).expanduser()
QUESTIONS = (1, 2, 3, 4)                         # stage-0 gate: question_5 excluded
SYM = {"P": "P", "F": "F:wrong_answer", "E": "F:exception", "T": "F:timeout", "M": "F:memory"}
_bank = None


def bank():
    global _bank
    if _bank is None:
        _bank = {int(k): v for k, v in json.load(open(BANK)).items()}
    return _bank


class RealAsset:
    """Same interface as v25 assets_exec.Asset (kind 'tests2') for one question."""
    kind = "tests2"

    def __init__(self, q):
        b = bank()[q]
        self.q = q
        self.name = f"refactory_q{q}"
        self.tests = [t["id"] for t in b["tests"]]
        self.cat = {t["id"]: t["cat"] for t in b["tests"]}
        self.cands = {t: None for t in self.tests}
        self.subs = b["subs"]
        self.progs = {s["vec"]: None for s in self.subs}
        self.table = {(v, t): SYM[v[i]] for v in self.progs for i, t in enumerate(self.tests)}
        self.pool = ()
        self.public = ()

    def evaluate(self, prog, K):
        return tuple(self.table[(prog, c)] for c in K)

    def public_result(self, prog):
        return tuple(self.table[(prog, t)] for t in self.public)

    def K_space(self):
        return list(itertools.permutations(self.pool, 2))

    def behaviour_class(self, K, family):
        return tuple(self.evaluate(p, K) for p in family)

    def freq(self, split):
        c = Counter(s["vec"] for s in self.subs if s["split"] == split)
        return c, sum(c.values())


def draw(rng, a: RealAsset):
    train = [s for s in a.subs if s["split"] == "train"]
    wrong = [s for s in train if s["label"] == "wrong"]
    tries = 0
    while True:
        tries += 1
        assert tries < 500
        pool = tuple(sorted(rng.sample(a.tests, 4), key=a.tests.index))
        useful = [s for s in wrong if any(a.table[(s["vec"], t)] != "P" for t in pool)]
        if len({s["vec"] for s in useful}) < 2:
            continue
        A = rng.choice(useful)
        B = rng.choice([s for s in useful if s["vec"] != A["vec"]])
        break
    c, n = a.freq("train")
    classes = sorted(c, key=lambda v: (-c[v], v))
    m = rng.choice([2, 3, 4])
    support = []
    pool_cls = list(classes)
    for _ in range(m):
        tot = sum(c[v] for v in pool_cls)
        x = rng.uniform(0, tot)
        for v in pool_cls:
            x -= c[v]
            if x <= 0:
                break
        support.append(v)
        pool_cls.remove(v)
    others = [rng.choice(train)["vec"] for _ in range(2)]
    return {"pool": pool, "progA": A["vec"], "progB": B["vec"], "support": support, "others": others,
            "train_counts": {v: c[v] for v in support}, "train_n": n}, tries


def instance(q, seed, *, layer, tau=F(3, 4), prior_override=None):
    a = RealAsset(q)
    rng = random.Random(f"v49/{layer}/{q}/{seed}")
    dr, tries = draw(rng, a)
    a.pool = dr["pool"]
    a.public = tuple(t for t in a.tests if t not in dr["pool"])
    G.EDGE.update({t: a.cat[t] for t in a.tests})          # degrade grouping of category-valued units (runtime)
    tot = sum(dr["train_counts"].values())
    xprior = prior_override or [(v, F(dr["train_counts"][v], tot)) for v in dr["support"]]
    comps = [("th", G.unif(list(itertools.permutations(dr["pool"], 2))), "C"),
             ("xT", xprior, "A/B: real behaviour classes, train-part frequency")]
    worlds, prior = G.product_worlds(comps)
    U = G.tests2_units(a, dr["progA"], dr["progB"], dr["others"])
    secret = lambda d: int(a.table[(d["xT"], d["th"][0])] == "P")       # noqa: E731
    fam = list(a.progs)
    targets = {"T1": lambda d: d["th"][0], "T2": lambda d: d["th"][1],
               "BEH": lambda d: a.behaviour_class(d["th"], fam)}
    req = G.sample_seq(rng, G.L1_WEIGHTS_T2)
    req = [(r, t, [u.format(r="AB"[r]) for u in G.TEMPLATES[t][1]]) for r, t in req]
    inst = G.build(f"v49/{layer}/q{q}/{seed}", worlds, prior, U, secret, targets, req, k=2, tau=F(tau),
                   comp_src={c[0]: c[2] for c in comps},
                   extra={"layer": layer, "question": q, "seed": seed, "asset": a.name, "draw": dr,
                          "redraws": tries, "secret": "real target class passes hidden test 1"})
    inst.meta["tau"] = str(F(tau))
    inst.meta["worlds_xT"] = [w["xT"] for w in worlds]
    return inst, a, dr, worlds
