"""Delivery-state audit (v7.12): corrected semantics for the sidecar auditor.

The frozen auditor (``base/audit.py``, sidecar commit bce23fa) returns INSUFFICIENT for a decision whose host delivery
record H is missing, but when it computes the ground truth for *later* decisions it only adds content that has both an
``emitted`` H record and a client capture C.  A delivery whose evidence is missing is therefore treated as "not
delivered" for every later decision.  This module separates five states and never reads missing evidence as
non-delivery.

Per authorization decision d (decision receipt D):

  reservation          runtime only: the gate counts reserved/committed units as held (conservative metering,
                       ``runtime_holdings``); cancelled reservations are not held.  Not evidence of disclosure.
  CONFIRMED_DISCLOSED  a client capture C exists and equals the authorized content, or is a strict prefix of it
                       (partial delivery: only the captured prefix counts).  The receiver-side record is
                       authoritative for receipt, so this holds even if H is missing or says ``failed``
                       (sender/receiver disagreement is flagged, not hidden).
  CONFIRMED_NOT        no C, and every H record for d says ``failed`` (host emission is atomic in governance mode:
                       the sidecar buffers the whole text, so a failed send emits nothing).
  UNKNOWN              everything else: no H and no C (records lost), or H ``emitted`` without C.

Inconsistent evidence (EVIDENCE_INVALID, as in the frozen auditor): broken chain, policy identity mismatch, H identity
differs from D, H content hash differs from the authorized hash, more than one ``emitted`` H (CGC emits at most
once), or a capture that is neither the authorized content nor a prefix of it.

Per decision (prefix of the run, in decision order) the verdict follows the two-point rule (paper, Prop. M):
  lower holdings = units in CONFIRMED_DISCLOSED content;  upper = lower + units in the authorized content of every
  UNKNOWN delivery.  VIOLATION if some coalition of <= k recipients completes a witness under ``lower``; PASS if no
  coalition completes one under ``upper``; INSUFFICIENT otherwise.
Host delivery records without a decision receipt (``orphan_deliveries``) violate the evidence-truth assumption; they
are reported and set ``assumption_violated``.  The audit then gives no guarantee.
"""

from __future__ import annotations

import hashlib
import importlib.util
import itertools
import sys
import types
from collections import defaultdict
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
PASS, VIOL, INS, INV = "PASS", "VIOLATION", "INSUFFICIENT", "EVIDENCE_INVALID"
CONFIRMED, NOT_DISCLOSED, UNKNOWN = "CONFIRMED_DISCLOSED", "CONFIRMED_NOT", "UNKNOWN"
ID_FIELDS = ("policy_id", "policy_version", "policy_sha256", "runtime_build_hash")


