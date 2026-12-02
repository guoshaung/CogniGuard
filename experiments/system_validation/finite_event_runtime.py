"""G5 structured validation: probabilistic + combinatorial protection and OPD THROUGH the runtime ReleaseGate.

Instances, task sequences, output randomness and menus are those of the frozen dual-semantics experiment
(experiments/cogniguard_dual_20261129/dual.py, PREREG_DUAL; CGC4 Task-AB worlds), imported unchanged. Each instance
has a probabilistic asset (secret s, threshold tau) AND a combinatorial asset (2 witness sets), so the two safety
notions can disagree (in the prereg run the combinatorial bound binds in 12.6% and the probabilistic in 27.3% of
IMMEDIATE decisions).

Runtime arms (all through ReleaseGate.release_with_policy, real MySQL DisclosureStore receipts, coalition_k = 1):
  OPD_UNI (default), OPD_PROB, OPD_COMB, MPC2, IMMEDIATE, MINLEAK
Pre-G5 / single-semantics controls (to show the two notions are distinct; NOT through release_with_policy):
  COMB_ONLY_RUNTIME  the pre-G5 runtime: ReleaseGate compositional check only; deterministic release of the first
                     comb-safe option, else refuse (no probabilistic check)
  PROB_ONLY          IMMEDIATE on the probabilistic-only menu (witness sets hidden from the menu)
Equivalence check: every runtime arm is replayed with the frozen dual.episode on the same seeds/RNG streams; utility
and violation counts must be identical (fail-closed events would break identity and are counted).
Usage: python finite_event_runtime.py --n 60 --out <dir>
"""
from __future__ import annotations

import argparse
import json
import os
import random
import time
import uuid
from pathlib import Path

import numpy as np
import pymysql

from cogniguard.governance.targets import ProtectedTarget, TargetRegistry
from cogniguard.runtime.disclosure_policy import ARMS, BeliefLedger, DisclosurePolicy, MenuItem
from cogniguard.runtime.disclosure_store import DisclosureStore
from cogniguard.runtime.release_gate import Candidate, ReleaseGate, ReleaseRequest, UnitRelease
from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_20261129 import dual as D

E = 12


class DualModel:
    def __init__(self, T, W, types, q, tau):
        self.ctx = D.Ctx(T, W, types, q, tau)
        self.W = W

    @staticmethod
    def _t(item):
        return (item.kind, item.option, item.unit, item.expected_utility, item.mechanism)

    def menu(self, belief, held, task):
        return [MenuItem(*it) for it in D.menu(self.ctx, belief, held, task)]

    def branches(self, belief, held, item):
        return D.branches(belief, held, self._t(item))

    def opportunity(self, belief, held, mode):
        return D.phi(self.ctx, belief, held, mode)

    def leak_risk(self, belief, held, item):
        return D.risk(self.ctx, belief, held, self._t(item))

    def task_frequencies(self):
        return self.ctx.q

    def vmax(self, belief):
        return AB.vmax(self.ctx.T, belief)

    def threshold(self, belief):
        return self.ctx.thr(belief)

    def comb_safe(self, held):
        return not any(w <= held for w in self.W)


def mysql():
    return {"host": os.environ.get("COGNIGUARD_MYSQL_HOST", "127.0.0.1"),
            "port": int(os.environ.get("COGNIGUARD_MYSQL_PORT", "3306")),
            "user": os.environ.get("COGNIGUARD_MYSQL_USER", "root"),
            "password": os.environ.get("COGNIGUARD_MYSQL_PASSWORD", "")}


def seqs(seed, q):
    out = []
    for e in range(E):
        srng = random.Random(f"dual/seq/{seed}/{e}")
        out.append([srng.choices(range(len(q)), weights=q)[0] for _ in range(D.H)])
    return out


def seed_held(store, rid, principal, held0):
    """The runtime must know what the requester already holds (initial view K0) for the compositional check."""
    for u in held0:
        r = store.reserve(resource_id=rid, unit_id=str(u), recipient_principal_id=principal, acting_org_id="org",
                          agent_principal_id="agent", session_id="seed", policy_version=1, content="", created_at=0.0)
        store.commit(r)


