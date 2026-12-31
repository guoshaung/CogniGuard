"""V57 instances: gen_v49 / run_v49 code unchanged, new random streams, margin stratum only (task section 4.1).

Draw i of question q, stage s in {dev, formal}: random.Random(f"v57/{s}/{q}/{i}") with the unchanged gen_v49.draw rule and
the V49B split (bank labels, salt v49-split/).  i = 0, 1, 2, ...; a draw is selected if
  V0 <= 13/20 (margin), the support classes have >= 5 submissions in the test part, and its key (pool, support set)
  is not used before: V49 (all planned seeds), V49B, V53 and V54 (dev and formal lists), V57 dev, or V57 itself.
Quotas per question: dev 5 (filled first), formal 20 (excludes dev).  No method is run here.
gen_v49 hard-codes the stream prefix "v49/"; the shim below maps "v49/v57-<stage>/..." to "v57/<stage>/..." and nothing
else.  The robust candidate resamples keep their run_v49 streams "v49/rob/{q}/{i}/{k}" (code unchanged).
`python gen_v57.py` writes plan/plan_v57.json (indices and V0 only) or, if present, rebuilds and compares it.
"""
from __future__ import annotations

import hashlib
import json
import random as _random
import sys
import types
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "v54_data_prior"))
import plan_v54 as P4  # noqa: E402  (frozen; read-only)

G3 = P4.G3
GV = G3.GV
QUOTA = {"dev": 5, "formal": 20}
MIN_TEST = 5
TAU = F(3, 4)
MAX_DRAWS = 200_000
PLAN = HERE / "plan" / "plan_v57.json"


def _stream(name):
    for s in QUOTA:
        if isinstance(name, str) and name.startswith(f"v49/v57-{s}/"):
            return name.replace(f"v49/v57-{s}/", f"v57/{s}/", 1)
    return name


SHIM = types.SimpleNamespace(**{k: getattr(_random, k) for k in dir(_random) if not k.startswith("_")})
SHIM.Random = lambda x=None: _random.Random(_stream(x))
GV.random = SHIM


def used_keys(q):
    dev53 = json.loads((HERE.parent / "v54_data_prior/plan/real_plan_dev.json").read_text())
    f53 = json.loads(P4.V53_FORMAL.read_text())
    f54 = json.loads((HERE.parent / "v54_data_prior/plan/real_plan_formal.json").read_text())
    out = {"v49_v49b": G3.old_keys(q), "v53_dev": P4.plan_keys(dev53, q, "v53"),
           "v53_formal": P4.plan_keys(f53, q, "v53"), "v54_formal": P4.plan_keys(f54, q, P4.stream_of(q, "formal"))}
    return out


def fill(q, stage, forbid):
    a = GV.RealAsset(q)
    tcnt = a.freq("test")[0]
    sel, keys, st, i = [], set(), Counter(), 0
    while len(sel) < QUOTA[stage]:
        if i >= MAX_DRAWS:
            return sel, keys, {"draws": i, **st, "FILLED": False}
        dr, _ = GV.draw(SHIM.Random(f"v49/v57-{stage}/{q}/{i}"), a)
        v0 = G3.v0_of(a, dr)
        k = G3.key_of(dr)
        if G3.layer_of(v0) != "margin":
            st["not_margin"] += 1
        elif sum(tcnt.get(v, 0) for v in dr["support"]) < MIN_TEST:
            st["thin_test"] += 1
        elif k in forbid or k in keys:
            st["used_before"] += 1
        else:
            keys.add(k)
            sel.append([i, str(v0)])
        i += 1
    return sel, keys, {"draws": i, **st, "FILLED": True}


def build():
    out = {"split_salt": "v49-split/", "tau": str(TAU), "min_test": MIN_TEST, "quota": QUOTA,
           "bank_sha256": hashlib.sha256(Path(GV.BANK).read_bytes()).hexdigest(), "questions": {}}
    for q in GV.QUESTIONS:
        u = used_keys(q)
        old = set().union(*u.values())
        d, dk, ds = fill(q, "dev", old)
        f, fk, fs = fill(q, "formal", old | dk)
        assert not (dk & old or fk & old or fk & dk)
        out["questions"][str(q)] = {"used_before": {k: len(v) for k, v in u.items()}, "used_before_union": len(old),
                                    "dev": d, "dev_stats": ds, "formal": f, "formal_stats": fs}
    return out


def units(stage):
    p = json.loads(PLAN.read_text())
    return [(int(q), i, F(v0)) for q, d in p["questions"].items() for i, v0 in d[stage]]


def instance(q, i, stage, tau=TAU):
    return GV.instance(q, i, layer=f"v57-{stage}", tau=tau)


if __name__ == "__main__":
    p = build()
    if PLAN.exists():
        print("plan identical:", json.loads(PLAN.read_text()) == json.loads(json.dumps(p)))
    else:
        PLAN.write_text(json.dumps(p, indent=1))
    for q, d in p["questions"].items():
        print(q, d["used_before"], d["used_before_union"], len(d["dev"]), d["dev_stats"], len(d["formal"]), d["formal_stats"])
