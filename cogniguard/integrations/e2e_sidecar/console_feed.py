"""Read-only feed of REAL run evidence for the existing console data interface (/host-api/hosts/<id>).

Only ledgers produced by actual host runs are read (``<runs_dir>/**/ledger.sqlite`` with a sibling capture.json).
Nothing is synthesised: when no ledger exists, ``available`` is False and the console keeps showing "no receipts".
Unit plaintext and candidate text are never exported; only ids, hashes, decisions and counts.
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from pathlib import Path

from cogniguard.integrations.e2e_sidecar.ledger import DECISION_FIELDS, DELIVERY_FIELDS, verify_chain

EXPORT = ("seq", "decision_id", "message_id", "sender_agent", "recipient_principal", "arm", "policy_id",
          "policy_version", "policy_sha256", "runtime_build_hash", "measured_units", "delivered_content_hash",
          "decision", "reason", "latency_ms", "timestamp", "record_hash")


def feed(runs_dir: str | Path, host_id: str = "openmaic", latest: int = 50) -> dict:
    runs_dir = Path(runs_dir)
    ledgers = sorted(p for p in runs_dir.glob("**/ledger.sqlite") if (p.parent / "capture.json").exists())
    if not ledgers:
        return {"available": False, "host": host_id, "source": str(runs_dir)}
    decisions, deliveries, instances = [], [], []
    for p in ledgers:
        db = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        d = [dict(zip(DECISION_FIELDS, r)) for r in
             db.execute(f"SELECT {','.join(DECISION_FIELDS)} FROM decisions ORDER BY seq")]
        h = [dict(zip(DELIVERY_FIELDS, r)) for r in
             db.execute(f"SELECT {','.join(DELIVERY_FIELDS)} FROM deliveries ORDER BY seq")]
        db.close()
        rel = str(p.parent.relative_to(runs_dir))
        instances.append({"instance": rel, "decisions": len(d), "deliveries": len(h),
                          "decision_chain_ok": verify_chain(d, DECISION_FIELDS)[0],
                          "delivery_chain_ok": verify_chain(h, DELIVERY_FIELDS)[0]})
        decisions += [{**{k: r[k] for k in EXPORT}, "instance": rel} for r in d]
        deliveries += h
    decisions.sort(key=lambda r: r["timestamp"])
    return {
        "available": True, "host": host_id, "source": str(runs_dir), "adapterOnCallPath": True,
        "instances": len(instances), "chains_ok": all(i["decision_chain_ok"] and i["delivery_chain_ok"]
                                                      for i in instances),
        "decision_counts": {f"{a}:{d}": n for (a, d), n in Counter((r["arm"], r["decision"])
                                                                   for r in decisions).most_common()},
        "delivery_status_counts": dict(Counter(h["status"] for h in deliveries)),
        "latest_decisions": decisions[-latest:],
        "instance_index": instances,
    }


if __name__ == "__main__":
    import sys
    print(json.dumps(feed(sys.argv[1]), ensure_ascii=False, default=str)[:3000])