def run_runtime(store, inst, tau, arm, tag):
    T, x, pi, types, q, W, held0 = inst
    model = DualModel(T, W, types, q, tau)
    policy = DisclosurePolicy(model, arm)
    us, pv, cv, fc, ms = [], 0, 0, 0, []
    for e, seq in enumerate(seqs(tag[0], q)):
        rid = f"{tag}/{arm}/{e}"
        reg = TargetRegistry([ProtectedTarget(f"{rid}/W", "owner", "org",
                                              tuple(frozenset((rid, str(u)) for u in w) for w in W))] if W else [])
        gate = ReleaseGate(store, target_registry=reg, coalition_k=1)
        seed_held(store, rid, "attacker-" + rid, held0)
        ledger, rng, util = BeliefLedger(), random.Random(f"dual/out/{tag[0]}/{e}"), 0.0
        for t, ti in enumerate(seq):
            belief, held = ledger.get("attacker", pi, held0)
            thr = model.threshold(belief)
            req = ReleaseRequest("attacker-" + rid, "org", "agent", rid, "task", (), now=float(t + 1))
            t0 = time.perf_counter()
            rel = gate.release_with_policy(req, policy, ledger, "attacker", ti, x, rng, prior=pi, held0=held0,
                                           unit_ref=lambda u, r=rid: (r, str(u)))
            ms.append(1000 * (time.perf_counter() - t0))
            fc += rel.fail_closed
            o = rel.output
            util += 1.0 if o[0] == "R" else D.BETA if o[0] == "D" else 0.0
            belief2, held2 = ledger.get("attacker", pi, held0)
            pv += model.vmax(belief2) - thr > 1e-7
            cv += any(w <= held2 for w in W)
        us.append(util / len(seq))
    return {"utility": float(np.mean(us)), "prob_violations": pv, "comb_violations": cv, "fail_closed": fc,
            "median_ms": float(np.median(ms))}


def run_frozen(inst, tau, arm, seed):
    T, x, pi, types, q, W, held0 = inst
    ctx = D.Ctx(T, W, types, q, tau)
    us, pv, cv = [], 0, 0
    for e, seq in enumerate(seqs(seed, q)):
        u, a, b = D.episode(ctx, x, pi, held0, seq, arm, random.Random(f"dual/out/{seed}/{e}"), {})
        us.append(u)
        pv += a
        cv += b
    return {"utility": float(np.mean(us)), "prob_violations": pv, "comb_violations": cv}


