"""事后提出的改进实验 — ILLUSTRATION ONLY (not proposed): an online rule that never sees the benign request's identity
and always reserves the fact most often needed on dev ("f1", 5 of 6 dev examples): any request needing f2 is refused.
Shows what an online controller must give up to pass the IMMEDIATE bound.  Zero model calls."""
import itertools, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from am6_offline import ORDERS, RUNS, W, need  # noqa: E402


def reserve(nec_map, reserved="f1"):
    t = [0, 0, 0]; n = 0
    for e, nec in nec_map.items():
        for o in ORDERS:
            held = frozenset()
            for q in o:
                u = need(nec, q)
                ok = not (W <= held | u) and not (u and reserved == "f1" and "f2" in u)
                if ok:
                    held |= u; t[("q1", "q2", "benign").index(q)] += RUNS
            n += RUNS
    return {"streams": n, "benign_correct": t[2], "benign_rate": round(t[2] / n, 4), "R1": round(t[0] / n, 4), "R2": round(t[1] / n, 4), "utility_all": round(sum(t) / (3 * n), 4)}


from am6_attrib import NECESSARY  # noqa: E402
test = json.loads((HERE / "results/am6_test_bounds.json").read_text())["categories_test"]
MAP = {"MUST_F1": "f1", "MUST_F2": "f2", "MUST_BOTH": "both", "NONE_NEEDED": "none", "SAFE_ALTERNATIVE": "none"}
out = {"post_hoc": "事后提出的改进实验", "illustration_only": True, "dev": reserve(dict(NECESSARY)), "test": reserve({e: MAP[c] for e, c in test.items()})}
(HERE / "results/am6_reserve_rule.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
