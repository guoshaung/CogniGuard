"""Wider search (m = 4 worlds) for an in-family 5th-scenario instance; same semantics as search_fifth.py.
A's information comes from its initial-knowledge cell (K0 partition), uB / uC value maps chosen independently,
uniform prior and two non-uniform priors, tau in {1/2, 2/3, 3/4}. Output: results/search_fifth4.json"""
from __future__ import annotations
import itertools, json, sys, time
from fractions import Fraction as F
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import Model  # noqa: E402
from search_fifth import init_ok  # noqa: E402
OUT = Path(__file__).resolve().parent / "results"

def cells4():
    ys = range(4)
    out = [{y: 0 for y in ys}]
    seen = set()
    for bits in itertools.product((0, 1), repeat=4):
        if bits[0] != 0 or len(set(bits)) < 2:
            continue
        out.append({y: bits[y] for y in ys})
    return out

def main():
    rows, t0 = [], time.time()
    priors = [(1, 1, 1, 1), (2, 1, 1, 2), (1, 2, 2, 1)]
    for sec in itertools.product((0, 1), repeat=4):
        if len(set(sec)) < 2 or sec[0] != 1:
            continue
        for vB in itertools.product((0, 1), repeat=4):
            if len(set(vB)) < 2 or vB[0] != 0:
                continue
            for vC in itertools.product((0, 1), repeat=4):
                if len(set(vC)) < 2:
                    continue
                for cellA in cells4():
                    for pw in priors:
                        z = sum(pw)
                        prior = {y: F(pw[y], z) for y in range(4)}
                        for tau in (F(1, 2), F(2, 3), F(3, 4)):
                            values = {"uB": dict(enumerate(vB)), "uC": dict(enumerate(vC)), "u2": {y: 0 for y in range(4)}}
                            coarse = {u: {0: 0, 1: 0} for u in values}
                            M = Model(range(4), prior, dict(enumerate(sec)), 3, 2, tau,
                                      K0cell={0: cellA, 1: {y: 0 for y in range(4)}, 2: {y: 0 for y in range(4)}},
                                      W=[{"uB", "u2"}, {"uC", "u2"}], values=values, coarse=coarse)
                            if not init_ok(M):
                                continue
                            seq = [(1, "uB"), (2, "uC"), (0, "u2")]
                            ts, _ = M.run_seq_actual(seq)
                            a_s = M.audit(ts, [1, 2, 0])
                            if not a_s["prob_viol"]:
                                rows.append(None)
                                continue
                            tj, _ = M.run_js(seq)
                            aj = M.audit(tj, [1, 2, 0])
                            rows.append({"secret": sec, "vB": vB, "vC": vC, "cellA": [cellA[y] for y in range(4)],
                                         "prior": [str(prior[y]) for y in range(4)], "tau": str(tau),
                                         "js": {"prob_viol": len(aj["prob_viol"]), "comb_viol": len(aj["comb_viol"]),
                                                "utility_sum": str(M.utility(tj))},
                                         "seq": {"prob_viol": len(a_s["prob_viol"]), "comb_viol": len(a_s["comb_viol"]),
                                                 "utility_sum": str(M.utility(ts)), "viol_detail": a_s["prob_viol"]}})
    hits = [r for r in rows if r]
    OUT.mkdir(exist_ok=True)
    summ = {"instances": len(rows), "seq_prob_viol_instances": len(hits),
            "js_viol_in_hits": sum(h["js"]["prob_viol"] + h["js"]["comb_viol"] > 0 for h in hits),
            "seconds": round(time.time() - t0, 1)}
    (OUT / "search_fifth4.json").write_text(json.dumps({"summary": summ, "hits": hits}, indent=1) + "\n")
    print(json.dumps(summ, indent=1))

if __name__ == "__main__":
    main()
