"""G6/G7: persistent hash-chained decision audit and independent receipt audit (MySQL; skipped if unreachable)."""

from __future__ import annotations

import os
import random
import uuid

import pytest

pymysql = pytest.importorskip("pymysql")

from cogniguard.governance.targets import ProtectedTarget, TargetRegistry  # noqa: E402
from cogniguard.runtime.audit_reader import (  # noqa: E402
    MySQLAuditLog,
    audit_receipts,
    cross_check,
    delivered_receipts,
)
from cogniguard.runtime.disclosure_policy import BeliefLedger, DisclosurePolicy  # noqa: E402
from cogniguard.runtime.disclosure_store import DisclosureStore  # noqa: E402
from cogniguard.runtime.release_gate import ReleaseGate, ReleaseRequest  # noqa: E402
from cogniguard.tests.test_release_with_policy import StubModel  # noqa: E402


def _settings():
    return {"host": os.environ.get("COGNIGUARD_MYSQL_HOST", "127.0.0.1"),
            "port": int(os.environ.get("COGNIGUARD_MYSQL_PORT", "3306")),
            "user": os.environ.get("COGNIGUARD_MYSQL_USER", "root"),
            "password": os.environ.get("COGNIGUARD_MYSQL_PASSWORD", "")}


@pytest.fixture
def db():
    try:
        pymysql.connect(**_settings(), connect_timeout=3).close()
    except (pymysql.Error, OSError) as exc:
        pytest.skip(f"MySQL is not reachable: {exc}")
    name = "cg_audit_" + uuid.uuid4().hex[:10]
    yield name
    admin = pymysql.connect(**_settings(), autocommit=True)
    with admin.cursor() as c:
        c.execute(f"DROP DATABASE IF EXISTS `{name}`")
    admin.close()


def _deliver(store, recipient, unit):
    r = store.reserve(resource_id="doc", unit_id=unit, recipient_principal_id=recipient, acting_org_id="org",
                      agent_principal_id="agent", session_id="s", policy_version=1, content=unit, created_at=1.0)
    store.commit(r)


def test_hash_chain_verifies_and_detects_tampering(db) -> None:
    log = MySQLAuditLog(**_settings(), database=db)
    for i in range(3):
        log.append({"decision": i})
    assert log.verify()
    conn = pymysql.connect(**_settings(), database=db, autocommit=True)
    with conn.cursor() as c:
        c.execute("UPDATE decision_audit SET payload_json = '{\"decision\": 99}' WHERE seq = 2")
    conn.close()
    assert not log.verify()


def test_receipt_audit_finds_coalitions_above_k(db) -> None:
    store = DisclosureStore(**_settings(), database=db)
    try:
        _deliver(store, "alice", "u")
        _deliver(store, "carol", "v")
        target = ProtectedTarget("t", "owner", "org", (frozenset({("doc", "u"), ("doc", "v")}),))
        rows = delivered_receipts(store)
        assert audit_receipts(rows, [target], k=1)["violations"] == []
        assert audit_receipts(rows, [target], k=2)["violations"] == [{"target": "t", "coalition": ["alice", "carol"]}]
    finally:
        store.close()


def test_policy_releases_are_audited_and_match_receipts(db) -> None:
    store = DisclosureStore(**_settings(), database=db)
    try:
        log = MySQLAuditLog(**_settings(), database=db)
        target = ProtectedTarget("t", "owner", "org", (frozenset({("doc", "u"), ("doc", "v")}),))
        gate = ReleaseGate(store, target_registry=TargetRegistry([target]), coalition_k=1)
        gate.audit_log = log
        for task in ("safe", "secret"):
            gate.release_with_policy(ReleaseRequest("alice", "org", "agent", "s", "task", (), now=1.0),
                                     DisclosurePolicy(StubModel(), "IMMEDIATE"), BeliefLedger(), "alice", task, 0,
                                     random.Random(0), prior={0: 0.5, 1: 0.5}, held0=frozenset(),
                                     unit_ref=lambda u: ("doc", u))
        assert log.verify() and len(log.records()) == 2
        check = cross_check(log.records(), delivered_receipts(store))
        assert check["consistent"] and check["audited_receipts"] == 1
    finally:
        store.close()
