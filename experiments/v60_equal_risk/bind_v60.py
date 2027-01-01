"""V60 data binding: bind_v59 (unchanged) plus the streams "v60/<course>/<stage>/<q>/<i>" for new draws."""
import random as _random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "v59_robust_mixing"))
import bind_v59 as B9  # noqa: E402

key_of = B9.key_of


def bind(course):
    GV, R1, RB9 = B9.bind(course)
    s, old = GV.random, GV.random.Random

    def rnd(x=None):
        if isinstance(x, str) and x.startswith("v49/v60-"):
            return _random.Random(f"v60/{course}/" + x[len("v49/v60-"):])
        return old(x)
    s.Random = rnd
    return GV, R1, RB9
