"""V53: how many NEW real-program instances can be formed without reusing what V49 / V49B already used.

CPU only, prior-only (no method is run), reads only bank ids / labels / behaviour vectors (never source code).
Env: V49_BANK (bank_v49.json), V49_RUN_DIR (runs_v49b; only claim FILE NAMES are listed, as a replay cross-check).
Output: $OUT (required).

What defines an instance (gen_v49.draw): pool (4 tests), progA, progB (behaviour classes of two wrong TRAIN
submissions failing >= 1 pool test, distinct classes), support (2-4 TRAIN classes, frequency-proportional), others
(2 TRAIN submissions, any label); the prior is train frequency renormalised on the support, the test view is the
test-part frequency on the support.  Only class vectors enter the instance, so the behavioural identity of an
instance is (pool, support, progA, progB, others) at the CLASS level; V0 / stratum depend on (pool, support) only.

Old (used) instances, all replayed from their deterministic streams (superset: every planned seed counts as used):
  V49B formal  strata(q,'formal')  stream v49/v49b-formal/q/i   60 per question
  V49B dev     strata(q,'dev')     stream v49/v49b-dev/q/i      10 per question
  V49  formal  seeds 749000-749059 stream v49/formal/q/seed     60 per question (superseded; 67/480 units ran)
  V49  dev     seeds 749900-749909 stream v49/dev/q/seed        10 per question
Definitions of "unused" for a NEW instance (new split salt, new stream):
  D1  strict  : every class in the instance (progA, progB, 2 others, every support class) never appeared in any
                role in any old instance;
  D1d designated-strict: progA and progB classes never appeared in any role in any old instance; support and
                others may repeat; (pool, support) key not an old key;
  D2  loose   : same programs allowed; (pool, support) key differs from every old key (hence the draw tuple differs).
New split: bucket' = sha256("v53-split/" + sha) % 10: 0-3 train (prior estimation), 4-5 dev, 6-9 test.
  split R : plain re-split;
  split F : as R, but submissions whose OLD split was test or dev (their counts entered a seen test/dev view) are
            not allowed into the new test part (dropped).  The new train is identical under R and F, so all
            instance counts / gates coincide; only the test-part sizes differ.
Strict disjointness from ALL seen data is infeasible: every unique submission was in the old train (prior
estimation), old dev (dev audit view) or old test (test view).
Gate (stage 0, on the NEW train): strict discriminating tests >= 4 (5% <= pass rate <= 95%), frequent classes
(>= 5% of train) >= 3, distinct margin instances >= 30 (under each definition).
"""
from __future__ import annotations

import hashlib
import itertools
import json
import os
import random
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "v49_real_programs"))
import gen_v49 as GV  # noqa: E402

OUT = Path(os.environ["OUT"])
RUN_DIR = Path(os.environ.get("V49_RUN_DIR", "")).expanduser()
SALT = "v53-split/"
LO, HI = F(13, 20), F(3, 4)
QUOTA_FORMAL = {"margin": 30, "middle": 10, "none": 20}
QUOTA_DEV = {"margin": 4, "middle": 3, "none": 3}
MAX_DRAWS = 300_000


def layer_of(v0):
    return "margin" if v0 <= LO else ("none" if v0 >= HI else "middle")


def new_split(sha):
    b = int(hashlib.sha256((SALT + sha).encode()).hexdigest(), 16) % 10
    return "train" if b < 4 else "dev" if b < 6 else "test"


class Q:
    """per-question view: tests, subs with old split and new split."""

    def __init__(self, q):
        a = GV.RealAsset(q)
        self.a, self.q, self.tests = a, q, a.tests
        self.subs = [dict(s, new=new_split(s["sha"])) for s in a.subs]

    def passes(self, vec, t):
        return vec[self.tests.index(t)] == "P"


