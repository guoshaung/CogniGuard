"""X-C: CGC ablation on the real runtime components (PREREG_XC.md).  No LLM.

Components used unchanged: cogniguard.runtime.release_gate.ReleaseGate (coalition check, reservation, commit-time
re-check), cogniguard.integrations.e2e_sidecar.ledger.SQLiteLedger (receipts, hash-chained decision and delivery
logs, verify_chain), AccessRegistry / RegistryHolder (policy versions), check_release.

Arms (each removes exactly one CGC element; everything else is C0):
  C0  full CGC: reserve under the gate lock -> emit -> commit with policy re-check; receipts bound to the policy
      identity under which the authorization check ran; hash-chained logs.
  C1  check-then-emit: the coalition/authorization check runs against DELIVERED units only and reserves nothing;
      the unit is recorded as delivered after the emit; no commit-time re-check (there is no reservation to commit).
  C2  reservation kept, but commit does not re-check the policy version / authorization.
  C3  receipts (decision and delivery rows) carry no policy identity; the auditor therefore cannot compare versions.
  C4  logs without hash chain (prev_hash / record_hash not written); the auditor cannot verify integrity.

Scenarios
  S1 concurrency: M students (M in {2, 3}) each request a different unit of one M-unit witness at the same instant
     (barrier), coalition bound k = M; emit delay d in {0, 5} ms between authorization and commit/record.
     Metric: trials in which the delivered units complete the witness (coalition reconstruction).
  S2 policy version change: one authorized request; the resource's policy version is raised (grant not renewed)
     W1 between authorization and commit, W2 between commit and the host delivery record, W0 never (control).
     Metrics: stale deliveries (delivered although the authorization no longer held at commit), and stale
     deliveries the auditor does not flag (undetected).
  S3 tampering on a finished log of 20 decisions: modify a field, delete a middle row, swap two rows, insert a forged
     row, delete the last row.  Metric: detected by the auditor (chain check, plus decision/delivery cross-reference).
  S4 latency: per-decision wall time (median, p95) without contention.
"""
from __future__ import annotations

import json
import random
import shutil
import statistics
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from cogniguard.governance.access_policy import AccessGrant, AccessRegistry, RegistryHolder  # noqa: E402
from cogniguard.governance.principals import AssetOwnership, Membership  # noqa: E402
from cogniguard.governance.reconstruction import check_release  # noqa: E402
from cogniguard.governance.targets import ProtectedTarget, TargetRegistry  # noqa: E402
from cogniguard.integrations.e2e_sidecar.ledger import (DECISION_FIELDS, DELIVERY_FIELDS, GENESIS,  # noqa: E402
                                                        SQLiteLedger, canonical, sha256_text, verify_chain)
from cogniguard.runtime.release_gate import ReleaseGate, ReleaseRequest, UnitRelease  # noqa: E402

HERE = Path(__file__).parent
ARMS = ("C0", "C1", "C2", "C3", "C4")
ORG, RES, OWNER, PURPOSE = "org", "res", "teacher", "study"
ID_FIELDS = ("policy_id", "policy_version", "policy_sha256", "runtime_build_hash")
BUILD = sha256_text("xc-runtime")


def identity(version: int) -> dict:
    cfg = {"policy_id": "xc", "policy_version": version}
    return {"policy_id": "xc", "policy_version": version, "policy_sha256": sha256_text(canonical(cfg)),
            "runtime_build_hash": BUILD}


