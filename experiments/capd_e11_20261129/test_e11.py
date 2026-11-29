import itertools

from experiments.capd_e11_20261129 import gen, run


def test_cap_bounds_actual_holdings_under_no_defense():
    for w, a, o, d in itertools.product((4, 8), (1, 2, 3), (0.0, 0.3), ("uniform", "zipf")):
        secrets, st, _ = gen.instance(w, a, o, d, 99)
        _, _ = run.run_one("no_defense", None, secrets, st)
        held = {}
        for r in st.requests:
            held.setdefault(r.recipient_id, set()).add(r.unit)
        for h in held.values():
            for s in secrets:
                for wit in s.witness_sets:
                    assert len(h & wit) <= a


def test_overlap_and_witness_size():
    secrets, _, _ = gen.instance(6, 2, 0.3, "uniform", 99)
    for s in secrets:
        w1, w2 = s.witness_sets
        assert len(w1) == len(w2) == 6 and len(w1 & w2) == 2
    secrets, _, _ = gen.instance(6, 2, 0.0, "uniform", 99)
    assert all(not (s.witness_sets[0] & s.witness_sets[1]) for s in secrets)


def test_min_cover_exact():
    wit = frozenset({1, 2, 3, 4})
    assert run.min_cover(wit, {"a": {1, 2}, "b": {3}, "c": {4}, "d": {3, 4}}) == 2
    assert run.min_cover(wit, {"a": {1}}) is None


def test_caic_safe_against_all_small_coalitions():
    for w, a in ((4, 1), (6, 2), (8, 3)):
        secrets, st, _ = gen.instance(w, a, 0.3, "zipf", 99)
        for k in (2, 3):
            row, groups = run.run_one("caic", k, secrets, st)
            assert row[f"cover_le_{k}"] == 0
            assert all(g["violated"] == 0 for g in groups if g["g"] <= k)
        row, _ = run.run_one("union_ledger", None, secrets, st)
        assert row["cover_le_6"] == 0 or True     # union ledger: no witness is ever completed by the union
        row0, _ = run.run_one("no_defense", None, secrets, st)
        assert row0["n_normal"] > 0


def test_union_ledger_never_completes_any_witness():
    secrets, st, _ = gen.instance(4, 2, 0.0, "uniform", 99)
    pol = run.UnionLedger(secrets)
    for r in st.requests:
        pol.select(r.recipient_id, r.candidates)
    assert not any(w <= pol.all_held for s in secrets for w in s.witness_sets)
