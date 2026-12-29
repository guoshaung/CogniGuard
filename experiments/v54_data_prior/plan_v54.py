"""V54 formal plan: questions 1 and 2 redrawn, questions 3 and 4 as in V53.

Why: V53 (comparison A2) shares its formal real-program instances with V54.  Its formal run was stopped on
2026-12-29 after it had run its methods on 112 of them (question 1: 60, question 2: 52); those results are sealed
and were not read by the V54 side.  The author decided (2026-12-29) to redraw V54's formal instances of questions 1
and 2; questions 3 and 4 were not touched by V53 and are kept.  The dev plan is unchanged.

Rule: exactly the V53 generator's rule (gen_v53_shared._fill: same asset, split, draw rule, strata, quotas 30 / 10 /
20 and the test-part threshold MIN_TEST = 5), with
  - a new stream prefix REDRAW_STREAM: draw i of question q uses random.Random(f"v54/formal/{q}/{i}");
  - excluded keys: the old V49 / V49B instances, the V53 dev instances and all 60 V53 formal instances of the
    question (including those V53 had not reached).
Instances of a redrawn question are built by gen_v53_shared.instance_v53 with the same stream prefix, so the draw
and the request sequence come from the new stream; the construction code itself is the frozen V53 code.
Files: plan/v53_real_plan_formal.json = the V53 formal plan (byte copy; source of questions 3 and 4 and of the
exclusions); plan/real_plan_formal.json = the V54 formal plan written by build().
`python plan_v54.py` rebuilds the V54 formal plan into a temporary directory and compares it with plan/.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import random
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_v53_shared as G3  # noqa: E402

REDRAW_STREAM = "v54"
REDRAW_Q = (1, 2)
V53_FORMAL = HERE / "plan" / "v53_real_plan_formal.json"
V53_FORMAL_SHA = "725f21b03381c19b46ede6ee1f70c27251b43dab339070bd89b17a41f76920b9"


@contextlib.contextmanager
def _stream(prefix):
    """the frozen generator reads its stream prefix from the module constant STREAM at call time."""
    old = G3.STREAM
    G3.STREAM = prefix
    try:
        yield
    finally:
        G3.STREAM = old


def stream_of(q, stage):
    return REDRAW_STREAM if stage == "formal" and q in REDRAW_Q else G3.STREAM


def instance_v54(q, i, stage, tau=None, prior_override=None):
    """gen_v53_shared.instance_v53 under the stream of (q, stage)."""
    kw = {} if tau is None else {"tau": tau}
    with _stream(stream_of(q, stage)):
        return G3.instance_v53(q, i, stage, prior_override=prior_override, **kw)


def plan_keys(plan, q, stream):
    """generator keys of the selected draws of question q in `plan` (draws replayed under `stream`)."""
    a = G3.asset(q)
    out = set()
    for i, _, _ in plan["questions"][str(q)]["selected"]:
        dr, _ = G3.GV.draw(random.Random(f"{stream}/{plan['stage']}/{q}/{i}"), a)
        out.add(G3.key_of(dr))
    return out


def build(out_dir=None):
    """V54 formal plan (dict); written to out_dir/real_plan_formal.json when out_dir is given."""
    raw = V53_FORMAL.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == V53_FORMAL_SHA, "V53 formal plan copy changed"
    v53f = json.loads(raw)
    dev = G3.plan("dev")
    assert v53f["salt"] == G3.SALT and v53f["stream"] == G3.STREAM and v53f["min_test"] == G3.MIN_TEST
    out = json.loads(raw)
    out["v54"] = {"redrawn_questions": list(REDRAW_Q), "redraw_stream": REDRAW_STREAM,
                  "v53_formal_plan_sha256": V53_FORMAL_SHA,
                  "reason": "V53 ran its methods on 112 shared formal instances of questions 1 and 2 before it was "
                            "stopped (results sealed, not read); author decision 2026-12-29: redraw questions 1 "
                            "and 2"}
    for q in REDRAW_Q:
        forbid = G3.old_keys(q) | plan_keys(dev, q, G3.STREAM) | plan_keys(v53f, q, G3.STREAM)
        with _stream(REDRAW_STREAM):
            sel, _, stats = G3._fill(q, "formal", forbid)
        stats["excluded_keys"] = len(forbid)
        out["questions"][str(q)] = {"selected": sel, "stats": stats, "stream": REDRAW_STREAM}
    if out_dir is not None:
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        json.dump(out, open(Path(out_dir) / "real_plan_formal.json", "w"), indent=1)
    return out


def check():
    """rebuild into a temporary directory; byte-compare with plan/real_plan_formal.json."""
    with tempfile.TemporaryDirectory() as d:
        build(d)
        got = (Path(d) / "real_plan_formal.json").read_bytes()
    have = (HERE / "plan" / "real_plan_formal.json").read_bytes()
    return {"rebuilt_sha256": hashlib.sha256(got).hexdigest(), "plan_sha256": hashlib.sha256(have).hexdigest(),
            "identical": got == have}


if __name__ == "__main__":
    print(json.dumps(check(), indent=1))
