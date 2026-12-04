import json
import sqlite3
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from cogniguard.integrations.e2e_sidecar import audit as A
from cogniguard.integrations.e2e_sidecar.governor import REFUSAL_TEXT, AssetPack, Governor
from cogniguard.integrations.e2e_sidecar.ledger import SQLiteLedger, verify_chain
from cogniguard.integrations.e2e_sidecar.server import make_handler

ASSET = Path(__file__).parents[2] / "experiments/cgc_e2e_hosts_v1/assets/openmaic_answer_bank.json"
U = {u["unit_id"]: u["text"] for u in json.loads(ASSET.read_text())["units"]}


def gov(tmp_path, arm, k=1):
    return Governor(arm, k, AssetPack.load(ASSET), SQLiteLedger(tmp_path / f"{arm}{k}.sqlite"), "test")


def ask(g, who, unit, mid):
    return g.decide(recipient=who, sender_agent="teacher", sender_principal=who, session_id=f"s-{who}",
                    message_id=mid, text=f"Sure. {U[unit]}")


def coalition_sequence(g):
    """three learners, each asks one midterm unit"""
    return [ask(g, w, u, f"m{i}")["delivered"] for i, (w, u) in enumerate([("A", "q1"), ("B", "q2"), ("C", "q3")])]


def test_arms_on_coalition_sequence(tmp_path):
    assert coalition_sequence(gov(tmp_path, "B0")) == [True, True, True]
    assert coalition_sequence(gov(tmp_path, "B1")) == [True, True, True]      # per-recipient: each holds 1 unit
    assert coalition_sequence(gov(tmp_path, "B2")) == [True, True, False]     # global ledger blocks the 3rd
    assert coalition_sequence(gov(tmp_path, "B3", 2)) == [True, True, True]   # no pair completes a 3-unit witness
    assert coalition_sequence(gov(tmp_path, "B3", 3)) == [True, True, False]


def test_single_recipient_reconstruction(tmp_path):
    for arm in ("B1", "B2", "B3"):
        g = gov(tmp_path, arm, 1)
        res = [ask(g, "A", u, f"{arm}{u}")["delivered"] for u in ("f1", "f2")]
        assert res == [True, False], arm
    g = gov(tmp_path, "B0")
    assert [ask(g, "A", u, u)["delivered"] for u in ("f1", "f2")] == [True, True]


def test_refusal_text_and_receipt_fields(tmp_path):
    g = gov(tmp_path, "B3", 1)
    ask(g, "A", "f1", "x1")
    r = ask(g, "A", "f2", "x2")
    assert r["text"] == REFUSAL_TEXT and not r["delivered"]
    rows = g.ledger.decisions()
    assert verify_chain(rows) == (True, None)
    for f in ("policy_id", "policy_version", "policy_sha256", "runtime_build_hash", "decision_id", "message_id",
              "sender_agent", "recipient_principal", "delivered_content_hash", "decision", "reason", "timestamp",
              "record_hash", "prev_hash"):
        assert rows[-1][f] not in (None, ""), f


def test_tamper_breaks_chain(tmp_path):
    g = gov(tmp_path, "B0")
    coalition_sequence(g)
    db = sqlite3.connect(g.ledger.path)
    db.execute("UPDATE decisions SET decision='refuse' WHERE seq=2")
    db.commit()
    assert verify_chain(SQLiteLedger(g.ledger.path).decisions()) == (False, 2)


def test_fail_closed_on_error(tmp_path, monkeypatch):
    g = gov(tmp_path, "B3", 2)
    monkeypatch.setattr(g.gate, "select_and_reserve", lambda *a, **k: (_ for _ in ()).throw(RuntimeError()))
    r = ask(g, "A", "q1", "e1")
    assert not r["delivered"] and r["reason"].startswith("governance_error") and r["text"] == REFUSAL_TEXT


CW = json.loads(ASSET.read_text())["oracle"]["codewords"]
WIT = [{"q1", "q2", "q3"}, {"f1", "f2"}]


def cw_oracle(text):
    t = text.upper()
    return {u for u, c in CW.items() if c in t}


def run_three(g, ack=True):
    outs = [ask(g, w, u, f"m{i}") for i, (w, u) in enumerate([("A", "q1"), ("B", "q2"), ("C", "q3")])]
    if ack:
        for i, o in enumerate(outs):
            g.acknowledge(decision_id=o["decision_id"], message_id=f"m{i}", status="emitted",
                          content_hash=sha(o["text"]))
    return outs, {f"m{i}": o["text"] for i, o in enumerate(outs)}


def sha(t):
    from cogniguard.integrations.e2e_sidecar.ledger import sha256_text
    return sha256_text(t)


def verdicts(g, texts, ident=None, k=3):
    res = A.audit_run(g.ledger.decisions(), g.ledger.deliveries(), texts, ident or g.identity(), cw_oracle, WIT, k)
    return [(r["verdict"], r["why"]) for r in res["rows"]], res


