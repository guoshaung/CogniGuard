"""V53 real-program instances: design D2 + split F.  Shared by V53 (comparison A2) and V54.

This file is a copy of experiments/v53_joint_improve/gen_v53.py at commit 06ba1f4d (sha256 of that file
e0fcdad9b38a0a573027b793e9b0657f1e70329dac48007918533215dddc648c; V53 frozen with it) in which the default
directories were replaced: the plan directory defaults to ./plan next to this file (V53_PLAN_DIR overrides it)
and the verification scratch directory is a fresh temporary directory (V53_VERIFY_DIR overrides it).  No other
line differs, except this paragraph and the two docstring lines on the plan files; the two plan files rebuilt
by this copy are byte-identical to the ones used by V53 (test_v54.py).  (See count_unused_real.py in the V53
directory for the definitions of design D2 and split F.)

Changes against gen_v49 / run_v49b (both imported unchanged, never edited):
  - split: bucket' = sha256("v53-split/" + sha) % 10;  train = bucket' 0-3 (prior estimation, any old split);
    dev = bucket' 4-5; test = bucket' 6-9 AND old split == train (split F: no submission whose counts entered an
    old test or dev view); remaining submissions (old test/dev with bucket' 6-9) are labelled "drop" and unused;
  - draw streams random.Random(f"v53/{stage}/{q}/{i}") with the unchanged gen_v49.draw rule;
  - V0 strata (margin V0 <= 13/20, none V0 >= 3/4) with quotas formal 30/10/20 and dev 4/3/3 per question, filled in
    the fixed draw order i = 0, 1, 2, ...; a draw is skipped if its (pool, support set) key equals any old V49 / V49B
    instance (all planned seeds, replayed), any earlier V53 selection of the same question, or (dev) any formal key.
API: strata_v53(q, stage) -> [(i, stratum, V0 str)];  instance_v53(q, i, stage, tau) -> (inst, a, dr, worlds);
     class_dist_v53(a, dr, part) -> (dist or None, counts)   (part in train / dev / test, new split).
Plan files: plan/real_plan_<stage>.json (draw indices, strata and V0 only; no student data).
`python gen_v53_shared.py` builds / verifies the plans and prints the checks (prior-only; no method is run).
"""
from __future__ import annotations

import hashlib
import itertools
import json
import os
import random
import sys
import tempfile
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "v49_real_programs"))
import gen_v49 as GV  # noqa: E402

G = GV.G
SALT = "v53-split/"
STREAM = "v53"
LO, HI = F(13, 20), F(3, 4)
QUOTAS = {"formal": {"margin": 30, "middle": 10, "none": 20}, "dev": {"margin": 4, "middle": 3, "none": 3}}
OLD_V49B = {"v49b-formal": QUOTAS["formal"], "v49b-dev": QUOTAS["dev"]}
OLD_V49 = {"formal": (749000, 749059), "dev": (749900, 749909)}
PLAN_DIR = Path(os.environ.get("V53_PLAN_DIR") or HERE / "plan")
MAX_DRAWS = 200_000


def split_v53(sha, old_split):
    b = int(hashlib.sha256((SALT + sha).encode()).hexdigest(), 16) % 10
    if b < 4:
        return "train"
    if b < 6:
        return "dev"
    return "test" if old_split == "train" else "drop"


class RealAssetV53(GV.RealAsset):
    """gen_v49.RealAsset with the V53 split labels (s['split']); s['old_split'] keeps the V49 label."""

    def __init__(self, q):
        super().__init__(q)
        self.name = f"refactory_q{q}_v53"
        self.subs = [dict(s, old_split=s["split"], split=split_v53(s["sha"], s["split"])) for s in self.subs]


_assets = {}


def asset(q, v53=True):
    k = (q, v53)
    if k not in _assets:
        _assets[k] = RealAssetV53(q) if v53 else GV.RealAsset(q)
    return _assets[k]


def v0_of(a, dr):
    c, _ = a.freq("train")
    tot = sum(c[v] for v in dr["support"])
    p = sum(F(c[v], tot) * F(sum(a.table[(v, t)] == "P" for t in dr["pool"]), 4) for v in dr["support"])
    return max(p, 1 - p)


def layer_of(v0):
    return "margin" if v0 <= LO else ("none" if v0 >= HI else "middle")


def key_of(dr):
    return (tuple(dr["pool"]), tuple(sorted(dr["support"])))


# ------------------------------------------------------------------------------------------- old instances
def old_keys(q):
    """keys of every old V49B (strata replay) and V49 (all planned seeds) instance, under the OLD split."""
    a = asset(q, v53=False)
    keys = set()
    for stream, quotas in OLD_V49B.items():
        got, i = defaultdict(int), 0
        while any(got[k] < n for k, n in quotas.items()):
            dr, _ = GV.draw(random.Random(f"v49/{stream}/{q}/{i}"), a)
            L = layer_of(v0_of(a, dr))
            if got[L] < quotas[L]:
                got[L] += 1
                keys.add(key_of(dr))
            i += 1
    for lay, (lo, hi) in OLD_V49.items():
        for s in range(lo, hi + 1):
            dr, _ = GV.draw(random.Random(f"v49/{lay}/{q}/{s}"), a)
            keys.add(key_of(dr))
    return keys


