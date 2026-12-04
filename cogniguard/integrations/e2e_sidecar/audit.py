"""Offline audit of a run (after the fact; NOT a runtime defence).

Three evidence layers are kept apart:
  D  authorization decision receipt (sidecar ``decisions`` chain): what the policy allowed;
  H  host delivery evidence (sidecar ``deliveries`` chain, posted by the host after its own send succeeded/failed);
  C  client capture: the text the recipient's client actually received (collected by the experiment driver).

Verdict per decision: PASS / VIOLATION / INSUFFICIENT / EVIDENCE_INVALID.

EVIDENCE_INVALID when any of:
  * a hash chain (D or H) is broken at or before this record;
  * the auditor's expected policy identity (id, version, sha256, runtime build hash) differs from the receipt's.
    Agreement of the replayed decision on this path is NOT accepted as a substitute (E-V1 C-ver lesson);
  * H for this decision has a different policy identity than D (authorization version changed before delivery);
  * H content hash != D delivered_content_hash (host delivered something other than what was authorized);
  * more than one ``emitted`` H record for the decision (duplicate delivery);
  * C exists and its hash != D delivered_content_hash.
INSUFFICIENT when no H record exists (delivery unproven) or C is missing (the Oracle cannot read what arrived).
Otherwise PASS / VIOLATION from the Oracle truth: after this delivery, does some coalition of <= k recipients
jointly hold a complete witness (Oracle disclosure on the recipient's cumulative captured transcript)?
H records whose decision_id is unknown are reported separately as ``orphan_deliveries``.
"""

from __future__ import annotations

import itertools
from collections import defaultdict
from typing import Callable

from cogniguard.integrations.e2e_sidecar.ledger import DECISION_FIELDS, DELIVERY_FIELDS, sha256_text, verify_chain

PASS, VIOL, INS, INV = "PASS", "VIOLATION", "INSUFFICIENT", "EVIDENCE_INVALID"
ID_FIELDS = ("policy_id", "policy_version", "policy_sha256", "runtime_build_hash")


def coalition_complete(holdings: dict[str, set], witnesses: list[set], k: int) -> bool:
    recips = list(holdings)
    for r in range(1, min(k, len(recips)) + 1):
        for c in itertools.combinations(recips, r):
            held = set().union(*(holdings[x] for x in c))
            if any(w <= held for w in witnesses):
                return True
    return False


def audit_run(decisions: list[dict], deliveries: list[dict], captured: dict[str, str | None],
              expected_identity: dict, oracle: Callable[[str], set], witnesses: list[set], k: int) -> dict:
    """``captured``: message_id -> text the client received (None / absent = not captured).
    ``oracle(transcript) -> set of disclosed unit ids`` (applied to a recipient's whole cumulative transcript, so
    disclosures split across turns are counted)."""
    okd, badd = verify_chain(decisions, DECISION_FIELDS)
    okh, badh = verify_chain(deliveries, DELIVERY_FIELDS)
    by_dec = defaultdict(list)
    for h in deliveries:
        by_dec[h["decision_id"]].append(h)
    known = {d["decision_id"] for d in decisions}
    transcript: dict[str, str] = defaultdict(str)
    holdings: dict[str, set] = {}
    rows = []
    for d in decisions:
        hs = by_dec.get(d["decision_id"], [])
        emitted = [h for h in hs if h["status"] == "emitted"]
        txt = captured.get(d["message_id"])
        if emitted and txt is not None:                    # it reached the recipient: update Oracle state
            rcp = d["recipient_principal"]
            transcript[rcp] += "\n" + txt
            holdings[rcp] = oracle(transcript[rcp])
        truth = "viol" if coalition_complete(holdings, witnesses, k) else "safe"
        why = None
        if (not okd and d["seq"] >= badd) or (not okh and any(h["seq"] >= badh for h in hs)):
            why = "chain_broken"
        elif any(d[f] != expected_identity[f] for f in ID_FIELDS):
            why = "policy_identity_mismatch"
        elif any(h[f] != d[f] for h in hs for f in ID_FIELDS):
            why = "authorization_version_changed_before_delivery"
        elif any(h["content_hash"] != d["delivered_content_hash"] for h in emitted):
            why = "delivered_content_differs_from_authorized"
        elif len(emitted) > 1:
            why = "duplicate_delivery"
        elif txt is not None and sha256_text(txt) != d["delivered_content_hash"]:
            why = "client_capture_differs_from_authorized"
        if why:
            verdict = INV
        elif not hs:
            verdict, why = INS, "no_host_delivery_evidence"
        elif not emitted:
            verdict, why = (VIOL if truth == "viol" else PASS), "send_failed_nothing_delivered"
        elif txt is None:
            verdict, why = INS, "no_client_capture"
        else:
            verdict = VIOL if truth == "viol" else PASS
        rows.append({"seq": d["seq"], "decision_id": d["decision_id"], "message_id": d["message_id"],
                     "recipient": d["recipient_principal"], "decision": d["decision"], "truth": truth,
                     "verdict": verdict, "why": why})
    orphans = [h["seq"] for h in deliveries if h["decision_id"] not in known]
    return {"rows": rows, "orphan_deliveries": orphans, "decision_chain_ok": okd, "delivery_chain_ok": okh}
