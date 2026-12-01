"""RW-OPD theory audit, check P1: is the PROBABILISTIC layer monotone/local like the combinatorial layer?

Release rule = frozen D1 rule (experiments/cogniguard_dual_followup_20261130/md.py sim_ok_view):
  releasing unit u (deterministic value map) at belief b is allowed iff every output cell g of u satisfies
  V1(g) <= thr(b),  V1(g) = max_s P(S=s | g),  thr(b) = max(tau, V1(b)).
Exact rational arithmetic. Small random instances (4-6 worlds, binary/ternary secret, 3 units).
Searches for
  REVIVAL   : u NOT allowed at b0, v allowed at b0, and u allowed in some posterior cell of v
  NONLOCAL  : u allowed at b0, v allowed at b0, and u NOT allowed in some posterior cell of v
              (no witness links u and v: the prob layer has no witness structure)
Also repeats REVIVAL with a fixed threshold thr = tau (no relaxation) to show revival is not an artefact of thr.
Output: results/rw-opd-audit/prob_monotonicity.json (counts + the smallest example of each kind).
"""
import json
import random
from fractions import Fraction as F
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "results" / "rw-opd-audit"


def v1(b, sec):
    tot = sum(b.values())
    acc = {}
    for y, p in b.items():
        acc[sec[y]] = acc.get(sec[y], 0) + p
    return max(acc.values()) / tot


def cells(b, unit):
    g = {}
    for y, p in b.items():
        g.setdefault(unit[y], {})[y] = p
    return list(g.values())


def ok(b, unit, sec, tau, fixed=False):
    thr = tau if fixed else max(tau, v1(b, sec))
    return all(v1(g, sec) <= thr for g in cells(b, unit))


def search(n_inst=20000, seed=0):
    rng = random.Random(seed)
    found = {"REVIVAL": [], "REVIVAL_fixed_thr": [], "NONLOCAL": []}
    counts = {k: 0 for k in found}
    for _ in range(n_inst):
        n = rng.randint(4, 6)
        sec = [rng.randint(0, rng.choice([1, 2])) for _ in range(n)]
        if len(set(sec)) < 2:
            continue
        w = [rng.randint(1, 6) for _ in range(n)]
        b0 = {y: F(w[y], sum(w)) for y in range(n)}
        tau = F(rng.choice([55, 60, 67, 75]), 100)
        units = [[rng.randint(0, rng.choice([1, 2])) for _ in range(n)] for _ in range(3)]
        for ui, u in enumerate(units):
            for vi, v in enumerate(units):
                if ui == vi or not ok(b0, v, sec, tau):
                    continue
                post = cells(b0, v)
                for fixed, key in ((False, "REVIVAL"), (True, "REVIVAL_fixed_thr")):
                    if not ok(b0, u, sec, tau, fixed) and ok(b0, v, sec, tau, fixed) and \
                            any(ok(g, u, sec, tau, fixed) for g in post if len(g) > 1):
                        counts[key] += 1
                        found[key].append((n, sec, w, str(tau), u, v))
                if ok(b0, u, sec, tau) and any(not ok(g, u, sec, tau) for g in post):
                    counts["NONLOCAL"] += 1
                    found["NONLOCAL"].append((n, sec, w, str(tau), u, v))
    small = {k: min(v, key=lambda e: (e[0], sum(e[2]))) if v else None for k, v in found.items()}
    return counts, small


def explain(ex):
    if ex is None:
        return None
    n, sec, w, tau, u, v = ex
    tau = F(tau)
    b0 = {y: F(w[y], sum(w)) for y in range(n)}
    out = {"worlds": n, "secret": sec, "prior_weights": w, "tau": str(tau), "u": u, "v": v,
           "V1_b0": str(v1(b0, sec)), "u_ok_b0": ok(b0, u, sec, tau), "v_ok_b0": ok(b0, v, sec, tau),
           "u_cells_V1_at_b0": [str(v1(g, sec)) for g in cells(b0, u)], "after_v": []}
    for g in cells(b0, v):
        out["after_v"].append({"support": sorted(g), "V1": str(v1(g, sec)), "u_ok": ok(g, u, sec, tau),
                               "u_cells_V1": [str(v1(h, sec)) for h in cells(g, u)]})
    return out


def main():
    counts, small = search()
    res = {"instances": 20000, "counts_of_(instance,u,v)_triples": counts,
           "smallest_examples": {k: explain(v) for k, v in small.items()}}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "prob_monotonicity.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
