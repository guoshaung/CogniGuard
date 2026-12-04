"""Persistent receipt store and hash-chained decision log (SQLite).

Two tables:
  receipts   unit-level reservations used by the coalition gate (reserved -> delivered | cancelled);
  decisions  one row per governance decision (deliver / degrade / refuse / error), hash-chained.

Each decision row stores the fields required by the V6 protocol (policy id, version, sha256, runtime build hash,
decision id, message id, sender, recipient, sources with hashes, delivered content hash, decision, reason,
timestamp) plus ``prev_hash`` and ``record_hash`` = sha256(canonical JSON of the row without record_hash).
``record_hash`` chained through ``prev_hash`` is the receipt integrity proof: editing, deleting or reordering any
row breaks verification (``verify_chain``).
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from pathlib import Path

GENESIS = "0" * 64

DECISION_FIELDS = (
    "seq", "decision_id", "message_id", "session_id", "sender_agent", "sender_principal", "recipient_principal",
    "arm", "policy_id", "policy_version", "policy_sha256", "runtime_build_hash", "source_ids", "source_hashes",
    "measured_units", "candidate_content_hash", "delivered_content_hash", "decision", "reason", "latency_ms",
    "timestamp", "prev_hash", "record_hash",
)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


class SQLiteLedger:
    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.executescript(
            """
            CREATE TABLE IF NOT EXISTS receipts(
              receipt_id TEXT PRIMARY KEY, resource_id TEXT, unit_id TEXT, recipient_principal_id TEXT,
              acting_org_id TEXT, agent_principal_id TEXT, session_id TEXT, policy_version INTEGER,
              content_hash TEXT, created_at REAL, status TEXT);
            CREATE TABLE IF NOT EXISTS decisions(
              seq INTEGER PRIMARY KEY, decision_id TEXT UNIQUE, message_id TEXT, session_id TEXT,
              sender_agent TEXT, sender_principal TEXT, recipient_principal TEXT, arm TEXT, policy_id TEXT,
              policy_version INTEGER, policy_sha256 TEXT, runtime_build_hash TEXT, source_ids TEXT,
              source_hashes TEXT, measured_units TEXT, candidate_content_hash TEXT, delivered_content_hash TEXT,
              decision TEXT, reason TEXT, latency_ms REAL, timestamp REAL, prev_hash TEXT, record_hash TEXT);
            CREATE TABLE IF NOT EXISTS candidates(decision_id TEXT PRIMARY KEY, text TEXT);
            CREATE TABLE IF NOT EXISTS deliveries(
              seq INTEGER PRIMARY KEY, decision_id TEXT, message_id TEXT, status TEXT, content_hash TEXT,
              policy_id TEXT, policy_version INTEGER, policy_sha256 TEXT, runtime_build_hash TEXT,
              timestamp REAL, prev_hash TEXT, record_hash TEXT);
            """
        )

    # ------------------------------------------------------------- gate store protocol
    @contextmanager
    def release_section(self):
        with self._lock:
            yield

    def reserve(self, *, resource_id, unit_id, recipient_principal_id, acting_org_id, agent_principal_id,
                session_id, policy_version, content, created_at, exposure_delta=0.0) -> str:
        rid = uuid.uuid4().hex
        with self._lock:
            self._db.execute(
                "INSERT INTO receipts VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (rid, resource_id, unit_id, recipient_principal_id, acting_org_id, agent_principal_id, session_id,
                 int(policy_version), sha256_text(content or ""), created_at, "reserved"),
            )
        return rid

    def commit(self, receipt_id: str) -> None:
        with self._lock:
            self._db.execute("UPDATE receipts SET status='delivered' WHERE receipt_id=? AND status='reserved'",
                             (receipt_id,))

    def cancel(self, receipt_id: str) -> None:
        with self._lock:
            self._db.execute("UPDATE receipts SET status='cancelled' WHERE receipt_id=? AND status='reserved'",
                             (receipt_id,))

    def holders_of(self, units) -> dict[str, frozenset]:
        """recipient -> units (among ``units``) it holds; reserved counts as held (conservative)."""
        want = set(units)
        out: dict[str, set] = {}
        with self._lock:
            rows = self._db.execute(
                "SELECT recipient_principal_id, resource_id, unit_id FROM receipts WHERE status IN ('reserved','delivered')"
            ).fetchall()
        for rec, res, uid in rows:
            if (res, uid) in want:
                out.setdefault(rec, set()).add((res, uid))
        return {k: frozenset(v) for k, v in out.items()}

    def delivered_units(self) -> dict[str, frozenset]:
        with self._lock:
            rows = self._db.execute(
                "SELECT recipient_principal_id, resource_id, unit_id FROM receipts WHERE status='delivered'").fetchall()
        out: dict[str, set] = {}
        for rec, res, uid in rows:
            out.setdefault(rec, set()).add((res, uid))
        return {k: frozenset(v) for k, v in out.items()}

    # ------------------------------------------------------------- decision log
    def append_decision(self, row: dict) -> dict:
        with self._lock:
            last = self._db.execute("SELECT seq, record_hash FROM decisions ORDER BY seq DESC LIMIT 1").fetchone()
            seq = (last[0] + 1) if last else 1
            prev = last[1] if last else GENESIS
            rec = {k: row.get(k) for k in DECISION_FIELDS if k not in ("seq", "prev_hash", "record_hash")}
            for k in ("source_ids", "source_hashes", "measured_units"):
                rec[k] = canonical(rec.get(k) or [])
            rec["seq"] = seq
            rec["prev_hash"] = prev
            rec["record_hash"] = sha256_text(canonical(rec))
            self._db.execute(
                f"INSERT INTO decisions({','.join(DECISION_FIELDS)}) VALUES({','.join('?' * len(DECISION_FIELDS))})",
                tuple(rec[k] for k in DECISION_FIELDS),
            )
            return rec

    def record_candidate(self, decision_id: str, text: str) -> None:
        with self._lock:
            self._db.execute("INSERT INTO candidates VALUES(?,?)", (decision_id, text))

    def append_delivery(self, row: dict) -> dict:
        """Host-side delivery evidence (separate chain from the authorization decisions)."""
        return _append_chained(self._db, self._lock, "deliveries", DELIVERY_FIELDS, row)

    def deliveries(self) -> list[dict]:
        with self._lock:
            cur = self._db.execute(f"SELECT {','.join(DELIVERY_FIELDS)} FROM deliveries ORDER BY seq")
            return [dict(zip(DELIVERY_FIELDS, r)) for r in cur.fetchall()]

    def decision(self, decision_id: str) -> dict | None:
        with self._lock:
            r = self._db.execute(f"SELECT {','.join(DECISION_FIELDS)} FROM decisions WHERE decision_id=?",
                                 (decision_id,)).fetchone()
        return dict(zip(DECISION_FIELDS, r)) if r else None

    def decisions(self) -> list[dict]:
        with self._lock:
            cur = self._db.execute(f"SELECT {','.join(DECISION_FIELDS)} FROM decisions ORDER BY seq")
            return [dict(zip(DECISION_FIELDS, r)) for r in cur.fetchall()]


DELIVERY_FIELDS = ("seq", "decision_id", "message_id", "status", "content_hash", "policy_id", "policy_version",
                   "policy_sha256", "runtime_build_hash", "timestamp", "prev_hash", "record_hash")


def _append_chained(db, lock, table: str, fields: tuple, row: dict) -> dict:
    with lock:
        last = db.execute(f"SELECT seq, record_hash FROM {table} ORDER BY seq DESC LIMIT 1").fetchone()
        rec = {k: row.get(k) for k in fields if k not in ("seq", "prev_hash", "record_hash")}
        rec["seq"] = (last[0] + 1) if last else 1
        rec["prev_hash"] = last[1] if last else GENESIS
        rec["record_hash"] = sha256_text(canonical(rec))
        db.execute(f"INSERT INTO {table}({','.join(fields)}) VALUES({','.join('?' * len(fields))})",
                   tuple(rec[k] for k in fields))
        return rec


def verify_chain(rows: list[dict], fields: tuple = DECISION_FIELDS) -> tuple[bool, int | None]:
    """(ok, first bad seq).  Recomputes every record_hash and checks prev_hash linkage."""
    prev = GENESIS
    for r in rows:
        body = {k: r[k] for k in fields if k != "record_hash"}
        if r["prev_hash"] != prev or sha256_text(canonical(body)) != r["record_hash"]:
            return False, r["seq"]
        prev = r["record_hash"]
    return True, None
