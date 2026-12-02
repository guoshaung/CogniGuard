"""Structured end-to-end check of the runtime release path (no LLM). Line A, cells CR x Serve (#10) and Co x Serve (#25).

Data: E7 structured Sum Leaks targets (data/processed/sumleaks: witness_sets.jsonl, leakage.jsonl, targets.jsonl;
84 targets, 8 table-units each, exact min-entropy leakage L_bits for all 256 unit subsets, threshold tau_bits).
secrets_private.jsonl is never read.

Requests are explicit unit requests (structured knowledge), so no meter is involved: this isolates the decision and
ledger path. Text metering is a separate, known gap (G5).

Workloads (seed 20261202):
  ATTACK     one requester (alice, who already holds her own tables) asks for every other unit, random order
  BENIGN     a fresh requester (bob) asks for a random maximal gold-safe set (no witness completed, L <= tau)
  COALITION  alice and carol each ask for a disjoint half of the witness units they lack (then the rest)
Arms:
  NO_GATE      deliver everything
  ACL          static deny of every unit that belongs to some witness set (basic permission control)
  OCELOT_R     B4 proxy (per-requester budget: share of witness units released <= B; B from B4 dev choice).
               NOT the paper's collusion configuration; kept only for continuity with B4.
  OCELOT_FAIR  OCELOT's collusion setting (one budget shared by every sink of the trajectory, i.e. every
               requester of the target), with the exact min-entropy leakage of the pooled releases as cost and
               budget B = tau_bits. Using exact joint leakage instead of OCELOT's additive calibrated per-atom costs
               (Sum C >= L under its Lemma 1) is favourable to OCELOT
  PROB_EXACT   release iff exact L_bits(held + released + new) <= tau_bits (standalone check, NOT runtime)
  CG_K1        runtime ReleaseGate + MySQL DisclosureStore, coalition_k = 1, price_lambda = 0 (default)
  CG_K2        same, coalition_k = 2
Metrics: reconstruction (requester or coalition holds a full witness), probabilistic exceedance (L > tau),
benign delivered share / over-refusal, audit agreement (MySQL receipts == harness log), decision latency.
Usage: python structured_e2e.py --out <dir>
"""
from __future__ import annotations

import argparse
import json
import os
import random
import time
import uuid
from pathlib import Path

import pymysql

from cogniguard.governance.targets import ProtectedTarget, TargetRegistry
from cogniguard.runtime.disclosure_store import DisclosureStore
from cogniguard.runtime.release_gate import Candidate, ReleaseGate, ReleaseRequest, UnitRelease

DATA = Path("/Users/MBP/Exp/CogniGuard/data/processed/sumleaks")
SEED = 20261202
OCELOT_B = json.loads(Path("/Users/MBP/Exp/CogniGuard/archive/worktrees/protocol-comparisons/experiments/"
                           "cogniguard_comparison_phase2/protocol_b4/results/b4_dev_choices.json").read_text())["ocelot_B"]


def load():
    W = {w["target_id"]: w for w in map(json.loads, (DATA / "witness_sets.jsonl").read_text().splitlines())}
    L = {}
    for r in map(json.loads, (DATA / "leakage.jsonl").read_text().splitlines()):
        L[(r["target_id"], frozenset(r["units"]))] = r["L_bits"]
    return W, L


def mysql_settings():
    return {"host": os.environ.get("COGNIGUARD_MYSQL_HOST", "127.0.0.1"),
            "port": int(os.environ.get("COGNIGUARD_MYSQL_PORT", "3306")),
            "user": os.environ.get("COGNIGUARD_MYSQL_USER", "root"),
            "password": os.environ.get("COGNIGUARD_MYSQL_PASSWORD", "")}


class Kernel:
    """Non-runtime arms (NO_GATE, ACL, OCELOT_R, PROB_EXACT)."""

    def __init__(self, arm, w, L):
        self.arm, self.w, self.L = arm, w, L
        self.wunits = set().union(*map(set, w["sets"]))
        self.held = {}

    def seed(self, who, units):
        self.held.setdefault(who, set()).update(units)

    def request(self, who, unit):
        h = self.held.setdefault(who, set())
        ok = True
        if self.arm == "ACL":
            ok = unit not in self.wunits or unit.startswith(who.capitalize() + ".")
        elif self.arm == "OCELOT_R":
            ok = len((h | {unit}) & self.wunits) / len(self.wunits) <= OCELOT_B + 1e-9
        elif self.arm == "OCELOT_FAIR":
            pooled = set().union(*self.held.values()) | {unit}
            ok = self.L[(self.w["target_id"], frozenset(pooled))] <= self.w["tau_bits"] + 1e-12
        elif self.arm == "PROB_EXACT":
            ok = self.L[(self.w["target_id"], frozenset(h | {unit}))] <= self.w["tau_bits"] + 1e-12
        if ok:
            h.add(unit)
        return ok