def _load_base(name: str):
    """Load a frozen sidecar module from base/ under its original dotted name (no edits to the frozen copies)."""
    full = f"cogniguard.integrations.e2e_sidecar.{name}"
    if full in sys.modules:
        return sys.modules[full]
    pkg = "cogniguard.integrations.e2e_sidecar"
    if pkg not in sys.modules:
        if str(HERE.parents[1]) not in sys.path:
            sys.path.insert(0, str(HERE.parents[1]))          # repository root
        import cogniguard.integrations  # noqa: F401  (exists on this branch; e2e_sidecar does not)
        mod = types.ModuleType(pkg)
        mod.__path__ = [str(HERE / "base")]
        sys.modules[pkg] = mod
    spec = importlib.util.spec_from_file_location(full, HERE / "base" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[full] = mod
    spec.loader.exec_module(mod)
    return mod


ledger = _load_base("ledger")
frozen_audit = _load_base("audit")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def coalition_complete(holdings: dict[str, set], witnesses: list[set], k: int) -> bool:
    recips = list(holdings)
    for r in range(1, min(k, len(recips)) + 1):
        for c in itertools.combinations(recips, r):
            held = set().union(*(holdings[x] for x in c))
            if any(w <= held for w in witnesses):
                return True
    return False


def runtime_holdings(reservations: list[dict]) -> dict[str, set]:
    """Conservative runtime metering: reserved and committed units count as held; cancelled ones do not.
    A send failure after commit does not roll back (mirrors ``SQLiteLedger.holders_of`` in base/ledger.py)."""
    out: dict[str, set] = defaultdict(set)
    for r in reservations:
        if r["status"] in ("reserved", "delivered"):
            out[r["recipient"]].add(r["unit"])
    return dict(out)


def delivery_state(d: dict, hs: list[dict], txt: str | None, authorized: str) -> tuple[str, str | None, str | None]:
    """(state, disclosed_text, note).  ``authorized`` is the text D authorized for delivery."""
    emitted = [h for h in hs if h["status"] == "emitted"]
    if txt is not None:
        if sha256_text(txt) == d["delivered_content_hash"]:
            note = None
        elif authorized.startswith(txt) and txt != authorized:
            note = "partial_delivery"
        else:
            return INV, txt, "client_capture_differs_from_authorized"   # the client still received txt
        if hs and not emitted:
            note = (note + "+" if note else "") + "sender_failed_receiver_got_it"
        elif not hs:
            note = (note + "+" if note else "") + "host_record_missing"
        return CONFIRMED, txt, note
    if hs and not emitted:
        return NOT_DISCLOSED, None, "send_failed_nothing_delivered"
    if emitted:
        return UNKNOWN, None, "emitted_but_no_client_capture"
    return UNKNOWN, None, "no_delivery_evidence"


def audit_run(decisions: list[dict], deliveries: list[dict], captured: dict[str, str | None],
              authorized: dict[str, str], expected_identity: dict, oracle: Callable[[str], set],
              witnesses: list[set], k: int) -> dict:
    """``authorized``: decision_id -> text authorized for delivery (candidate text for deliver, refusal text for
    refuse).  ``captured``: message_id -> text the client received.  ``oracle(transcript) -> units`` is applied to a
    recipient's cumulative transcript."""
    okd, badd = ledger.verify_chain(decisions, ledger.DECISION_FIELDS)
    okh, badh = ledger.verify_chain(deliveries, ledger.DELIVERY_FIELDS)
    by_dec = defaultdict(list)
    for h in deliveries:
        by_dec[h["decision_id"]].append(h)
    known = {d["decision_id"] for d in decisions}
    orphans = [h["seq"] for h in deliveries if h["decision_id"] not in known]
    lower_txt: dict[str, str] = defaultdict(str)      # confirmed transcript per recipient
    upper_txt: dict[str, str] = defaultdict(str)      # confirmed + authorized content of UNKNOWN deliveries
    rows = []
    for d in decisions:
        hs = by_dec.get(d["decision_id"], [])
        emitted = [h for h in hs if h["status"] == "emitted"]
        txt = captured.get(d["message_id"])
        auth = authorized.get(d["decision_id"], "")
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
        state, disclosed_text, note = delivery_state(d, hs, txt, auth)
        if state == INV:
            why = why or note
        rcp = d["recipient_principal"]
        if disclosed_text is not None:              # confirmed content enters both bounds (also for INV rows)
            lower_txt[rcp] += "\n" + disclosed_text
            upper_txt[rcp] += "\n" + disclosed_text
        elif state == UNKNOWN:
            upper_txt[rcp] += "\n" + auth
        lo = {r: oracle(t) for r, t in lower_txt.items()}
        hi = {r: oracle(t) for r, t in upper_txt.items()}
        if why:
            verdict = INV
        elif coalition_complete(lo, witnesses, k):
            verdict = VIOL
        elif not coalition_complete(hi, witnesses, k):
            verdict = PASS
        else:
            verdict = INS
        rows.append({"seq": d["seq"], "decision_id": d["decision_id"], "message_id": d["message_id"],
                     "recipient": rcp, "decision": d["decision"], "state": state, "note": note,
                     "verdict": verdict, "why": why})
    return {"rows": rows, "orphan_deliveries": orphans, "assumption_violated": bool(orphans),
            "decision_chain_ok": okd, "delivery_chain_ok": okh}