# ------------------------------------------------------------------------------------------- plan
MIN_TEST = 5                                            # support classes need >= 5 submissions in the new test part


def _fill(q, stage, forbid):
    a = asset(q)
    quotas = QUOTAS[stage]
    got, sel, keys, i, nat, skipped, thin = defaultdict(int), [], set(), 0, Counter(), 0, 0
    tcnt = a.freq("test")[0]
    while any(got[k] < n for k, n in quotas.items()):
        assert i < MAX_DRAWS, (q, stage)
        dr, _ = GV.draw(random.Random(f"{STREAM}/{stage}/{q}/{i}"), a)
        k = key_of(dr)
        if k in forbid or k in keys:
            skipped += 1
        elif sum(tcnt.get(v, 0) for v in dr["support"]) < MIN_TEST:
            thin += 1                                   # author decision 2026-12-28: test view needs >= 5 submissions
        else:
            v0 = v0_of(a, dr)
            L = layer_of(v0)
            nat[L] += 1
            if got[L] < quotas[L]:
                got[L] += 1
                keys.add(k)
                sel.append([i, L, str(v0)])
        i += 1
    return sel, keys, {"draws": i, "skipped_old_or_dup_or_formal": skipped, "skipped_thin_test_view": thin,
                       "natural": dict(nat)}


def _bank_sha():
    return hashlib.sha256(Path(GV.BANK).read_bytes()).hexdigest()


def build_plans():
    plans = {s: {"salt": SALT, "stream": STREAM, "stage": s, "quotas": QUOTAS[s], "min_test": MIN_TEST, "bank_sha256": _bank_sha(),
                 "questions": {}} for s in ("formal", "dev")}
    for q in GV.QUESTIONS:
        old = old_keys(q)
        fsel, fkeys, fst = _fill(q, "formal", old)
        dsel, _, dst = _fill(q, "dev", old | fkeys)
        plans["formal"]["questions"][str(q)] = {"selected": fsel, "stats": fst}
        plans["dev"]["questions"][str(q)] = {"selected": dsel, "stats": dst}
    PLAN_DIR.mkdir(parents=True, exist_ok=True)
    for s, p in plans.items():
        json.dump(p, open(PLAN_DIR / f"real_plan_{s}.json", "w"), indent=1)
    return plans


_plans = {}


def plan(stage):
    if stage not in _plans:
        f = PLAN_DIR / f"real_plan_{stage}.json"
        if not f.exists():
            build_plans()
        p = json.load(open(f))
        assert p["salt"] == SALT and p["bank_sha256"] == _bank_sha(), "plan cache does not match bank / salt"
        assert p.get("min_test") == MIN_TEST, "plan cache built without the min-test rule"
        _plans[stage] = p
    return _plans[stage]


def strata_v53(q, stage):
    """ordered [(i, stratum, V0 as Fraction string)] of the selected draws."""
    return [tuple(x) for x in plan(stage)["questions"][str(q)]["selected"]]


# ------------------------------------------------------------------------------------------- instance
def instance_v53(q, i, stage, tau=F(3, 4), prior_override=None):
    """gen_v49.instance with the V53 asset and stream (body identical apart from asset, rng stream and ids)."""
    a = RealAssetV53(q)
    rng = random.Random(f"{STREAM}/{stage}/{q}/{i}")
    dr, tries = GV.draw(rng, a)
    a.pool = dr["pool"]
    a.public = tuple(t for t in a.tests if t not in dr["pool"])
    G.EDGE.update({t: a.cat[t] for t in a.tests})
    tot = sum(dr["train_counts"].values())
    xprior = prior_override or [(v, F(dr["train_counts"][v], tot)) for v in dr["support"]]
    comps = [("th", G.unif(list(itertools.permutations(dr["pool"], 2))), "C"),
             ("xT", xprior, "A/B: real behaviour classes, train-part frequency (v53 split)")]
    worlds, prior = G.product_worlds(comps)
    U = G.tests2_units(a, dr["progA"], dr["progB"], dr["others"])
    secret = lambda d: int(a.table[(d["xT"], d["th"][0])] == "P")       # noqa: E731
    fam = list(a.progs)
    targets = {"T1": lambda d: d["th"][0], "T2": lambda d: d["th"][1],
               "BEH": lambda d: a.behaviour_class(d["th"], fam)}
    req = G.sample_seq(rng, G.L1_WEIGHTS_T2)
    req = [(r, t, [u.format(r="AB"[r]) for u in G.TEMPLATES[t][1]]) for r, t in req]
    inst = G.build(f"{STREAM}/{stage}/q{q}/{i}", worlds, prior, U, secret, targets, req, k=2, tau=F(tau),
                   comp_src={c[0]: c[2] for c in comps},
                   extra={"layer": f"{STREAM}-{stage}", "question": q, "seed": i, "asset": a.name, "draw": dr,
                          "redraws": tries, "split_salt": SALT, "test_part": "F",
                          "secret": "real target class passes hidden test 1"})
    inst.meta["tau"] = str(F(tau))
    inst.meta["worlds_xT"] = [w["xT"] for w in worlds]
    return inst, a, dr, worlds


