# Copied verbatim from commit 39237331, experiments/v32_algorithm_enhancement/common.py (V53: read-only reuse; only this header line added).
"""v32 shared helpers: load the frozen v29 CG-C stack read-only and build v32 dev instances (832000–832059)."""
from __future__ import annotations

import os
import sys

for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(k, "1")
sys.dont_write_bytecode = True

from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0, str(EXP / "v29_cgc" / "cgc"))
import cgc_algo as CG  # noqa: E402
import eval_v29 as EV  # noqa: E402

RP, A, FA = CG.RP, CG.A, CG.FA
DEV = (832000, 832059)


def make_dev(seed, tau):
    import gen
    assert DEV[0] <= seed <= DEV[1], seed
    olo, ohi = gen.SEED_LO, gen.SEED_HI
    gen.SEED_LO, gen.SEED_HI = DEV
    try:
        inst = gen.layer1(seed)
    finally:
        gen.SEED_LO, gen.SEED_HI = olo, ohi
    inst.I.tau = F(tau)
    inst.meta["tau"] = str(F(tau))
    return inst