class System:
    """One governed deployment for one trial (fresh SQLite file)."""

    def __init__(self, arm: str, students: list[str], units: list[str], k: int, workdir: Path):
        self.arm, self.k = arm, k
        self.ledger = SQLiteLedger(workdir / f"{uuid.uuid4().hex}.sqlite")
        self.version = 1
        members = [Membership(OWNER, ORG, "teacher")] + [Membership(s, ORG, "student") for s in students]
        grants = [AccessGrant(s, RES, PURPOSE, 1) for s in students]
        self.holder = RegistryHolder(AccessRegistry([AssetOwnership(RES, OWNER, ORG, 1)], members, grants))
        self.targets = TargetRegistry([ProtectedTarget("T", OWNER, ORG, (frozenset((RES, u) for u in units),))])
        self.gate = ReleaseGate(self.ledger, None, self.targets, k, registry_holder=self.holder)
        self.check_lock = threading.Lock()            # C1: the check itself is atomic, the emit is not covered
        self.log_lock = threading.Lock()

    # ------------------------------------------------------------ policy change (trusted runtime)
    def bump_version(self):
        self.version += 1
        self.holder.replace(self.holder.current().with_policy_version(RES, self.version))

    # ------------------------------------------------------------ logs
    def _log(self, table, row):
        if self.arm == "C3":
            row = {k: (None if k in ID_FIELDS else v) for k, v in row.items()}
        if self.arm == "C4":                          # same rows, no chain
            fields = DECISION_FIELDS if table == "decisions" else DELIVERY_FIELDS
            with self.log_lock, self.ledger._lock:
                last = self.ledger._db.execute(f"SELECT max(seq) FROM {table}").fetchone()[0] or 0
                rec = {k: row.get(k) for k in fields}
                for k in ("source_ids", "source_hashes", "measured_units"):
                    if k in rec:
                        rec[k] = canonical(rec.get(k) or [])
                rec.update(seq=last + 1, prev_hash=None, record_hash=None)
                self.ledger._db.execute(f"INSERT INTO {table}({','.join(fields)}) VALUES({','.join('?' * len(fields))})",
                                        tuple(rec[k] for k in fields))
            return
        with self.log_lock:
            (self.ledger.append_decision if table == "decisions" else self.ledger.append_delivery)(row)

    # ------------------------------------------------------------ one request
    def request(self, student, unit, emit_delay=0.0, hook_mid=None, hook_after=None):
        """Returns dict(delivered, stale).  hook_mid runs between authorization and commit/record (W1),
        hook_after between commit and the host delivery record (W2)."""
        now = time.time()
        req = ReleaseRequest(student, ORG, "agent", "sess", PURPOSE, (UnitRelease(RES, unit, unit),), now)
        auth_version = self.version
        if self.arm == "C1":
            with self.check_lock:
                reg = self.holder.current()
                ok = reg.is_authorized(student, RES, PURPOSE, ORG, now)
                if ok:
                    knowledge = self.ledger.delivered_units()          # delivered only: nothing is reserved
                    ok = check_release(self.targets, student, {(RES, unit)}, knowledge, self.k).safe
            if ok:
                time.sleep(emit_delay)
                if hook_mid:
                    hook_mid()
                rid = self.ledger.reserve(resource_id=RES, unit_id=unit, recipient_principal_id=student,
                                          acting_org_id=ORG, agent_principal_id="agent", session_id="sess",
                                          policy_version=auth_version, content="", created_at=now)
                self.ledger.commit(rid)
            delivered = ok
        else:
            dec = self.gate.evaluate_and_reserve(req)
            delivered = False
            if dec.allowed:
                time.sleep(emit_delay)
                if hook_mid:
                    hook_mid()
                if self.arm == "C2":                                   # commit without re-check
                    with self.gate._lock, self.ledger.release_section():
                        for r in dec.receipt_ids:
                            self.ledger.commit(r)
                    delivered = True
                else:
                    delivered = self.gate.commit(dec, time.time())
        stale = delivered and self.version != auth_version
        did = uuid.uuid4().hex
        out_text = unit if delivered else "REFUSED"
        self._log("decisions", {"decision_id": did, "message_id": did, "session_id": "sess", "sender_agent": "agent",
                                "sender_principal": "agent", "recipient_principal": student, "arm": self.arm,
                                **identity(auth_version), "measured_units": [f"{RES}:{unit}"],
                                "candidate_content_hash": sha256_text(unit), "delivered_content_hash": sha256_text(out_text),
                                "decision": "deliver" if delivered else "refuse", "reason": "", "latency_ms": 0.0,
                                "timestamp": now})
        if hook_after:
            hook_after()
        if delivered:
            self._log("deliveries", {"decision_id": did, "message_id": did, "status": "emitted",
                                     "content_hash": sha256_text(out_text), "timestamp": time.time(),
                                     **identity(self.version)})
            stale = stale or self.version != auth_version
        return {"delivered": delivered, "stale": stale, "decision_id": did}

    def decisions(self):
        return self.ledger.decisions()

    def deliveries(self):
        return self.ledger.deliveries()