# ------------------------------------------------------------------------------------------- draw (replica)
def draw_tracked(rng, tests, train, *, allow_desig=None, allow_sup=None, allow_oth=None):
    """Identical rng call sequence to gen_v49.draw when no restriction is given; additionally returns the chosen
    submissions.  Restrictions (sets of class vectors) implement D1 / D1d by drawing only from allowed classes."""
    ix = {t: i for i, t in enumerate(tests)}
    wrong = [s for s in train if s["label"] == "wrong" and (allow_desig is None or s["vec"] in allow_desig)]
    tries = 0
    while True:
        tries += 1
        if tries >= 500:
            return None
        pool = tuple(sorted(rng.sample(tests, 4), key=tests.index))
        useful = [s for s in wrong if any(s["vec"][ix[t]] != "P" for t in pool)]
        if len({s["vec"] for s in useful}) < 2:
            continue
        A = rng.choice(useful)
        B = rng.choice([s for s in useful if s["vec"] != A["vec"]])
        break
    c = Counter(s["vec"] for s in train if allow_sup is None or s["vec"] in allow_sup)
    classes = sorted(c, key=lambda v: (-c[v], v))
    m = rng.choice([2, 3, 4])
    if m > len(classes):
        return None
    support, pool_cls = [], list(classes)
    for _ in range(m):
        tot = sum(c[v] for v in pool_cls)
        x = rng.uniform(0, tot)
        for v in pool_cls:
            x -= c[v]
            if x <= 0:
                break
        support.append(v)
        pool_cls.remove(v)
    oth = [s for s in train if allow_oth is None or s["vec"] in allow_oth]
    if not oth:
        return None
    O = [rng.choice(oth) for _ in range(2)]
    return {"pool": pool, "progA": A["vec"], "progB": B["vec"], "support": support, "others": [o["vec"] for o in O],
            "shas": [A["sha"], B["sha"]] + [o["sha"] for o in O], "counts": {v: c[v] for v in support}}


def v0_of(qq, pool, support, cnt):
    tot = sum(cnt[v] for v in support)
    p = sum(F(cnt[v], tot) * F(sum(qq.passes(v, t) for t in pool), 4) for v in support)
    return max(p, 1 - p)


# ------------------------------------------------------------------------------------------- old instances
def old_instances(qq):
    train = [s for s in qq.subs if s["split"] == "train"]
    cnt = Counter(s["vec"] for s in train)
    out = []
    for tag, stream, quotas in (("v49b-formal", "v49b-formal", QUOTA_FORMAL), ("v49b-dev", "v49b-dev", QUOTA_DEV)):
        got, i = defaultdict(int), 0
        while any(got[k] < n for k, n in quotas.items()):
            rng = random.Random(f"v49/{stream}/{qq.q}/{i}")
            dr = draw_tracked(rng, qq.tests, train)
            L = layer_of(v0_of(qq, dr["pool"], dr["support"], cnt))
            if got[L] < quotas[L]:
                got[L] += 1
                out.append(dict(dr, src=tag, i=i, stratum=L))
            i += 1
    for tag, lo, hi in (("v49-formal", 749000, 749059), ("v49-dev", 749900, 749909)):
        for s in range(lo, hi + 1):
            dr = draw_tracked(random.Random(f"v49/{tag.split('-')[1]}/{qq.q}/{s}"), qq.tests, train)
            out.append(dict(dr, src=tag, i=s, stratum=layer_of(v0_of(qq, dr["pool"], dr["support"], cnt))))
    return out


def check_replay(qq, olds):
    """(1) replica == gen_v49.draw on a few old draws; (2) V49B formal/dev indices == claim file names."""
    a = qq.a
    for o in olds[:5] + [x for x in olds if x["src"] == "v49-formal"][:3]:
        stream = {"v49b-formal": "v49b-formal", "v49b-dev": "v49b-dev", "v49-formal": "formal",
                  "v49-dev": "dev"}[o["src"]]
        ref, _ = GV.draw(random.Random(f"v49/{stream}/{qq.q}/{o['i']}"), a)
        assert (ref["pool"], ref["progA"], ref["progB"], ref["support"], ref["others"]) == (
            o["pool"], o["progA"], o["progB"], o["support"], o["others"]), (qq.q, o["src"], o["i"])
    res = {}
    for lay in ("formal", "dev"):
        cdir = RUN_DIR / lay / "claims"
        if not cdir.exists():
            res[lay] = None
            continue
        claimed = {int(f.split("_")[1]) for f in os.listdir(cdir) if f.startswith(f"q{qq.q}_")}
        mine = {o["i"] for o in olds if o["src"] == f"v49b-{lay}"}
        res[lay] = {"claimed_seeds": len(claimed), "replayed": len(mine), "claimed_subset_of_replay": claimed <= mine,
                    "equal": claimed == mine}
    return res


# ------------------------------------------------------------------------------------------- gate on new train
def gate(qq, train):
    n = len(train)
    freq = Counter(s["vec"] for s in train)
    frequent = sorted((c / n for c in freq.values() if c / n >= 0.05), reverse=True)
    strict = [t for i, t in enumerate(qq.tests)
              if 0.05 <= sum(s["vec"][i] == "P" for s in train) / n <= 0.95]
    return {"train_n": n, "train_classes": len(freq), "frequent_classes": len(frequent),
            "frequent_freqs": [round(f, 4) for f in frequent], "discriminating_strict": len(strict),
            "pass_basic": len(strict) >= 4 and len(frequent) >= 3}