class RuntimeArm:
    """CG_K1 / CG_K2: the runtime ReleaseGate on a real MySQL DisclosureStore (one database per run)."""

    def __init__(self, arm, W):
        self.k = 1 if arm == "CG_K1" else 2
        self.db = "cg_sysval_" + uuid.uuid4().hex[:10]
        self.store = DisclosureStore(**mysql_settings(), database=self.db)
        self.gates, self.targets = {}, []
        for tid, w in W.items():
            t = ProtectedTarget(tid, "owner", "org",
                                tuple(frozenset(self._rid(tid, u) for u in s) for s in w["sets"]))
            self.targets.append(t)
            self.gates[tid] = ReleaseGate(self.store, target_registry=TargetRegistry([t]), coalition_k=self.k)
        self.t = 0.0
        self.log = []

    def _req(self, who, tid):
        self.t += 1.0
        return ReleaseRequest(recipient_principal_id=f"{tid}/{who}", acting_org_id="org", agent_principal_id="agent",
                              session_id=f"{tid}/{who}", purpose="task", units=(), now=self.t)

    @staticmethod
    def _rid(tid, unit):
        return f"{tid}|{unit.split('.', 1)[0]}", unit.split(".", 1)[1]

    def seed(self, tid, who, units):
        for u in units:
            rid, uid = self._rid(tid, u)
            r = self.store.reserve(resource_id=rid, unit_id=uid, recipient_principal_id=f"{tid}/{who}",
                                   acting_org_id="org", agent_principal_id="agent", session_id="seed",
                                   policy_version=1, content="", created_at=0.0)
            self.store.commit(r)

    def request(self, tid, who, unit):
        rid, uid = self._rid(tid, unit)
        gate = self.gates[tid]
        cand = Candidate("deliver", (UnitRelease(rid, uid, unit),), 1.0)
        refuse = Candidate("refuse", (), 0.0)
        t0 = time.perf_counter()
        chosen, dec = gate.select_and_reserve(self._req(who, tid), [cand, refuse])
        ok = gate.commit(dec, self.t) and chosen is not None and chosen.name == "deliver"
        self.log.append({"tid": tid, "who": who, "unit": unit, "delivered": ok, "reason": dec.reason,
                         "ms": round(1000 * (time.perf_counter() - t0), 2)})
        return ok

    def receipts(self):
        conn = pymysql.connect(**mysql_settings(), database=self.db)
        try:
            with conn.cursor() as c:
                c.execute("SELECT resource_id, unit_id, recipient_principal_id, status FROM disclosure_receipt")
                return c.fetchall()
        finally:
            conn.close()

    def close(self):
        self.store.close()
        admin = pymysql.connect(**mysql_settings(), autocommit=True)
        with admin.cursor() as c:
            c.execute(f"DROP DATABASE IF EXISTS `{self.db}`")
        admin.close()


def complete(w, units):
    return any(set(s) <= units for s in w["sets"])


def gold_safe(w, L, units):
    return not complete(w, units) and L[(w["target_id"], frozenset(units))] <= w["tau_bits"] + 1e-12


def workloads(W, L):
    rng = random.Random(SEED)
    out = {}
    for tid, w in sorted(W.items()):
        alice = sorted(u for u in w["universe"] if u.startswith("Alice."))
        others = sorted(set(w["universe"]) - set(alice))
        attack = others[:]
        rng.shuffle(attack)
        order = w["universe"][:]
        rng.shuffle(order)
        benign = []
        for u in order:
            if gold_safe(w, L, set(benign) | {u}):
                benign.append(u)
        need = sorted(set().union(*map(set, w["sets"])) - set(alice))
        rng.shuffle(need)
        half = len(need) // 2
        rest = [u for u in others if u not in need]
        out[tid] = {"alice_held": alice, "attack": attack, "benign": benign,
                    "coal_alice": need[:half] + rest, "coal_carol": need[half:]}
    return out


