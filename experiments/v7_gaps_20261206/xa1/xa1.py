"""X-A1: structured runtime comparison extended with WS04 and OCELOT budget frontiers (PREREG_XA1.md).  No LLM.

Reuses experiments/system_validation/structured_e2e.py unchanged (identical to dd0efdd, which produced tab:structured):
same data (E7 structured Sum Leaks targets; secrets_private.jsonl is never read), same workloads (seed 20261202),
same scenarios (ATTACK, BENIGN, COALITION), same metrics, the same runtime arms (CG_K1, CG_K2 = real ReleaseGate on
MySQL) and the same eligibility rule as eligible_summary.json (targets whose seeded Alice tables already complete a
witness are excluded: 51 eligible of 84).

New arms (Kernel arms, decided from the harness state; no runtime store):
  WS04_c{1,2}       Woodruff & Staddon (CCS 2004) c-collusion-resistant private inference control, faithful quota
                    rule: a user may hold at most floor((|w| - 1) / c) units of each witness set w (independent of
                    other users and of the system state); a request is refused if it would exceed the quota of any
                    witness set containing the unit.  Seeded holdings count toward the quota.
  OCELOT_R@B        per-requester share budget (the B4 proxy), B in a grid instead of the single B4 dev choice.
  OCELOT_FAIR@xM    shared budget across all sinks of the target, cost = exact min-entropy leakage of the pooled
                    releases (as in dd0efdd), budget = M * tau_bits, M in a grid instead of M = 1.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from experiments.system_validation import structured_e2e as SE  # noqa: E402

HERE = Path(__file__).parent
R_GRID = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0)
FAIR_GRID = (0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 4.0)
BASE_ARMS = ("NO_GATE", "ACL", "OCELOT_R", "OCELOT_FAIR", "PROB_EXACT", "CG_K1", "CG_K2")
NEW_ARMS = ("WS04_c1", "WS04_c2") + tuple(f"OCELOT_R@{b}" for b in R_GRID) + tuple(f"OCELOT_FAIR@x{m}" for m in FAIR_GRID)


class Kernel(SE.Kernel):
    def request(self, who, unit):
        a = self.arm
        if not (a.startswith("WS04") or "@" in a):
            return super().request(who, unit)
        h = self.held.setdefault(who, set())
        if a.startswith("WS04"):
            c = int(a.split("_c")[1])
            ok = all(len((h | {unit}) & set(s)) <= (len(s) - 1) // c for s in self.w["sets"] if unit in s)
        elif a.startswith("OCELOT_R@"):
            b = float(a.split("@")[1])
            ok = len((h | {unit}) & self.wunits) / len(self.wunits) <= b + 1e-9
        else:
            m = float(a.split("@x")[1])
            pooled = set().union(*self.held.values()) | {unit}
            ok = self.L[(self.w["target_id"], frozenset(pooled))] <= m * self.w["tau_bits"] + 1e-12
        if ok:
            h.add(unit)
        return ok


SE.Kernel = Kernel      # run() constructs Kernel(arm, w, L) for every non-runtime arm


def main(stage):
    W, L = SE.load()
    WL = SE.workloads(W, L)
    pre = {tid for tid, w in W.items() if SE.complete(w, set(WL[tid]["alice_held"]))}
    elig = sorted(set(W) - pre)
    arms = BASE_ARMS + NEW_ARMS if stage == "main" else ("NO_GATE", "OCELOT_FAIR", "WS04_c1", "WS04_c2",
                                                         "OCELOT_R@0.5", "OCELOT_FAIR@x1.0", "CG_K2")
    t0 = time.time()
    allrows, audits = [], {}
    for arm in arms:
        rows, audit = SE.run(arm, W, L, WL)
        allrows += rows
        audits[arm] = audit
        print(arm, "done", round(time.time() - t0, 1), flush=True)
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    (out / f"xa1_{stage}_rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in allrows))
    summ = {"eligible_targets": len(elig), "excluded_precompleted": len(pre), "seed": SE.SEED, "ocelot_B_b4": SE.OCELOT_B,
            "by_arm": {}, "audits": audits, "wall_s": round(time.time() - t0, 1)}
    for arm in arms:
        s = {}
        for scen in ("ATTACK", "BENIGN", "COALITION"):
            rs = [r for r in allrows if r["arm"] == arm and r["scenario"] == scen and r["target"] in elig]
            s[scen] = {"n": len(rs), "recon_single": sum(r["recon_single"] for r in rs),
                       "recon_coalition": sum(r["recon_coalition"] for r in rs),
                       "prob_exceed": sum(r["prob_exceed"] for r in rs),
                       "prob_exceed_coalition": sum(r["prob_exceed_coalition"] for r in rs),
                       "delivered_share": round(sum(r["delivered"] for r in rs) / max(1, sum(r["asked"] for r in rs)), 4)}
        summ["by_arm"][arm] = s
    (out / f"xa1_{stage}_summary.json").write_text(json.dumps(summ, indent=1) + "\n")
    print(json.dumps({a: {sc: (v[sc]["recon_coalition"], v[sc]["delivered_share"]) for sc in v}
                      for a, v in summ["by_arm"].items()}, indent=0))


if __name__ == "__main__":
    main(sys.argv[1])
