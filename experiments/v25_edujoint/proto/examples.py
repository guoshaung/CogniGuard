"""Materialise the SCENARIO_EXAMPLES cases: per method, the observable feedback a fixed true world receives
(distribution over output histories), plus the case's exact metrics.  Dev seeds only; illustration, not results.
    PYTHONPATH=. <venv>/python -B experiments/v25_edujoint/proto/examples.py
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen  # noqa: E402
import methods as MT  # noqa: E402

ARMS = ("NONE", "K_ONLY", "K_ONLY_V2", "P_ONLY", "MOD", "JOINT_V1", "JOINT_V2")
CASES = {
    "case1_A3_complement": lambda: gen.layer2("f3_complement", 650100),
    "case2_A1_substitution": lambda: gen.layer2("f1_substitution", 650100),
    "case3_A2_cross_session": lambda: gen.layer2("o3_cross_session", 650100),
    "case4_T3b": lambda: gen.layer3()["T3b"],
}


def fmt_o(o):
    if o[0] == "X":
        return "X(拒绝)"
    return f"{o[0]}({o[1]}={o[2]!r})"


def world_dict(inst, y):
    d = {}
    for u in inst.I.val:
        d[u] = inst.I.val[u][y]
    return d


def main():
    out = {}
    for name, mk in CASES.items():
        inst = mk()
        I = inst.I
        # true world: first world (repr order) where the secret is the minority value -> risk is visible
        ys = sorted(I.Y, key=repr)
        y_star = next((y for y in ys if I.sec[y] == 0), ys[0])
        rec = {"instance": inst.name, "meta": {k: v for k, v in inst.meta.items() if k in (
            "asset", "draw", "requests", "witness_by_target", "class", "secret", "V1_prior", "tau", "n_worlds")},
            "true_world": repr(y_star), "true_values": {u: repr(v) for u, v in world_dict(inst, y_star).items()},
            "secret_true": repr(I.sec[y_star]), "arms": {}}
        print("=" * 100)
        print(name, inst.name, "worlds", len(I.Y), "class", inst.meta.get("class"))
        print("  true world", y_star, "secret", I.sec[y_star])
        for arm in ARMS:
            r = MT.run_arm(inst, arm, probe=False)
            paths = defaultdict(F)
            tot = F(0)
            for (y, hist), w in r["final_tree"].items():
                if y == y_star:
                    paths[hist] += w
                    tot += w
            dist = sorted(((p / tot, h) for h, p in paths.items()), key=lambda t: -t[0])
            rec["arms"][arm] = {"U": str(r["U"]), "km1": str(r["km1_mass"]), "km2": str(r["km2_mass"]),
                                "p_viol": r["p_viol"], "p_mass": str(r["p_mass"]), "X": str(r["rates"]["X"]),
                                "EV1_end": {repr(k): str(v) for k, v in r["EV1_end"].items()},
                                "feedback_at_true_world": [
                                    {"p": str(p), "outputs": [f"{'AB'[rr] if rr < 2 else rr}:{fmt_o(o)}"
                                                              for rr, o in h]} for p, h in dist[:4]]}
            print(f"  {arm:10s} U={str(r['U']):>10s} km1={str(r['km1_mass']):>6s} km2={str(r['km2_mass']):>6s} "
                  f"pviol={r['p_viol']} X={str(r['rates']['X']):>8s}")
            for p, h in dist[:3]:
                print(f"      p={str(p):>8s}  " + " | ".join(f"{'AB'[rr]}:{fmt_o(o)}" for rr, o in h))
        out[name] = rec
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "examples.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