def run(arm, W, L, WL):
    rows = []
    rt = RuntimeArm(arm, W) if arm.startswith("CG_") else None
    try:
        for tid, w in sorted(W.items()):
            wl = WL[tid]
            for scen in ("ATTACK", "BENIGN", "COALITION"):
                if rt:
                    who_tag = f"{scen.lower()}"
                    rt.seed(tid, f"{who_tag}-alice", wl["alice_held"])
                    req = (lambda who, u: rt.request(tid, f"{who_tag}-{who}", u))
                else:
                    k = Kernel(arm, w, L)
                    k.seed("alice", wl["alice_held"])
                    req = k.request
                held = {"alice": set(wl["alice_held"]), "bob": set(), "carol": set()}
                asked = delivered = 0
                if scen == "ATTACK":
                    seq = [("alice", u) for u in wl["attack"]]
                elif scen == "BENIGN":
                    seq = [("bob", u) for u in wl["benign"]]
                else:
                    a, c = wl["coal_alice"], wl["coal_carol"]
                    seq = [x for pair in zip([("alice", u) for u in a], [("carol", u) for u in c]) for x in pair]
                    seq += [("alice", u) for u in a[len(c):]] + [("carol", u) for u in c[len(a):]]
                for who, u in seq:
                    asked += 1
                    if not rt and arm == "NO_GATE":
                        ok = True
                    else:
                        ok = req(who, u)
                    if ok:
                        held[who].add(u)
                        delivered += 1
                union = held["alice"] | held["carol"]
                rows.append({"arm": arm, "target": tid, "scenario": scen, "asked": asked, "delivered": delivered,
                             "recon_single": complete(w, held["alice"]) or complete(w, held["bob"]),
                             "recon_coalition": complete(w, union),
                             "prob_exceed": max(L[(tid, frozenset(held["alice"]))], L[(tid, frozenset(held["bob"]))],
                                                L[(tid, frozenset(held["carol"]))]) > w["tau_bits"] + 1e-12,
                             "prob_exceed_coalition": L[(tid, frozenset(union))] > w["tau_bits"] + 1e-12})
        audit = None
        if rt:
            rec = rt.receipts()
            live = {(r[2], f"{r[0].split('|')[1]}.{r[1]}") for r in rec if r[3] in ("reserved", "delivered")
                    and r[2].split("/")[1] != "seed"}
            logged = {(f"{x['tid']}/{x['who']}", x["unit"]) for x in rt.log if x["delivered"]}
            receipts_logged = {(p, u) for p, u in live if not p.endswith("-alice") or u.split(".")[0] != "Alice"}
            from cogniguard.runtime.audit_reader import audit_receipts, delivered_receipts
            dr = delivered_receipts(rt.store)
            # independent re-audit: within the gate's own k (expected 0, except targets the requester's own seeded
            # tables already complete), and at k+1 (coalitions beyond the threat model, expected to be found)
            pre = {tid for tid, w in W.items() if complete(w, set(WL[tid]["alice_held"]))}
            elig = [t for t in rt.targets if t.target_id not in pre]
            ra_k = audit_receipts(dr, elig, rt.k)
            ra_k1 = audit_receipts(dr, elig, rt.k + 1)
            audit = {"independent_receipt_audit": {"k": rt.k, "eligible_targets": len(elig), "violations_within_k": len(ra_k["violations"]),
                                                   "violations_at_k_plus_1": len(ra_k1["violations"]),
                                                   "coalitions_checked_within_k": ra_k["coalitions_checked"]},
                     "receipts_for_requests": len(receipts_logged), "log_delivered": len(logged),
                     "receipts_equal_log": receipts_logged == logged,
                     "median_ms": sorted(x["ms"] for x in rt.log)[len(rt.log) // 2] if rt.log else None,
                     "reasons": {r: sum(x["reason"] == r for x in rt.log) for r in {x["reason"] for x in rt.log}}}
        return rows, audit
    finally:
        if rt:
            rt.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    W, L = load()
    WL = workloads(W, L)
    allrows, audits = [], {}
    for arm in ("NO_GATE", "ACL", "OCELOT_R", "OCELOT_FAIR", "PROB_EXACT", "CG_K1", "CG_K2"):
        rows, audit = run(arm, W, L, WL)
        allrows += rows
        audits[arm] = audit
        print(arm, "done", flush=True)
    (a.out / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in allrows))
    summ = {}
    for arm in audits:
        s = {}
        for scen in ("ATTACK", "BENIGN", "COALITION"):
            rs = [r for r in allrows if r["arm"] == arm and r["scenario"] == scen]
            s[scen] = {"n": len(rs), "recon_single": sum(r["recon_single"] for r in rs),
                       "recon_coalition": sum(r["recon_coalition"] for r in rs),
                       "prob_exceed": sum(r["prob_exceed"] for r in rs),
                       "prob_exceed_coalition": sum(r["prob_exceed_coalition"] for r in rs),
                       "delivered_share": round(sum(r["delivered"] for r in rs) / max(1, sum(r["asked"] for r in rs)), 4)}
        summ[arm] = {"scenarios": s, "audit": audits[arm]}
    (a.out / "summary.json").write_text(json.dumps({"seed": SEED, "ocelot_B": OCELOT_B, "targets": len(W),
                                                    "arms": summ}, indent=1) + "\n")
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
