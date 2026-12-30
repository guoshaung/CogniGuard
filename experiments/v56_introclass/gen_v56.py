"""V56 instances: the UNCHANGED V49/V49B generator and stratified draw on the IntroClass bank.

Nothing in experiments/v49_real_programs is edited or copied.  Three things are bound at import time:
  1. data     : gen_v49._bank = the IntroClass bank; QUESTIONS = the problems that pass the stage-0 gate.  The candidate
                pool of a problem = its discriminating tests (V49 stage-0 strict rule: among TRAIN unique submissions
                both pass and fail occur in >= 5 %).  In V49 every test of the kept questions was discriminating, so
                "all tests" and "all discriminating tests" were the same pool there.
  2. streams  : the generator's random streams "v49/<layer>/<q>/<i>" become "v56/<layer>/<q>/<i>" (layer = formal | dev).
  3. nothing else.  The draw rule, prior, units, secret, targets, requests, V0 layers and quotas are V49B's own code.
"""
import json
import os
import random
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
V49 = HERE.parent / "v49_real_programs"
for p in (V49, V49.parent.parent):
    sys.path.insert(0, str(p))
import gen_v49 as GV  # noqa: E402

STAGE0 = HERE / "stage0" / "STAGE0_SUMMARY_V56.json"


def strict_tests(b):
    tr = [s["vec"] for s in b["subs"] if s["split"] == "train"]
    out = []
    for i, t in enumerate(b["tests"]):
        p = sum(v[i] == "P" for v in tr)
        if tr and 20 * p >= len(tr) and 20 * (len(tr) - p) >= len(tr):
            out.append(t["id"])
    return out


class Asset(GV.RealAsset):
    """RealAsset whose candidate tests are the discriminating ones; classes are still vectors over ALL tests."""

    def __init__(self, q):
        super().__init__(q)
        self.name = f"introclass_{q}"
        self.tests = strict_tests(GV.bank()[q])


def _stream(s):
    assert s.startswith("v49/"), s
    return random.Random("v56/" + s[4:])


STREAMS = SimpleNamespace(Random=_stream)


def bind(questions=None):
    GV._bank = json.load(open(os.environ["V56_BANK"]))
    GV.RealAsset = Asset
    GV.random = STREAMS
    if questions is None:
        questions = json.loads(STAGE0.read_text())["gate_problems"]
    GV.QUESTIONS = tuple(questions)
    return GV
