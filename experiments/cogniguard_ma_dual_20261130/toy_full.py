"""Pre-freeze check 1: the minimal counterexample with the FULL channel matrices (all outputs, D and X),
posteriors of every view under the counterfactual channels M_A, M_B and under the actual stitched channel,
and the joint fix. Exact fractions where the LP solution is rational."""
from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path

from experiments.cogniguard_c2_diag_20261130 import c2fix

HERE = Path(__file__).parent
S = [1, 2, 3, 4, 5]
A, B = [1, 2, 3], [4, 5]


def post(M, worlds):
    out = {}
    for o in ("D", "X"):
        g = {s: Fraction(1, 5) * Fraction(M[s].get(o, 0.0)).limit_denominator(1000) for s in worlds}
        z = sum(g.values())
        out[o] = None if z == 0 else {"P(o)": str(z / (Fraction(len(worlds), 5))),
                                      "posterior": {s: str(v / z) for s, v in g.items()},
                                      "V": float(max(g.values()) / z)}
    return out


def main():
    r = c2fix.toy()
    ch = {name: {s: {o: str(Fraction(r[name][s].get(o, 0.0)).limit_denominator(1000)) for o in ("D", "X")} for s in S}
          for name in ("M_A", "M_B", "stitched", "joint_fix_M")}
    res = {"thresholds": {"i": 0.34, "ij|A": 0.34, "ij|B": 0.5}, "channels": ch, "posteriors": {}}
    for name in ("M_A", "M_B", "stitched", "joint_fix_M"):
        M = r[name]
        res["posteriors"][name] = {"i (all of S)": post(M, S), "ij|A": post(M, A), "ij|B": post(M, B)}
    (HERE / "results" / "toy_full.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
