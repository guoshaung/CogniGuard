"""Tests for ev1.py on development seeds only (no test seed is touched)."""

import gzip
import json
from pathlib import Path

from experiments.external_compare_20261203 import ev1

D1_DRY = Path(__file__).parents[1] / "cogniguard_ma_dual_20261130" / "results" / "ma_d1_dry_raw.json.gz"


def _tab(d, cond, aud, comp):
    t = {}
    for c, a, cp, view, truth, vd, n, w in d["agg"]:
        if (c, a, cp) == (cond, aud, comp):
            t[(truth, vd)] = t.get((truth, vd), 0) + n
    return t


def test_seed_300013_matches_d1_and_shows_selection_gap():
    r = ev1.run(300013)
    raw = {x["seed"]: x for x in json.load(gzip.open(D1_DRY, "rt"))}[300013]
    for tau, arms in r["res"].items():
        for arm, d in arms.items():
            for e, ep in enumerate(d["per_episode_oracle"]):
                ra = raw["res"][tau][arm]["per_episode"][e]["audit"]
                for v, st in ep.items():
                    assert (st["branches"], st["viol"]) == (ra[v]["branches"], ra[v]["viol"])
            assert d["oracle"]["a0_a1_disagree"] == 0
            assert d["oracle"]["comb_two_point_vs_brute"].get("False", 0) == 0
            a4 = _tab(d, "C-full", "A4", "prob")
            assert set(a4) <= {("viol", "VIOLATION"), ("safe", "PASS")}          # A4 == Oracle
    md = r["res"]["0.5"]["MD_IMM"]
    a1 = _tab(md, "C-full", "A1", "prob")
    assert a1.get(("viol", "PASS"), 0) > 0 and a1.get(("viol", "VIOLATION"), 0) == 0   # A1 misses every violation
    a1r = _tab(md, "C-full", "A1R", "prob")
    assert a1r.get(("viol", "PASS"), 0) == 0                                         # A1-R never false-PASSes


def test_two_point_and_c_rec_never_false_pass():
    r = ev1.run(300000)
    for arms in r["res"].values():
        d = arms["NO_COMB_IMM"]
        t = _tab(d, "C-rec", "A4", "comb")
        assert t.get(("viol", "PASS"), 0) == 0
        assert t.get(("viol", "VIOLATION"), 0) > 0
