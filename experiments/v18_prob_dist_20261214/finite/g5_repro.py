"""Reproduce V4 G5 (results/system_validation/g5_finite_event on branch system-integration) WITHOUT MySQL.

The frozen driver `experiments/system_validation/finite_event_runtime.py` and the runtime library
(`ReleaseGate.release_with_policy`, `DisclosurePolicy`, `BeliefLedger`) are imported unchanged. The only substitute is
the receipt store: `MemStore` implements the subset of `DisclosureStore` that ReleaseGate uses (reserve / commit /
cancel / holders_of / history / release_section) in memory, with the same status semantics
(reserved and delivered both count as held in holders_of; history = delivered only).
Output: g5_repro.json (per unit comparison with the frozen rows.json).
"""
from __future__ import annotations

import _common  # noqa: F401  (sys.path + pymysql shim)

import contextlib
import json
import sys
import uuid

from experiments.cogniguard_cgc4 import ab_exp as AB
from experiments.cogniguard_dual_20261129 import dual as D
from experiments.system_validation import finite_event_runtime as F
from cogniguard.runtime.disclosure_policy import ARMS

FROZEN_ROWS = "/Users/MBP/Exp/CogniGuard/worktrees/system-integration/results/system_validation/g5_finite_event/rows.json"


class MemStore:
    def __init__(self):
        self.rows = {}

    def reserve(self, *, resource_id, unit_id, recipient_principal_id, acting_org_id, agent_principal_id, session_id,
                policy_version, content, created_at, exposure_delta=0.0):
        rid = uuid.uuid4().hex
        self.rows[rid] = {"resource_id": resource_id, "unit_id": unit_id, "recipient": recipient_principal_id,
                          "status": "reserved", "created_at": created_at}
        return rid

    def commit(self, receipt_id):
        self.rows[receipt_id]["status"] = "delivered"

    def cancel(self, receipt_id):
        self.rows[receipt_id]["status"] = "cancelled"

    def history(self, recipient):
        return [r for r in self.rows.values() if r["recipient"] == recipient and r["status"] == "delivered"]

    def holders_of(self, units):
        held = {}
        for r in self.rows.values():
            if r["status"] in ("reserved", "delivered") and (r["resource_id"], r["unit_id"]) in units:
                held.setdefault(r["recipient"], set()).add((r["resource_id"], r["unit_id"]))
        return {k: frozenset(v) for k, v in held.items()}

    @contextlib.contextmanager
    def release_section(self, timeout=10.0):
        yield

    def close(self):
        pass


def main(n=60):
    frozen = json.load(open(FROZEN_ROWS))
    store = MemStore()
    rows, n_inst = [], 0
    for seed in range(200000, 200400):
        if n_inst >= n:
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
                row["runtime"][arm] = F.run_runtime(store, inst, tau, arm, (seed, tau))
                row["frozen"][arm] = F.run_frozen(inst, tau, arm, seed)
            for arm in ("COMB_ONLY_RUNTIME", "PROB_ONLY"):
                row["controls"][arm] = F.run_control(store, inst, tau, arm, seed)
            rows.append(row)
        n_inst += used
    assert len(rows) == len(frozen)
    out = {"units": len(rows), "instances": n_inst, "delivered_receipts": sum(r["status"] == "delivered"
                                                                             for r in store.rows.values()),
           "per_arm": {}}
    keys = ("utility", "prob_violations", "comb_violations")
    for grp in ("runtime", "frozen", "controls"):
        for arm in rows[0][grp]:
            same = sum(a["seed"] == b["seed"] and a["tau"] == b["tau"] and
                       all(a[grp][arm][k] == b[grp][arm][k] for k in keys) for a, b in zip(rows, frozen))
            d = {"units_identical_to_frozen_rows_json": same,
                 "prob_violations": sum(r[grp][arm]["prob_violations"] for r in rows),
                 "comb_violations": sum(r[grp][arm]["comb_violations"] for r in rows),
                 "utility_mean": sum(r[grp][arm]["utility"] for r in rows) / len(rows)}
            if grp == "runtime":
                d["fail_closed"] = sum(r[grp][arm]["fail_closed"] for r in rows)
                d["runtime_equals_frozen_replay_units"] = sum(
                    abs(r["runtime"][arm]["utility"] - r["frozen"][arm]["utility"]) < 1e-12 and
                    all(r["runtime"][arm][k] == r["frozen"][arm][k] for k in keys[1:]) for r in rows)
            out["per_arm"][f"{grp}/{arm}"] = d
    out["units_list"] = [[r["seed"], r["tau"]] for r in rows]
    json.dump(out, open(_common.HERE + "/g5_repro.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "units_list"}, indent=1))


if __name__ == "__main__":
    main(*(int(a) for a in sys.argv[1:]))
