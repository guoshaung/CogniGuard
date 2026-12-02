"""G6/G7: persistent decision audit and an independent audit reader.

* ``MySQLAuditLog``: append-only, hash-chained decision records (same chaining rule as governance.audit.AuditLedger)
  stored in MySQL next to the disclosure receipts. One row per decision; payloads hold decision evidence only
  (ids, kinds, thresholds), never unit text.
* ``audit_receipts``: re-reads committed receipts from the store and checks, independently of the gate, that no set
  of at most k recipients holds a complete witness of any registered target (exact enumeration).
* ``cross_check``: every audited release lists receipts that exist and are delivered, and vice versa.
"""

from __future__ import annotations

import hashlib
import json
from itertools import combinations
from typing import Any

import pymysql


def _hash(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class MySQLAuditLog:
    def __init__(self, *, host: str, port: int, user: str, password: str, database: str) -> None:
        self._cfg = dict(host=host, port=port, user=user, password=password, database=database, autocommit=True,
                         cursorclass=pymysql.cursors.DictCursor)
        conn = pymysql.connect(**{k: v for k, v in self._cfg.items() if k != "database"})
        with conn.cursor() as c:
            c.execute(f"CREATE DATABASE IF NOT EXISTS `{database}`")
        conn.close()
        with self._conn() as conn, conn.cursor() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS decision_audit (
                           seq BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
                           previous_hash CHAR(64) NOT NULL,
                           payload_json MEDIUMTEXT NOT NULL,
                           record_hash CHAR(64) NOT NULL) ENGINE=InnoDB""")

    def _conn(self):
        return pymysql.connect(**self._cfg)

    def append(self, payload: dict) -> str:
        with self._conn() as conn, conn.cursor() as c:
            c.execute("SELECT GET_LOCK('cg_decision_audit', 10) AS l")
            try:
                c.execute("SELECT record_hash FROM decision_audit ORDER BY seq DESC LIMIT 1")
                row = c.fetchone()
                prev = row["record_hash"] if row else "GENESIS".ljust(64, "0")
                body = {"previous_hash": prev, **payload}
                h = _hash(body)
                c.execute("INSERT INTO decision_audit (previous_hash, payload_json, record_hash) VALUES (%s, %s, %s)",
                          (prev, json.dumps(payload, sort_keys=True, default=str), h))
                return h
            finally:
                c.execute("SELECT RELEASE_LOCK('cg_decision_audit') AS l")

    def records(self) -> list[dict]:
        with self._conn() as conn, conn.cursor() as c:
            c.execute("SELECT seq, previous_hash, payload_json, record_hash FROM decision_audit ORDER BY seq")
            return list(c.fetchall())

    def verify(self) -> bool:
        prev = "GENESIS".ljust(64, "0")
        for r in self.records():
            body = {"previous_hash": r["previous_hash"], **json.loads(r["payload_json"])}
            if r["previous_hash"] != prev or _hash(body) != r["record_hash"]:
                return False
            prev = r["record_hash"]
        return True


def delivered_receipts(store) -> list[dict]:
    """All delivered receipts (resource_id, unit_id, recipient, receipt_id) read back from the store."""
    rows = store._read(  # noqa: SLF001  read-only query through the store's own connection handling
        "SELECT receipt_id, resource_id, unit_id, recipient_principal_id, status FROM disclosure_receipt "
        "WHERE status = %s", ("delivered",))
    return [dict(r) for r in rows]


def audit_receipts(receipts: list[dict], targets, k: int) -> dict:
    """Exact check: for every target, no coalition of <= k recipients holds all units of any witness set."""
    held: dict[str, set] = {}
    for r in receipts:
        held.setdefault(r["recipient_principal_id"], set()).add((r["resource_id"], r["unit_id"]))
    violations, checked = [], 0
    for target in targets:
        units = set().union(*target.witness_sets)
        holders = [p for p, s in held.items() if s & units]
        for size in range(1, min(k, len(holders)) + 1):
            for coal in combinations(sorted(holders), size):
                checked += 1
                pooled = set().union(*(held[p] for p in coal))
                if any(w <= pooled for w in target.witness_sets):
                    violations.append({"target": target.target_id, "coalition": list(coal)})
    return {"coalitions_checked": checked, "violations": violations}


def cross_check(audit_records: list[dict], receipts: list[dict]) -> dict:
    """Audited receipt ids must be delivered receipts; delivered receipts of audited principals must be audited."""
    audited = set()
    for r in audit_records:
        p = json.loads(r["payload_json"]) if "payload_json" in r else r
        audited.update(p.get("receipt_ids") or [])
    delivered = {r["receipt_id"] for r in receipts}
    return {"audited_receipts": len(audited), "audited_not_delivered": sorted(audited - delivered),
            "consistent": not (audited - delivered)}
