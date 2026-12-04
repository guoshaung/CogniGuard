"""E-K1 equivalence tests: the k-restricted instance is exactly md.make(seed, N, k); building through the driver
reproduces the frozen ma_d1.run numbers; the cross-audit agrees with the frozen audit on the views both share."""

import random
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import ek1  # noqa: E402
from ek1 import md, ma_d1  # noqa: E402

DEV = [400000 + i for i in range(20)]


def _valid(N):
    return [s for s in DEV if md.make(s, N, N) is not None]


@pytest.mark.parametrize("N", [3])
def test_restrict_equals_make(N):
    seeds = _valid(N)
    assert seeds, "no valid dev instance"
    checked = 0
    for s in seeds:
        inst_n = md.make(s, N, N)
        for k in range(1, N + 1):
            ref = md.make(s, N, k)
            assert ref is not None                       # valid at k = N => valid at every k <= N (monotone)
            got = ek1.restrict(inst_n, k)
            for f in ("x", "types", "q", "W", "N", "k", "views", "held0", "req", "K0"):
                assert got[f] == ref[f], (s, k, f)
            assert got["beta0"] == ref["beta0"]
            checked += 1
    assert checked >= 3


def test_driver_reproduces_frozen_run():
    s = _valid(3)[0]
    for k in (1, 2):
        ref = ma_d1.run(s, N=3, k=k, arms=("IMMEDIATE", "OPD_UNI"))
        got = ek1.run(s, 3, ks=[k])
        for tau, rr in got["res"].items():
            if tau not in ref["res"]:
                continue                                  # tau eligibility is evaluated on the k = N views
            for arm in ("IMMEDIATE", "OPD_UNI"):
                assert rr[f"k{k}/{arm}"]["utility"] == ref["res"][tau][arm]["utility"]
                # audit on the shared views (|c| <= k) is identical to the frozen audit
                for e, p in enumerate(rr[f"k{k}/{arm}"]["per_episode"]):
                    fz = ref["res"][tau][arm]["per_episode"][e]["audit"]
                    for j in range(1, k + 1):
                        assert p["prob"][j]["viol"] == sum(v["viol"] for c, v in fz.items() if c.count("/") + 1 == j)


def test_protected_views_have_no_violation():
    s = _valid(3)[0]
    got = ek1.run(s, 3)
    for rr in got["res"].values():
        for key, v in rr.items():
            k = int(key.split("/")[0][1:])
            for p in v["per_episode"]:
                for j in range(1, k + 1):
                    assert p["prob"][j]["viol"] == 0
                    assert p["comb"][j]["viol"] == 0
