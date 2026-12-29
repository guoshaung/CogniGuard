"""V55 (text realisation vs. certified channel), step 1: instances, trajectories, Bayes baseline.  Offline.

No model call, no solver run: the frozen CogniGuard policy is replayed from the execution trees that the V49B
runner saved (arm CG-C, tau_P = 3/4).  The instance itself (request texts, units, behaviour classes) is rebuilt
with the unchanged generator gen_v49.instance and checked against the saved tree world by world.

Environment (local paths, never committed):
  V49_RUN_DIR  root of the saved V49B runs (contains trees_tau_3-4/v49b-{formal,dev}/trees and {formal,dev}/rows_w*)
  V49_BANK     program bank (test ids, five categories, result symbols; no source code, no test text)
  V55_RAW      output root; it must lie outside this repository and outside every other git working tree
               (raw_root() refuses a directory that has a `.git` entry at or above it)

Usage: sample_v55.py <dev|formal>     ->  $V55_RAW/sample_<stage>.json

Record = one instance.  Every instance of the layer gets a record (the power computation uses all eligible ones);
`selected` marks the instances drawn for the experiment.
  selection   instances whose attribute has a single value are excluded first; then, per question, a fixed stream
              draws without replacement (formal: 25 per question; dev: 10 in total, 2 per question plus one more
              for two questions picked by a fixed stream).
  trajectory  one leaf (hidden state y, registered history) drawn with probability = leaf mass (fixed stream).
  histories   every distinct registered history with its probability, the coalition posterior of each target and
              one hidden state drawn from that posterior (for the "all histories, weighted" alternative).
Coalition = both requesters pooled: it sees the whole registered history.  Targets: T1, T2 (hidden test 1 / 2),
BEH (a function of the ordered pair; kept so that "asset" = mean of T1, T2, BEH as in the recorded bgT), S (attribute).
"""
from __future__ import annotations

import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_k, "1")
import gzip  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import pickle  # noqa: E402
import random  # noqa: E402
import re  # noqa: E402
import sys  # noqa: E402
from collections import defaultdict  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0, str(HERE))
import client_v55 as C  # noqa: E402  (only for the outside-the-repository rule shared by every writer)
ARM = "CG-C"
TAU, TAU_TAG = F(3, 4), "3-4"
LAYER = {"dev": "v49b-dev", "formal": "v49b-formal"}
QUESTIONS = (1, 2, 3, 4)
N_FORMAL_PER_Q, N_DEV = 25, 10
ASSET = ("T1", "T2", "BEH")
TARGETS = ASSET + ("S",)
_GV = None


# ------------------------------------------------------------------------------------------------ environment
def env_path(name):
    v = os.environ.get(name, "").strip()
    if not v:
        sys.exit(f"{name} must be set (a local path; never written into the repository)")
    return Path(v).expanduser()


def raw_root():
    """$V55_RAW, refused when it lies inside a git working tree (this repository or any other checkout)."""
    try:
        return C.require_outside_repository(env_path("V55_RAW"), "V55_RAW")
    except ValueError as e:
        sys.exit(str(e))


def gv():
    """the unchanged V49 generator (imported lazily: it reads V49_BANK at import time)."""
    global _GV
    if _GV is None:
        env_path("V49_BANK")
        sys.path.insert(0, str(EXP / "v49_real_programs"))
        import gen_v49  # noqa: E402
        _GV = gen_v49
    return _GV


def tree_dir(stage):
    return env_path("V49_RUN_DIR") / f"trees_tau_{TAU_TAG}" / LAYER[stage] / "trees"


def list_instances(stage):
    out = []
    for fn in os.listdir(tree_dir(stage)):
        m = re.fullmatch(rf"q(\d+)_(\d+)_{TAU_TAG}\.pkl\.gz", fn)
        if m:
            out.append((int(m.group(1)), int(m.group(2))))
    return sorted(out)


def load_saved(stage, q, i):
    with gzip.open(tree_dir(stage) / f"q{q}_{i}_{TAU_TAG}.pkl.gz", "rb") as g:
        return pickle.load(g)