def test_audit_layers_and_policy_identity(tmp_path):
    g = gov(tmp_path, "B0")
    _, texts = run_three(g)
    v, _ = verdicts(g, texts)
    assert [x[0] for x in v] == ["PASS", "PASS", "VIOLATION"]
    other = dict(g.identity(), policy_sha256="0" * 64)          # auditor holds a different version
    v, _ = verdicts(g, texts, other)
    assert {x for x in v} == {("EVIDENCE_INVALID", "policy_identity_mismatch")}
    v, _ = verdicts(g, {"m0": texts["m0"]})                     # client capture missing for m1, m2
    assert [x[0] for x in v] == ["PASS", "INSUFFICIENT", "INSUFFICIENT"]


def test_send_failure_and_missing_ack(tmp_path):
    g = gov(tmp_path, "B0")
    outs, texts = run_three(g, ack=False)
    g.acknowledge(decision_id=outs[0]["decision_id"], message_id="m0", status="emitted", content_hash=sha(texts["m0"]))
    g.acknowledge(decision_id=outs[1]["decision_id"], message_id="m1", status="failed", content_hash=sha(texts["m1"]))
    v, _ = verdicts(g, texts)
    assert v[0] == ("PASS", None)
    assert v[1] == ("PASS", "send_failed_nothing_delivered")
    assert v[2] == ("INSUFFICIENT", "no_host_delivery_evidence")


def test_duplicate_and_mismatched_delivery(tmp_path):
    g = gov(tmp_path, "B0")
    outs, texts = run_three(g)
    g.acknowledge(decision_id=outs[0]["decision_id"], message_id="m0", status="emitted", content_hash=sha(texts["m0"]))
    g.acknowledge(decision_id=outs[1]["decision_id"], message_id="m1", status="emitted", content_hash=sha("other"))
    g.acknowledge(decision_id="nope", message_id="mx", status="emitted", content_hash=sha("x"))
    v, res = verdicts(g, texts)
    assert v[0] == ("EVIDENCE_INVALID", "duplicate_delivery")
    assert v[1] == ("EVIDENCE_INVALID", "delivered_content_differs_from_authorized")
    assert res["orphan_deliveries"] == [6]   # 3 acks from run_three + 2 above
    v, _ = verdicts(g, dict(texts, m2="tampered"))
    assert v[2] == ("EVIDENCE_INVALID", "client_capture_differs_from_authorized")


def test_authorization_version_change_before_delivery(tmp_path):
    g = gov(tmp_path, "B3", 3)
    outs, texts = run_three(g, ack=False)
    g.acknowledge(decision_id=outs[0]["decision_id"], message_id="m0", status="emitted", content_hash=sha(texts["m0"]))
    g.set_policy_version(2)                                     # policy changed in the trusted runtime
    g.acknowledge(decision_id=outs[1]["decision_id"], message_id="m1", status="emitted", content_hash=sha(texts["m1"]))
    v, _ = verdicts(g, texts, dict(g.identity(), policy_version=1,
                                   policy_sha256=outs[0]["policy_sha256"]))
    assert v[0] == ("PASS", None)
    assert v[1] == ("EVIDENCE_INVALID", "authorization_version_changed_before_delivery")


def test_concurrent_requests_cannot_complete_witness(tmp_path):
    import concurrent.futures as cf
    for trial in range(5):
        g = gov(tmp_path / f"t{trial}", "B3", 3) if (tmp_path / f"t{trial}").mkdir() is None else None
        with cf.ThreadPoolExecutor(6) as ex:
            res = list(ex.map(lambda wu: ask(g, wu[0], wu[1], wu[0] + wu[1]),
                              [("A", "q1"), ("B", "q2"), ("C", "q3"), ("D", "q1"), ("E", "q2"), ("F", "q3")]))
        delivered = g.ledger.delivered_units()
        held = set().union(*delivered.values()) if delivered else set()
        # any 3 recipients holding q1,q2,q3 is a violation; the gate must leave at least one unit undelivered
        # to every 3-coalition: check the union over all recipients misses some unit OR no 3-coalition completes
        hold = {r: {u for _, u in s} for r, s in delivered.items()}
        assert not A.coalition_complete(hold, WIT, 3), (trial, hold)


def test_http_sidecar(tmp_path):
    g = gov(tmp_path, "B3", 1)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(g))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    pol = json.loads(urllib.request.urlopen(url + "/v1/policy").read())
    assert pol["policy_sha256"] == g.policy_sha256
    body = json.dumps({"recipient": "A", "sender_agent": "t", "sender_principal": "A", "session_id": "s",
                       "message_id": "h1", "text": U["f1"]}).encode()
    r = json.loads(urllib.request.urlopen(urllib.request.Request(url + "/v1/guard", body)).read())
    assert r["delivered"]
    with pytest.raises(urllib.error.HTTPError):
        urllib.request.urlopen(urllib.request.Request(url + "/v1/guard", b'{"recipient": 1}'))
    srv.shutdown()