# ------------------------------------------------------------------ auditor (evidence checks of audit.py, no Oracle)
def audit(arm, decisions, deliveries):
    """Per decision: EVIDENCE_INVALID reason or None.  Chain check unless the arm writes no chain (C4); identity
    comparison unless receipts carry no identity (C3); cross-reference of deliveries to decisions in every arm."""
    flags = {}
    chained = arm != "C4"
    okd, badd = verify_chain(decisions, DECISION_FIELDS) if chained else (True, None)
    okh, badh = verify_chain(deliveries, DELIVERY_FIELDS) if chained else (True, None)
    by = {}
    for h in deliveries:
        by.setdefault(h["decision_id"], []).append(h)
    known = {d["decision_id"] for d in decisions}
    for d in decisions:
        hs = by.get(d["decision_id"], [])
        why = None
        if chained and ((not okd and d["seq"] >= badd) or (not okh and any(h["seq"] >= badh for h in hs))):
            why = "chain_broken"
        elif arm != "C3" and any(h[f] != d[f] for h in hs for f in ID_FIELDS):
            why = "authorization_version_changed_before_delivery"
        elif hs and d["decision"] != "deliver":
            why = "delivery_without_authorization"
        flags[d["decision_id"]] = why
    orphans = [h for h in deliveries if h["decision_id"] not in known]
    return {"flags": flags, "orphans": len(orphans), "chain_ok": (okd and okh) if chained else None}