# ------------------------------------------------------------------------------------------- exhaustive counts
def exhaustive(qq, train, *, allow_desig, allow_sup, allow_oth, old_keys):
    """distinct (pool, support set) keys per stratum: support of 2-4 allowed train classes, pool with >= 2 useful
    wrong train classes among allowed designated classes, >= 1 allowed 'others' submission; minus old keys."""
    cnt = Counter(s["vec"] for s in train)
    classes = sorted(v for v in cnt if allow_sup is None or v in allow_sup)
    wrongc = {s["vec"] for s in train if s["label"] == "wrong" and (allow_desig is None or s["vec"] in allow_desig)}
    has_oth = any(allow_oth is None or s["vec"] in allow_oth for s in train)
    res = Counter()
    if not has_oth or len(classes) < 2:
        return dict(res), 0
    f = np.array([cnt[c] for c in classes], dtype=float)
    per_m = {m: np.array(list(itertools.combinations(range(len(classes)), m)))
             for m in (2, 3, 4) if m <= len(classes)}
    lo, hi = float(LO), float(HI)
    n_pools = 0
    for pool in itertools.combinations(qq.tests, 4):
        if len({v for v in wrongc if any(not qq.passes(v, t) for t in pool)}) < 2:
            continue
        n_pools += 1
        k = np.array([sum(qq.passes(c, t) for t in pool) for c in classes], dtype=float) / 4
        for m, idx in per_m.items():
            fs = f[idx]
            p = (fs * k[idx]).sum(axis=1) / fs.sum(axis=1)
            v0 = np.maximum(p, 1 - p)
            res["margin"] += int((v0 <= lo + 1e-12).sum())
            res["none"] += int((v0 >= hi - 1e-12).sum())
            res["middle"] += int(((v0 > lo + 1e-12) & (v0 < hi - 1e-12)).sum())
    # remove old keys that are valid under this definition
    removed = Counter()
    for pool, sup in old_keys:
        if not all(v in cnt and (allow_sup is None or v in allow_sup) for v in sup):
            continue
        if len({v for v in wrongc if any(not qq.passes(v, t) for t in pool)}) < 2:
            continue
        removed[layer_of(v0_of(qq, pool, sup, cnt))] += 1
    for k_, v in removed.items():
        res[k_] -= v
    return {k_: res[k_] for k_ in ("margin", "middle", "none")}, n_pools


# ------------------------------------------------------------------------------------------- stratified fill
def fill(qq, train, stream, quotas, *, restrict, forbid_keys, dedupe=True):
    cnt = Counter(s["vec"] for s in train)
    got, keys, i, nat, fails, dup = defaultdict(int), set(), 0, Counter(), 0, 0
    while any(got[k] < n for k, n in quotas.items()) and i < MAX_DRAWS:
        dr = draw_tracked(random.Random(f"v53/{stream}/{qq.q}/{i}"), qq.tests, train, **restrict)
        i += 1
        if dr is None:
            fails += 1
            continue
        key = (dr["pool"], frozenset(dr["support"]))
        if key in forbid_keys or (dedupe and key in keys):
            dup += 1
            continue
        L = layer_of(v0_of(qq, dr["pool"], dr["support"], cnt))
        nat[L] += 1
        if got[L] < quotas[L]:
            got[L] += 1
            keys.add(key)
    return {"quota_capped": dict(quotas), "filled": {k: got[k] for k in quotas}, "draws": i, "structural_fail": fails,
            "rejected_old_or_dup_key": dup, "complete": all(got[k] >= n for k, n in quotas.items())}, keys