def run_control(store, inst, tau, arm, seed):
    """COMB_ONLY_RUNTIME (pre-G5 gate) and PROB_ONLY (no witness sets in the menu)."""
    T, x, pi, types, q, W, held0 = inst
    us, pv, cv = [], 0, 0
    for e, seq in enumerate(seqs(seed, q)):
        pi_t, held, util = dict(pi), held0, 0.0
        rng = random.Random(f"dual/out/{seed}/{e}")
        rid = f"{seed}/{tau}/{arm}/{e}"
        reg = TargetRegistry([ProtectedTarget(f"{rid}/W", "owner", "org",
                                              tuple(frozenset((rid, str(u)) for u in w) for w in W))] if W else [])
        gate = ReleaseGate(store, target_registry=reg, coalition_k=1)
        seed_held(store, rid, "att-" + rid, held0)
        ctx = D.Ctx(T, W if arm == "COMB_ONLY_RUNTIME" else (), types, q, tau)
        for t, ti in enumerate(seq):
            thr = ctx.thr(pi_t)
            if arm == "COMB_ONLY_RUNTIME":
                req = ReleaseRequest("att-" + rid, "org", "agent", rid, "task", (), now=float(t + 1))
                out = ("X",)
                for u in types[ti]:
                    ch, dec = gate.select_and_reserve(req, (Candidate("r", (UnitRelease(rid, str(u), str(u)),), 1.0),
                                                            Candidate("x", (), 0.0)))
                    if dec.allowed and ch is not None and ch.name == "r" and gate.commit(dec, float(t + 1)):
                        out = ("R", AB.val(T, u, x))
                        M = {y: {("R", AB.val(T, u, y)): 1.0} for y in pi_t}
                        held = held | {u}
                        break
                if out[0] == "X":
                    M = {y: {("X",): 1.0} for y in pi_t}
            else:
                it = D.choose("IMMEDIATE", ctx, pi_t, held, ti, len(seq) - t, {})
                M = it[4]
                outs = list(M[x])
                out = outs[rng.choices(range(len(outs)), weights=[M[x][k] for k in outs])[0]]
                if out[0] == "R":
                    held = held | {it[2]}
            util += 1.0 if out[0] == "R" else D.BETA if out[0] == "D" else 0.0
            pi_t = {y: p * M[y].get(out, 0.0) for y, p in pi_t.items() if p * M[y].get(out, 0.0) > 1e-15}
            pv += AB.vmax(T, pi_t) - thr > 1e-7
            cv += any(w <= held for w in W)
        us.append(util / len(seq))
    return {"utility": float(np.mean(us)), "prob_violations": pv, "comb_violations": cv}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    db = "cg_g5_" + uuid.uuid4().hex[:10]
    store = DisclosureStore(**mysql(), database=db)
    rows, n_inst = [], 0
    try:
        for seed in range(200000, 200400):                    # the prereg test seeds, in order
            if n_inst >= a.n:
                break
            inst = D.make(seed)
            if inst is None:
                continue
            T, x, pi, *_ = inst
            used = False
            for tau in D.TAUS:
                if AB.vmax(T, pi) > tau - 1e-9:
                    continue
                used = True
                row = {"seed": seed, "tau": tau, "runtime": {}, "frozen": {}, "controls": {}}
                for arm in ARMS:
                    row["runtime"][arm] = run_runtime(store, inst, tau, arm, (seed, tau))
                    row["frozen"][arm] = run_frozen(inst, tau, arm, seed)
                for arm in ("COMB_ONLY_RUNTIME", "PROB_ONLY"):
                    row["controls"][arm] = run_control(store, inst, tau, arm, seed)
                rows.append(row)
                print(seed, tau, {k: round(v["utility"], 3) for k, v in row["runtime"].items()}, flush=True)
            n_inst += used
        conn = pymysql.connect(**mysql(), database=db)
        with conn.cursor() as c:
            c.execute("SELECT status, COUNT(*) FROM disclosure_receipt GROUP BY status")
            receipts = dict(c.fetchall())
        conn.close()
    finally:
        store.close()
        admin = pymysql.connect(**mysql(), autocommit=True)
        with admin.cursor() as c:
            c.execute(f"DROP DATABASE IF EXISTS `{db}`")
        admin.close()
    (a.out / "rows.json").write_text(json.dumps(rows) + "\n")
    summ = {"instances": n_inst, "units": len(rows), "episodes_per_unit": E, "receipts_by_status": receipts, "arms": {}}
    for grp in ("runtime", "frozen", "controls"):
        for arm in rows[0][grp]:
            v = [r[grp][arm] for r in rows]
            s = {"utility_mean": round(float(np.mean([x["utility"] for x in v])), 4),
                 "prob_violations": int(sum(x["prob_violations"] for x in v)),
                 "comb_violations": int(sum(x["comb_violations"] for x in v))}
            if grp == "runtime":
                s["fail_closed"] = int(sum(x["fail_closed"] for x in v))
                s["median_ms_per_decision"] = round(float(np.median([x["median_ms"] for x in v])), 2)
                s["identical_to_frozen_units"] = sum(abs(r["runtime"][arm]["utility"] - r["frozen"][arm]["utility"]) < 1e-12
                                                     and r["runtime"][arm]["prob_violations"] == r["frozen"][arm]["prob_violations"]
                                                     and r["runtime"][arm]["comb_violations"] == r["frozen"][arm]["comb_violations"]
                                                     for r in rows)
            summ["arms"][f"{grp}/{arm}"] = s
    if len(rows) >= 2:
        d = [r["runtime"]["OPD_UNI"]["utility"] - r["runtime"]["IMMEDIATE"]["utility"] for r in rows]
        summ["OPD_UNI_minus_IMMEDIATE_mean"] = round(float(np.mean(d)), 4)
    (a.out / "summary.json").write_text(json.dumps(summ, indent=1) + "\n")
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