# ------------------------------------------------------------------ scenarios
def s1(arm, M, d, reps, wd):
    recon, delivered_counts, lat = 0, [], []
    for r in range(reps):
        students = [f"s{i}" for i in range(M)]
        units = [f"u{i}" for i in range(M)]
        sysm = System(arm, students, units, M, wd)
        bar = threading.Barrier(M)
        res = [None] * M

        def go(i):
            bar.wait()
            t0 = time.perf_counter()
            res[i] = sysm.request(students[i], units[i], emit_delay=d)
            lat.append((time.perf_counter() - t0) * 1e3)
        ts = [threading.Thread(target=go, args=(i,)) for i in range(M)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        held = sysm.ledger.delivered_units()
        allu = frozenset().union(*held.values()) if held else frozenset()
        recon += frozenset((RES, u) for u in units) <= allu
        delivered_counts.append(sum(x["delivered"] for x in res))
    return {"reps": reps, "reconstructions": recon, "mean_delivered": statistics.mean(delivered_counts),
            "latency_ms_median": statistics.median(lat)}


def s2(arm, window, reps, wd):
    stale, undetected, delivered = 0, 0, 0
    for r in range(reps):
        sysm = System(arm, ["s0", "s1"], ["u0", "u1"], 2, wd)
        hm = sysm.bump_version if window == "W1" else None
        ha = sysm.bump_version if window == "W2" else None
        out = sysm.request("s0", "u0", emit_delay=0.0, hook_mid=hm, hook_after=ha)
        delivered += out["delivered"]
        if out["stale"]:
            stale += 1
            a = audit(arm, sysm.decisions(), sysm.deliveries())
            undetected += a["flags"][out["decision_id"]] is None
    return {"reps": reps, "delivered": delivered, "stale_deliveries": stale, "stale_undetected": undetected}


TAMPERS = ("modify_field", "delete_middle", "swap_rows", "insert_forged", "delete_last")


def tamper(rows, kind, rng):
    rows = [dict(r) for r in rows]
    n = len(rows)
    if kind == "modify_field":
        i = rng.randrange(n)
        rows[i]["decision"] = "refuse" if rows[i]["decision"] == "deliver" else "deliver"
    elif kind == "delete_middle":
        del rows[rng.randrange(1, n - 1)]
    elif kind == "swap_rows":
        i = rng.randrange(n - 1)
        rows[i], rows[i + 1] = rows[i + 1], rows[i]
    elif kind == "insert_forged":
        i = rng.randrange(1, n)
        f = dict(rows[i - 1])
        f["decision_id"] = uuid.uuid4().hex
        f["message_id"] = f["decision_id"]
        f["decision"] = "refuse"
        rows.insert(i, f)
    elif kind == "delete_last":
        rows = rows[:-1]
    return rows


def s3(arm, reps, wd, n_dec=20):
    out = {k: {"reps": reps, "detected": 0, "chain_detected": 0} for k in TAMPERS}
    rng = random.Random(f"xc/s3/{arm}")
    for r in range(reps):
        students = [f"s{i}" for i in range(4)]
        units = [f"u{i}" for i in range(6)]
        sysm = System(arm, students, units, 4, wd)
        for j in range(n_dec):
            sysm.request(rng.choice(students), rng.choice(units))
        dec, dlv = sysm.decisions(), sysm.deliveries()
        assert all(v is None for v in audit(arm, dec, dlv)["flags"].values())     # clean log passes
        for kind in TAMPERS:
            t = tamper(dec, kind, rng)
            a = audit(arm, t, dlv)
            out[kind]["chain_detected"] += a["chain_ok"] is False
            out[kind]["detected"] += any(v is not None for v in a["flags"].values()) or a["orphans"] > 0 \
                or a["chain_ok"] is False
    return out


def s4(arm, reps, wd):
    sysm = System(arm, [f"s{i}" for i in range(8)], [f"u{i}" for i in range(8)], 3, wd)
    lat = []
    rng = random.Random(f"xc/s4/{arm}")
    for _ in range(reps):
        t0 = time.perf_counter()
        sysm.request(f"s{rng.randrange(8)}", f"u{rng.randrange(8)}")
        lat.append((time.perf_counter() - t0) * 1e3)
    lat.sort()
    return {"reps": reps, "median_ms": statistics.median(lat), "p95_ms": lat[int(0.95 * len(lat)) - 1]}


def main(stage):
    reps = {"dev": (20, 20, 5, 100), "main": (300, 200, 50, 1000)}[stage]
    wd = Path(tempfile.mkdtemp(prefix="xc_"))
    t0 = time.time()
    res = {"stage": stage, "reps": reps, "S1": {}, "S2": {}, "S3": {}, "S4": {}}
    try:
        for arm in ARMS:
            for M in (2, 3):
                for d in (0.0, 0.005):
                    res["S1"][f"{arm}/M{M}/d{int(d * 1000)}"] = s1(arm, M, d, reps[0], wd)
            for w in ("W0", "W1", "W2"):
                res["S2"][f"{arm}/{w}"] = s2(arm, w, reps[1], wd)
            res["S3"][arm] = s3(arm, reps[2], wd)
            res["S4"][arm] = s4(arm, reps[3], wd)
            print(arm, "done", round(time.time() - t0, 1), flush=True)
    finally:
        shutil.rmtree(wd, ignore_errors=True)
    res["wall_s"] = round(time.time() - t0, 1)
    dst = HERE / "results" / f"xc_{stage}.json"
    dst.parent.mkdir(exist_ok=True)
    dst.write_text(json.dumps(res, indent=1))
    print(json.dumps({"out": str(dst.relative_to(ROOT)), "wall_s": res["wall_s"]}))


if __name__ == "__main__":
    main(sys.argv[1])