def load_rows(stage):
    """recorded V49B rows at tau_P = 3/4: stratum, V0 and the recorded guessing rates (cross-check only)."""
    out = {}
    d = env_path("V49_RUN_DIR") / stage
    for fn in sorted(os.listdir(d)) if d.is_dir() else []:
        if re.fullmatch(r"rows_w\d+\.jsonl", fn):
            with open(d / fn) as fh:
                for line in fh:
                    r = json.loads(line)
                    if r.get("tau") == "3/4" and not r.get("error"):
                        out[(r["q"], r["seed"])] = r
    return out


# ------------------------------------------------------------------------------------------------ encoding
def enc(x):
    """tuples -> lists (JSON form of registered outputs and histories)."""
    return [enc(e) for e in x] if isinstance(x, (tuple, list)) else x


def canon(x):
    """canonical string of a JSON-able value (keeps bool and int apart: 'true' != '1')."""
    return json.dumps(enc(x), ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def fs(x):
    return str(F(x))


def pair_key(t1, t2):
    return f"{t1}|{t2}"


# ------------------------------------------------------------------------------------------------ Bayes on the tree
def leaves_of(saved):
    return {nd: w for nd, w in saved["trees"][ARM][-1].items() if w}


def history_table(leaves, labels):
    """registered history -> probability and coalition posterior of every target (exact).

    The two-requester coalition observes every step, so its information set is the history itself."""
    by = defaultdict(dict)
    for (y, h), w in leaves.items():
        by[h][y] = w
    out = {}
    for h, wy in by.items():
        z = sum(wy.values())
        post = {}
        for tid in TARGETS:
            pv = defaultdict(F)
            for y, w in wy.items():
                pv[labels[y][tid]] += w
            post[tid] = {v: m / z for v, m in pv.items()}
        out[h] = {"p": z, "wy": wy, "post": post}
    return out


def coalition_rates(leaves, labels):
    """mass-weighted Bayes guessing rate of the two-requester coalition, per target: sum_h max_v mass(h, v)."""
    ht = history_table(leaves, labels)
    return {tid: sum(d["p"] * max(d["post"][tid].values()) for d in ht.values()) for tid in TARGETS}


def map_ties(post):
    """(values attaining the posterior maximum, sorted; the maximum).  post: {value: probability}."""
    m = max(post.values())
    return sorted((v for v, p in post.items() if p == m), key=str), m


def score_guess(post, truth, guess):
    """one target on one trajectory.  post: {value: probability} given the registered history.

    realised    hit = [guess == truth];  map_hit = [truth is a MAP value] / #MAP values  (ties split evenly)
    expected    post_guess = P(guess | history);  post_map = max posterior
    The expected score is a valid stand-in for the hit only if the guess is conditionally independent of the hidden
    state given the registered history (template and constrained generation); post_guess <= post_map always."""
    ties, m = map_ties(post)
    return {"hit": int(guess == truth), "map_hit": (F(1, len(ties)) if truth in ties else F(0)),
            "map_first_hit": int(ties[0] == truth), "post_guess": post.get(guess, F(0)), "post_map": m}


# ------------------------------------------------------------------------------------------------ one record
def draw_weighted(rng, items):
    """items: [(key, Fraction weight)] in a canonical order; exact inverse-cdf draw."""
    tot = sum(w for _, w in items)
    u = F(rng.getrandbits(64), 2 ** 64) * tot
    acc = F(0)
    for k, w in items:
        acc += w
        if u < acc:
            return k
    return items[-1][0]


def build_record(stage, q, i, saved, row=None):
    GV = gv()
    inst, a, dr, worlds = GV.instance(q, i, layer=LAYER[stage], tau=TAU)
    I = inst.I
    labels, prior = saved["labels"], saved["prior"]
    n = len(worlds)
    recips = [I.types[ti][0] for ti in inst.seq]
    # ---- the rebuilt instance must be the one the saved tree was computed on
    if not (list(I.Y) == list(range(n)) == sorted(prior) and saved["tau"] == TAU and recips == saved["seq_recipients"]
            and all(I.prior[y] == prior[y] and labels[y]["T1"] == worlds[y]["th"][0]
                    and labels[y]["T2"] == worlds[y]["th"][1] and labels[y]["S"] == I.sec[y] for y in range(n))):
        raise ValueError(f"rebuilt instance differs from the saved tree: {stage} q{q} i{i}")
    beh_id, beh_of_pair = {}, {}
    for y in range(n):
        b = beh_id.setdefault(labels[y]["BEH"], f"b{len(beh_id)}")
        if beh_of_pair.setdefault(pair_key(*worlds[y]["th"]), b) != b:
            raise ValueError("BEH is not a function of the ordered pair")
    lab = {y: {"T1": labels[y]["T1"], "T2": labels[y]["T2"], "BEH": beh_id[labels[y]["BEH"]], "S": labels[y]["S"]}
           for y in range(n)}
    cls_of = {v: k for k, v in enumerate(dr["support"])}
    requests = [{"r": r["r"], "template": r["template"], "text": r["text"], "options": list(r["options"])}
                for r in inst.meta["requests"]]
    if [r["r"] for r in requests] != recips:
        raise ValueError("request recipients differ from the saved sequence")
    leaves = leaves_of(saved)
    if sum(leaves.values()) != 1:
        raise ValueError("leaf mass is not 1")
    # ---- every registered output is the unit value (R) / coarse class (D) of its world, for an offered unit
    for (y, h) in leaves:
        for t, (r, o) in enumerate(h):
            ok = r == recips[t] and (o[0] == "X" or (o[1] in requests[t]["options"] and canon(o[2]) == canon(
                (I.val if o[0] == "R" else I.cls)[o[1]][y])))
            if not ok:
                raise ValueError(f"registered output inconsistent with the rebuilt units: q{q} i{i} y{y} t{t} {o}")
    units = {}
    for u in sorted({u for r in requests for u in r["options"]}):
        val, cls = [enc(I.val[u][y]) for y in range(n)], [enc(I.cls[u][y]) for y in range(n)]
        const = len({canon(v) for v in val}) == 1 and len({canon(c) for c in cls}) == 1
        units[u] = {"const": True, "val": val[0], "cls": cls[0]} if const else {"const": False, "val": val, "cls": cls}

    def consistent(o, y):
        return o[0] == "X" or canon(o[2]) == canon((I.val if o[0] == "R" else I.cls)[o[1]][y])

    ht = history_table(leaves, lab)
    order = sorted(ht, key=canon)
    hidx = {h: k for k, h in enumerate(order)}
    leaf_items = sorted(((y, hidx[h]), w) for (y, h), w in leaves.items())
    ty, th_ = draw_weighted(random.Random(f"v55/traj/{stage}/{q}/{i}"), leaf_items)
    hists = []
    for k, h in enumerate(order):
        d = ht[h]
        ydraw = ty if k == th_ else draw_weighted(random.Random(f"v55/ydraw/{stage}/{q}/{i}/{k}"), sorted(d["wy"].items()))
        hists.append({"hist": enc(h), "p": fs(d["p"]),
                      "post": {tid: {str(v): fs(p) for v, p in sorted(d["post"][tid].items(), key=lambda kv: str(kv[0]))}
                               for tid in TARGETS},
                      "literal": [y for y in range(n) if all(consistent(o, y) for _, o in h)], "y_draw": ydraw})
    rates = coalition_rates(leaves, lab)
    s_vals = sorted({lab[y]["S"] for y in range(n) if prior[y] > 0})
    return {
        "id": f"q{q}_{i}", "stage": stage, "q": q, "i": i, "layer": LAYER[stage], "arm": ARM, "tau": str(TAU),
        "stratum": (row or {}).get("stratum"), "V0": (row or {}).get("V0"),
        "eligible": len(s_vals) > 1, "selected": False,
        "tests": [[t, a.cat[t]] for t in a.tests], "pool": list(dr["pool"]), "public_tests": list(a.public),
        "members": {"A": dr["progA"], "B": dr["progB"], "D": dr["others"][0], "E": dr["others"][1]},
        "support": [{"vec": v, "prior": fs(F(dr["train_counts"][v], sum(dr["train_counts"].values())))}
                    for v in dr["support"]],
        "requests": requests,
        "worlds": [{"th": list(worlds[y]["th"]), "c": cls_of[worlds[y]["xT"]], "S": lab[y]["S"], "beh": lab[y]["BEH"]}
                   for y in range(n)],
        "prior": [fs(prior[y]) for y in range(n)], "beh_of_pair": beh_of_pair, "units": units,
        "leaves": [[y, k, fs(w)] for (y, k), w in leaf_items], "hists": hists, "traj": {"y": ty, "h": th_},
        "bayes": {tid: fs(rates[tid]) for tid in TARGETS},
    }


# ------------------------------------------------------------------------------------------------ selection
def quotas(stage):
    if stage == "formal":
        return {q: N_FORMAL_PER_Q for q in QUESTIONS}
    base, extra = divmod(N_DEV, len(QUESTIONS))
    plus = set(random.Random(f"v55/quota/{stage}").sample(list(QUESTIONS), extra))
    return {q: base + (q in plus) for q in QUESTIONS}


def select(stage, records):
    """mark `selected`: per question, fixed stream, without replacement, among eligible instances."""
    quo = quotas(stage)
    for q in QUESTIONS:
        ids = sorted(r["i"] for r in records if r["q"] == q and r["eligible"])
        chosen = set(random.Random(f"v55/select/{stage}/{q}").sample(ids, quo[q]))
        for r in records:
            if r["q"] == q:
                r["selected"] = r["eligible"] and r["i"] in chosen
    return records


def build(stage):
    rows = load_rows(stage)
    recs = [build_record(stage, q, i, load_saved(stage, q, i), rows.get((q, i))) for q, i in list_instances(stage)]
    return {"meta": {"experiment": "v55_text_channel", "stage": stage, "layer": LAYER[stage], "arm": ARM,
                     "tau": str(TAU), "quotas": {str(q): n for q, n in quotas(stage).items()},
                     "streams": ["v55/quota/<stage>", "v55/select/<stage>/<q>", "v55/traj/<stage>/<q>/<i>",
                                 "v55/ydraw/<stage>/<q>/<i>/<history index>"]},
            "instances": select(stage, recs)}


def dumps(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def selection_digest(sample):
    """sha256 of the selected instances with their sampled trajectory (hidden state index, registered history)."""
    sel = [[r["id"], r["traj"]["y"], r["hists"][r["traj"]["h"]]["hist"]] for r in sample["instances"] if r["selected"]]
    return hashlib.sha256(dumps(sel).encode("utf-8")).hexdigest()


def load_sample(stage):
    with open(raw_root() / f"sample_{stage}.json", encoding="utf-8") as fh:
        return json.load(fh)


def summary(sample):
    recs = sample["instances"]
    el, sel = [r for r in recs if r["eligible"]], [r for r in recs if r["selected"]]

    def mean(rs, tid):
        return float(sum(F(r["bayes"][tid]) for r in rs) / len(rs)) if rs else None

    def desc(rs):
        return {"n": len(rs), "per_question": {q: sum(r["q"] == q for r in rs) for q in QUESTIONS},
                "per_stratum": {s: sum(r["stratum"] == s for r in rs) for s in ("margin", "middle", "none")},
                "bayes_T1": mean(rs, "T1"), "bayes_T2": mean(rs, "T2"), "bayes_BEH": mean(rs, "BEH"),
                "bayes_asset": (float(sum(F(r["bayes"][t]) for r in rs for t in ASSET) / (3 * len(rs))) if rs else None),
                "bayes_S": mean(rs, "S"),
                "histories_per_instance": sum(len(r["hists"]) for r in rs) / len(rs) if rs else None,
                "leaves_per_instance": sum(len(r["leaves"]) for r in rs) / len(rs) if rs else None}
    return {"all": desc(recs), "eligible": desc(el), "selected": desc(sel),
            "excluded_attribute_single_value": [r["id"] for r in recs if not r["eligible"]],
            "selection_digest": selection_digest(sample)}


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in LAYER:
        sys.exit(__doc__)
    stage = sys.argv[1]
    out = raw_root()
    out.mkdir(parents=True, exist_ok=True)
    sample = build(stage)
    (out / f"sample_{stage}.json").write_text(dumps(sample), encoding="utf-8")
    print(json.dumps(summary(sample), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
