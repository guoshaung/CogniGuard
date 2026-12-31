"""V59 data binding: refactory | introclass | openmaic -> (GV, R1, RB9, layer names).  One course per process.
Existing generators are imported unchanged.  New V59 draws use the streams "v59/<course>/<stage>/<q>/<i>"."""
import json
import os
import random as _random
import sys
import types
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
COURSE = None


def _shim(inner, course):
    s = types.SimpleNamespace(**{k: getattr(_random, k) for k in dir(_random) if not k.startswith("_")})

    def rnd(x=None):
        if isinstance(x, str) and x.startswith("v49/v59-"):
            return _random.Random(f"v59/{course}/" + x[len("v49/v59-"):])
        return inner(x)
    s.Random = rnd
    return s


def bind(course):
    global COURSE
    assert COURSE in (None, course)
    COURSE = course
    if course == "openmaic":                               # table 9: generator and plan of the V57 branch, read-only
        E = Path(os.environ["V57_EXP"])
        sys.path.insert(0, str(E / "v57_openmaic_joint"))
        import gen_v57 as G7
        GV, inner = G7.GV, G7.SHIM.Random
    elif course == "introclass":
        sys.path.insert(0, str(EXP / "v56_introclass"))
        import gen_v56 as G6
        GV, inner = G6.bind(), G6.STREAMS.Random
    else:
        sys.path.insert(0, str(EXP / "v49_real_programs"))
        import gen_v49 as GV
        inner = _random.Random
    GV.random = _shim(inner if course != "introclass" else (lambda x: G6._stream(x)), course)
    import run_v49 as R1
    import run_v49b as RB9
    assert R1.GV is GV and RB9.GV is GV
    if course == "introclass":
        RB9.random = G6.STREAMS
        RB9.STREAM = {"dev": "dev", "formal": "formal"}      # as run_v56.py
    return GV, R1, RB9


ROB = json.loads((EXP / "v49_real_programs" / "ROBUST_FROZEN_V49B.json").read_text())["chosen"]
ROB = (ROB[0], F(ROB[1]))
assert ROB == (5, F(1, 10))
OLD_LAYER = {"refactory": {"dev": "v49b-dev", "formal": "v49b-formal"}, "introclass": {"dev": "dev", "formal": "formal"},
             "openmaic": {"dev": "v57-dev", "formal": "v57-formal"}}


def old_units(course, stage, RB9):
    """margin-layer units of the published experiments: [(q, i, V0)]."""
    if course == "openmaic":
        import gen_v57 as G7
        return G7.units(stage)
    return [(q, i, v0) for q in RB9.GV.QUESTIONS for i, L, v0 in RB9.strata(q, stage)[0] if L == "margin"]


def key_of(dr):
    return (tuple(dr["pool"]), tuple(sorted(dr["support"])))