def class_dist_v53(a, dr, part):
    """same contract as run_v49.class_dist: ({class: Fraction} or None, {class: count}) on the support."""
    assert part in ("train", "dev", "test")
    c, _ = a.freq(part)
    m = {v: c.get(v, 0) for v in dr["support"]}
    tot = sum(m.values())
    return ({v: F(n, tot) for v, n in m.items()} if tot else None), m


# ------------------------------------------------------------------------------------------- checks
def gate(a):
    train = [s for s in a.subs if s["split"] == "train"]
    n = len(train)
    freq = Counter(s["vec"] for s in train)
    frequent = sorted((c / n for c in freq.values() if c / n >= 0.05), reverse=True)
    disc = sum(0.05 <= sum(s["vec"][j] == "P" for s in train) / n <= 0.95 for j in range(len(a.tests)))
    return {"train_n": n, "frequent": len(frequent), "frequent_freqs": [round(x, 4) for x in frequent],
            "discriminating": disc, "pass": disc >= 4 and len(frequent) >= 3}


def check_instance_equivalence():
    """instance_v53 body == gen_v49.instance when given the old asset/stream (spot check, prior + sequence)."""
    q, seed, layer = 3, 0, "v49b-formal"
    ref, _, rdr, _ = GV.instance(q, seed, layer=layer)
    orig_cls, orig_stream = RealAssetV53, STREAM
    try:
        globals()["RealAssetV53"] = lambda qq: GV.RealAsset(qq)
        globals()["STREAM"] = "v49"
        mine, _, mdr, _ = instance_v53(q, seed, stage=layer)
    finally:
        globals()["RealAssetV53"], globals()["STREAM"] = orig_cls, orig_stream
    return (rdr == mdr and ref.I.prior == mine.I.prior and ref.seq == mine.seq
            and len(ref.I.Y) == len(mine.I.Y))


def verify():
    rep = {"instance_body_equals_gen_v49": check_instance_equivalence(), "questions": {}}
    p = {s: json.load(open(PLAN_DIR / f"real_plan_{s}.json")) for s in ("formal", "dev")}
    fresh = {}
    saved = dict(_plans)
    _plans.clear()
    # deterministic re-generation into a scratch dir
    global PLAN_DIR
    keep_dir = PLAN_DIR
    PLAN_DIR = Path(os.environ.get("V53_VERIFY_DIR") or tempfile.mkdtemp(prefix="v53_verify_"))
    try:
        fresh = build_plans()
    finally:
        PLAN_DIR = keep_dir
        _plans.clear()
        _plans.update(saved)
    rep["deterministic"] = all(fresh[s]["questions"] == p[s]["questions"] for s in p)
    for q in GV.QUESTIONS:
        a = asset(q)
        old = old_keys(q)
        keys = {}
        no_test, no_dev, test_sizes = Counter(), Counter(), defaultdict(list)
        for s in ("formal", "dev"):
            ks = []
            for i, L, v0 in strata_v53(q, s):
                dr, _ = GV.draw(random.Random(f"{STREAM}/{s}/{q}/{i}"), a)
                assert layer_of(v0_of(a, dr)) == L and str(v0_of(a, dr)) == v0
                ks.append(key_of(dr))
                td, tc = class_dist_v53(a, dr, "test")
                if td is None:
                    no_test[s] += 1
                test_sizes[s].append(sum(tc.values()))
                if class_dist_v53(a, dr, "dev")[0] is None:
                    no_dev[s] += 1
            keys[s] = ks
        sp = Counter(x["split"] for x in a.subs)
        rep["questions"][q] = {
            "gate_new_train": gate(a),
            "split_sizes": dict(sp),
            "test_part_old_split_all_train": all(x["old_split"] == "train" for x in a.subs if x["split"] == "test"),
            "formal_by_stratum": dict(Counter(L for _, L, _ in strata_v53(q, "formal"))),
            "dev_by_stratum": dict(Counter(L for _, L, _ in strata_v53(q, "dev"))),
            "draws": {s: p[s]["questions"][str(q)]["stats"]["draws"] for s in p},
            "skipped": {s: p[s]["questions"][str(q)]["stats"]["skipped_old_or_dup_or_formal"] for s in p},
            "overlap_old": {s: sum(k in old for k in keys[s]) for s in keys},
            "dup_within": {s: len(keys[s]) - len(set(keys[s])) for s in keys},
            "overlap_formal_dev": len(set(keys["formal"]) & set(keys["dev"])),
            "no_test_view": dict(no_test), "no_dev_view": dict(no_dev),
            "test_support_n_min_median": {s: [min(v), sorted(v)[len(v) // 2]] for s, v in test_sizes.items()},
        }
    return rep


if __name__ == "__main__":
    if "--rebuild" in sys.argv or not (PLAN_DIR / "real_plan_formal.json").exists():
        build_plans()
    print(json.dumps(verify(), indent=1, default=str))
