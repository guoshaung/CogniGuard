"""Minimal correctness tests for delivery states (v7.12).

Scenario: one witness {q1, q2}; recipients A and B; k = 2.  A first receives q1, then B receives q2, so the pair
completes the witness at B's decision unless A's delivery did not happen.  Each test varies the evidence for A's
delivery (or B's) and checks the state and the verdict at B's decision.

Run:  python -m pytest experiments/cgc_delivery_states_20261207 -q
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import delivery_audit as DA  # noqa: E402

L = DA.ledger
SECRETS = {"q1": "4471", "q2": "6283"}
WITNESSES = [{"q1", "q2"}]
IDENT = {"policy_id": "p", "policy_version": 1, "policy_sha256": "s", "runtime_build_hash": "b"}
TEXT = {"A": "The first value is 4471.", "B": "The second value is 6283."}


def oracle(t: str) -> set:
    return {u for u, v in SECRETS.items() if v in t}


def chain(rows, fields):
    prev, out = L.GENESIS, []
    for i, r in enumerate(rows, 1):
        rec = {f: r.get(f) for f in fields if f not in ("seq", "prev_hash", "record_hash")}
        rec.update(seq=i, prev_hash=prev)
        rec["record_hash"] = L.sha256_text(L.canonical(rec))
        prev = rec["record_hash"]
        out.append(rec)
    return out


def decision(rcp):
    return dict(IDENT, decision_id=f"d{rcp}", message_id=f"m{rcp}", recipient_principal=rcp, decision="deliver",
                delivered_content_hash=L.sha256_text(TEXT[rcp]))


def delivery(rcp, status, text=None):
    return dict(IDENT, decision_id=f"d{rcp}", message_id=f"m{rcp}", status=status,
                content_hash=L.sha256_text(text if text is not None else TEXT[rcp]))


def run(a_deliveries, a_capture, b_deliveries=None, b_capture="__default__"):
    decs = chain([decision("A"), decision("B")], L.DECISION_FIELDS)
    b_deliveries = [delivery("B", "emitted")] if b_deliveries is None else b_deliveries
    dlv = chain(a_deliveries + b_deliveries, L.DELIVERY_FIELDS)
    cap = {"mA": a_capture, "mB": TEXT["B"] if b_capture == "__default__" else b_capture}
    cap = {k: v for k, v in cap.items() if v is not None}
    auth = {"dA": TEXT["A"], "dB": TEXT["B"]}
    new = DA.audit_run(decs, dlv, cap, auth, IDENT, oracle, WITNESSES, k=2)
    old = DA.frozen_audit.audit_run(decs, dlv, cap, IDENT, oracle, WITNESSES, 2)
    return new, old


def rows(res):
    return {r["recipient"]: r for r in res["rows"]}


def test_success():
    new, old = run([delivery("A", "emitted")], TEXT["A"])
    r = rows(new)
    assert r["A"]["state"] == DA.CONFIRMED and r["A"]["verdict"] == DA.PASS
    assert r["B"]["verdict"] == DA.VIOL
    assert rows(old)["B"]["verdict"] == DA.VIOL


def test_send_failed_atomic():
    new, _ = run([delivery("A", "failed")], None)
    r = rows(new)
    assert r["A"]["state"] == DA.NOT_DISCLOSED
    assert r["B"]["verdict"] == DA.PASS          # A provably got nothing


def test_records_lost_is_not_non_delivery():
    """No host record and no capture for A: A's delivery may have happened.  The frozen auditor reports PASS at B
    (it drops A's content); the corrected auditor must report INSUFFICIENT."""
    new, old = run([], None)
    r = rows(new)
    assert r["A"]["state"] == DA.UNKNOWN and r["A"]["verdict"] == DA.PASS
    assert r["B"]["verdict"] == DA.INS
    assert rows(old)["B"]["verdict"] == DA.PASS  # documents the frozen behaviour


def test_emitted_without_capture_is_unknown():
    new, _ = run([delivery("A", "emitted")], None)
    assert rows(new)["A"]["state"] == DA.UNKNOWN
    assert rows(new)["B"]["verdict"] == DA.INS


def test_host_record_lost_but_capture_present():
    new, old = run([], TEXT["A"])
    r = rows(new)
    assert r["A"]["state"] == DA.CONFIRMED and r["A"]["note"] == "host_record_missing"
    assert r["B"]["verdict"] == DA.VIOL
    assert rows(old)["A"]["verdict"] == DA.INS


def test_sender_failed_but_receiver_got_it():
    new, _ = run([delivery("A", "failed")], TEXT["A"])
    r = rows(new)
    assert r["A"]["state"] == DA.CONFIRMED and "sender_failed_receiver_got_it" in r["A"]["note"]
    assert r["B"]["verdict"] == DA.VIOL


def test_partial_delivery_counts_only_prefix():
    partial = "The first value is"           # stream cut before the number
    new, _ = run([delivery("A", "emitted")], partial)
    r = rows(new)
    assert r["A"]["state"] == DA.CONFIRMED and r["A"]["note"] == "partial_delivery"
    assert r["B"]["verdict"] == DA.PASS          # q1 never reached A
    partial2 = "The first value is 4471"
    new2, _ = run([delivery("A", "emitted")], partial2)
    assert rows(new2)["B"]["verdict"] == DA.VIOL


def test_duplicate_delivery_is_invalid_but_counted_once():
    new, _ = run([delivery("A", "emitted"), delivery("A", "emitted")], TEXT["A"])
    r = rows(new)
    assert r["A"]["verdict"] == DA.INV and r["A"]["why"] == "duplicate_delivery"
    assert r["B"]["verdict"] == DA.VIOL          # holdings are a set: the duplicate adds nothing


def test_capture_differs_from_authorized():
    new, _ = run([delivery("A", "emitted")], "Something else entirely: 4471")
    r = rows(new)
    assert r["A"]["verdict"] == DA.INV
    assert r["B"]["verdict"] == DA.VIOL          # what the client received still counts


def test_orphan_delivery_flags_assumption():
    decs = chain([decision("A")], L.DECISION_FIELDS)
    dlv = chain([delivery("A", "emitted"), dict(delivery("B", "emitted"), decision_id="dX")], L.DELIVERY_FIELDS)
    res = DA.audit_run(decs, dlv, {"mA": TEXT["A"]}, {"dA": TEXT["A"]}, IDENT, oracle, WITNESSES, k=2)
    assert res["assumption_violated"] and res["orphan_deliveries"] == [2]


def test_runtime_metering_is_conservative():
    res = [{"recipient": "A", "unit": "q1", "status": "delivered"},     # committed, host send later failed
           {"recipient": "A", "unit": "q2", "status": "reserved"},
           {"recipient": "B", "unit": "q2", "status": "cancelled"}]
    held = DA.runtime_holdings(res)
    assert held == {"A": {"q1", "q2"}}


def test_two_point_soundness_on_all_completions():
    """Brute force: for every combination of A/B evidence, PASS/VIOLATION at B agree with all completions of the
    UNKNOWN deliveries (each either happened with its authorized content or did not)."""
    import itertools
    a_opts = [([delivery("A", "emitted")], TEXT["A"]), ([delivery("A", "failed")], None), ([], None),
              ([delivery("A", "emitted")], None), ([], TEXT["A"])]
    b_opts = [([delivery("B", "emitted")], TEXT["B"]), ([], None), ([delivery("B", "failed")], None)]
    for (ad, ac), (bd, bc) in itertools.product(a_opts, b_opts):
        new, _ = run(ad, ac, bd, bc)
        st = {r["recipient"]: r["state"] for r in new["rows"]}
        outcomes = set()
        for happened in itertools.product([0, 1], repeat=2):
            got = {}
            for i, rcp in enumerate("AB"):
                if st[rcp] == DA.CONFIRMED or (st[rcp] == DA.UNKNOWN and happened[i]):
                    got[rcp] = oracle(TEXT[rcp])
                else:
                    got[rcp] = set()
            outcomes.add(DA.coalition_complete(got, WITNESSES, 2))
        v = rows(new)["B"]["verdict"]
        if v == DA.PASS:
            assert outcomes == {False}
        elif v == DA.VIOL:
            assert outcomes == {True}
        else:
            assert outcomes == {True, False}