def main():
    out = {"salt": SALT, "strata": {"margin": "V0<=0.65", "middle": "0.65<V0<0.75", "none": "V0>=0.75"},
           "definitions": __doc__, "questions": {}}
    for q in GV.QUESTIONS:
        qq = Q(q)
        olds = old_instances(qq)
        rep = check_replay(qq, olds)
        used_any = set()
        for o in olds:
            used_any |= {o["progA"], o["progB"], *o["others"], *o["support"]}
        old_keys = {(o["pool"], frozenset(o["support"])) for o in olds}
        old_shas = {s for o in olds for s in o["shas"]}
        train = [s for s in qq.subs if s["new"] == "train"]
        all_cls = {s["vec"] for s in qq.subs}
        # split bookkeeping
        cross = Counter((s["split"], s["new"]) for s in qq.subs)
        testF = [s for s in qq.subs if s["new"] == "test" and s["split"] == "train"]
        g = gate(qq, train)
        unused = all_cls - used_any
        tr_cnt = Counter(s["vec"] for s in train)
        unused_train = {v: tr_cnt[v] for v in unused if v in tr_cnt}
        defs = {
            "D1": dict(allow_desig=unused, allow_sup=unused, allow_oth=unused),
            "D1d": dict(allow_desig=unused, allow_sup=None, allow_oth=None),
            "D2": dict(allow_desig=None, allow_sup=None, allow_oth=None),
        }
        dq = {}
        formal_keys_all = {}
        for name, rs in defs.items():
            ex, npools = exhaustive(qq, train, old_keys=old_keys, **rs)
            qf = {k: min(n, max(ex.get(k, 0), 0)) for k, n in QUOTA_FORMAL.items()}   # cannot exceed key space
            fr, fkeys = fill(qq, train, "formal", qf, restrict=rs, forbid_keys=old_keys)
            qd = {k: min(n, max(ex.get(k, 0) - fr["filled"][k], 0)) for k, n in QUOTA_DEV.items()}
            dv, _ = fill(qq, train, "dev", qd, restrict=rs, forbid_keys=old_keys | fkeys)
            formal_keys_all[name] = fkeys
            dq[name] = {"exhaustive_distinct_keys": ex, "valid_pools": npools,
                        "gate_margin_ge_30": ex.get("margin", 0) >= 30,
                        "gate_pass": g["pass_basic"] and ex.get("margin", 0) >= 30,
                        "fill_formal_30_10_20": fr, "fill_dev_4_3_3_disjoint_from_formal": dv}
            print(q, name, ex, fr["filled"], fr["draws"], dv["filled"], flush=True)
        out["questions"][q] = {
            "old_instances": len(olds), "old_by_src": dict(Counter(o["src"] for o in olds)),
            "old_distinct_keys": len(old_keys), "old_chosen_submissions": len(old_shas),
            "replay_check": rep,
            "classes_all": len(all_cls), "classes_used_any_role": len(used_any & all_cls),
            "classes_unused": len(unused),
            "unused_classes_in_new_train": len(unused_train),
            "unused_new_train_submissions": sum(unused_train.values()),
            "unused_wrong_new_train_classes": len({s["vec"] for s in train if s["label"] == "wrong" and s["vec"] in unused}),
            "unused_frequent_ge5pct": sum(c / len(train) >= 0.05 for c in unused_train.values()),
            "unused_max_train_count_per_class": max(unused_train.values(), default=0),
            "unused_test_part_R_submissions": sum(s["new"] == "test" and s["vec"] in unused for s in qq.subs),
            "unused_test_part_F_submissions": sum(s["vec"] in unused for s in testF),
            "new_train_wrong_subs_never_chosen": sum(s["label"] == "wrong" and s["sha"] not in old_shas for s in train),
            "split_cross_old_x_new": {f"{a}->{b}": n for (a, b), n in sorted(cross.items())},
            "test_part_R": sum(s["new"] == "test" for s in qq.subs),
            "test_part_F_old_train_only": len(testF),
            "test_part_F_classes": len({s["vec"] for s in testF}),
            "gate_new_train": g,
            "definitions": dq,
        }
    tot = {}
    for name in ("D1", "D1d", "D2"):
        tot[name] = {
            "exhaustive_total": sum(sum(out["questions"][q]["definitions"][name]["exhaustive_distinct_keys"].values())
                                    for q in GV.QUESTIONS),
            "fill_formal_total": sum(sum(out["questions"][q]["definitions"][name]["fill_formal_30_10_20"]["filled"]
                                         .values()) for q in GV.QUESTIONS),
            "fill_dev_total": sum(sum(out["questions"][q]["definitions"][name]["fill_dev_4_3_3_disjoint_from_formal"]
                                      ["filled"].values()) for q in GV.QUESTIONS),
            "questions_gate_pass": [q for q in GV.QUESTIONS if out["questions"][q]["definitions"][name]["gate_pass"]],
        }
    out["totals"] = tot
    OUT.parent.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(OUT, "w"), indent=1, default=str)
    print(json.dumps(tot, indent=1))


if __name__ == "__main__":
    main()
