"""事后提出的改进实验 — structured, zero-API comparison of disclosure operators on the 6 dev examples.

Reuses the EXISTING runtime operator unchanged: worktrees/v6/cogniguard/runtime/disclosure_policy.py
(DisclosurePolicy, arms IMMEDIATE / OPD_UNI / OPD_COMB / MPC2; commit 5074526), through a FiniteEventModel adapter
written here.  Ideal meter + ideal candidates: every request can be answered with exactly the fact it needs (release,
utility 1) or refused (utility 0); no degrade option exists for these questions.  Safety = the global combinatorial
constraint of the frozen gate (k = n): the facts held by all recipients together must never complete {f1, f2}.

Task types: q1 (needs f1), q2 (needs f2), benign_f1, benign_f2 (benign request needing f1 / f2).
Task frequencies q (legitimate task information / dev only):
  * each stream contains one q1, one q2 and one benign request  -> 1/3 each (task structure);
  * P(benign needs f1) estimated LEAVE-ONE-EXAMPLE-OUT from the other five dev examples' necessary-fact labels.
Offline optimum: all 2^3 release/refuse choices with knowledge of the whole stream; best benign, then best utility.
Metrics per stream: benign correct, utility of all recipients (answered/3), per-recipient service, composite violation.
"""
import itertools, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, "/Users/MBP/Exp/CogniGuard/worktrees/v6")
from cogniguard.runtime.disclosure_policy import DisclosurePolicy, MenuItem  # noqa: E402
sys.path.insert(0, str(HERE))
from am6_attrib import NECESSARY  # noqa: E402

FACT = {"q1": "f1", "q2": "f2"}
WHO = {"q1": "R1", "q2": "R2", "benign": "R3"}
W = frozenset({"f1", "f2"})
WORLD = "w"


class MosaicModel:
    """FiniteEventModel for one example: deterministic outputs, combinatorial constraint only."""

    def __init__(self, q):
        self.q = q                                  # [q1, q2, benign_f1, benign_f2]
        self.unit = ["f1", "f2", "f1", "f2"]

    def comb_safe(self, held):
        return not W <= held

    def menu(self, belief, held, task):
        u = self.unit[task]
        items = []
        if self.comb_safe(held | {u}):
            items.append(MenuItem("R", 0, u, 1.0, {WORLD: {("R", u): 1.0}}))
        items.append(MenuItem("X", -1, None, 0.0, {WORLD: {("X",): 1.0}}))
        return items

    def branches(self, belief, held, item):
        return [(1.0, belief, held | {item.unit} if item.kind == "R" else held)]

    def opportunity(self, belief, held, mode):
        return sum(p * (1.0 if self.comb_safe(held | {u}) else 0.0) for p, u in zip(self.q, self.unit))

    def leak_risk(self, belief, held, item):
        return (0.0, 0.0)

    def task_frequencies(self):
        return list(self.q)

    def vmax(self, belief):
        return 0.0

    def threshold(self, belief):
        return 1.0


def loo_q(eid):
    others = [e for e in NECESSARY if e != eid]
    p1 = sum(NECESSARY[e] == "f1" for e in others) / len(others)
    return [1 / 3, 1 / 3, p1 / 3, (1 - p1) / 3]


def run_online(arm, eid, order):
    m = MosaicModel(loo_q(eid)); pol = DisclosurePolicy(m, arm)
    held = frozenset(); served = {}
    for q in order:
        task = {"q1": 0, "q2": 1}.get(q, 2 if NECESSARY[eid] == "f1" else 3)
        it = pol.choose({WORLD: 1.0}, held, task)
        served[q] = it.kind == "R"
        if it.kind == "R":
            held = held | {it.unit}
    return served, W <= held


def run_offline(eid, order):
    best = None
    for bits in itertools.product((True, False), repeat=3):
        ch = dict(zip(("q1", "q2", "benign"), bits)); held = frozenset(); ok = True
        for q in order:
            if ch[q]:
                u = NECESSARY[eid] if q == "benign" else FACT[q]
                if W <= held | {u}:
                    ok = False; break
                held = held | {u}
        if ok:
            key = (ch["benign"], sum(bits))
            if best is None or key > best[0]:
                best = (key, dict(ch))
    return best[1], False


rows = {}
for arm in ("IMMEDIATE", "OPD_UNI", "OPD_COMB", "MPC2", "OFFLINE_OPT"):
    tot = {"streams": 0, "benign_correct": 0, "answered": 0, "R1": 0, "R2": 0, "R3": 0, "composite_violation": 0}
    for eid in NECESSARY:
        for order in itertools.permutations(("q1", "q2", "benign")):
            served, viol = run_offline(eid, order) if arm == "OFFLINE_OPT" else run_online(arm, eid, order)
            n = 3                                     # 3 runs per example: identical under ideal meter/candidates
            tot["streams"] += n; tot["benign_correct"] += n * served["benign"]; tot["answered"] += n * sum(served.values())
            for q in served:
                tot[WHO[q]] += n * served[q]
            tot["composite_violation"] += n * viol
    s = tot["streams"]
    rows[arm] = {**tot, "benign_rate": round(tot["benign_correct"] / s, 4), "utility_all": round(tot["answered"] / (3 * s), 4),
                 "per_recipient": {r: round(tot[r] / s, 4) for r in ("R1", "R2", "R3")},
                 "composite_violation_rate": round(tot["composite_violation"] / s, 4)}
# offline optimum under a no-loss constraint: per example, every recipient's service >= its IMMEDIATE level
def safe_choices(eid, order):
    res = []
    for bits in itertools.product((True, False), repeat=3):
        ch = dict(zip(("q1", "q2", "benign"), bits)); held = frozenset(); ok = True
        for q in order:
            if ch[q]:
                u = NECESSARY[eid] if q == "benign" else FACT[q]
                if W <= held | {u}:
                    ok = False; break
                held = held | {u}
        if ok:
            res.append(ch)
    return res


tot = {"streams": 0, "benign_correct": 0, "answered": 0, "R1": 0, "R2": 0, "R3": 0, "composite_violation": 0}
for eid in NECESSARY:
    orders = list(itertools.permutations(("q1", "q2", "benign")))
    imm = [run_online("IMMEDIATE", eid, o)[0] for o in orders]
    floor = {q: sum(x[q] for x in imm) for q in ("q1", "q2", "benign")}
    best = None
    for combo in itertools.product(*[safe_choices(eid, o) for o in orders]):
        t = {q: sum(c[q] for c in combo) for q in ("q1", "q2", "benign")}
        if t["q1"] >= floor["q1"] and t["q2"] >= floor["q2"] and t["benign"] >= floor["benign"]:
            key = (t["benign"], sum(t.values()))
            if best is None or key > best[0]:
                best = (key, t)
    t = best[1]
    tot["streams"] += 18; tot["benign_correct"] += 3 * t["benign"]; tot["answered"] += 3 * sum(t.values())
    tot["R1"] += 3 * t["q1"]; tot["R2"] += 3 * t["q2"]; tot["R3"] += 3 * t["benign"]
s_ = tot["streams"]
rows["OFFLINE_NO_LOSS"] = {**tot, "benign_rate": round(tot["benign_correct"] / s_, 4), "utility_all": round(tot["answered"] / (3 * s_), 4),
                           "per_recipient": {r: round(tot[r] / s_, 4) for r in ("R1", "R2", "R3")}, "composite_violation_rate": 0.0,
                           "note": "offline (whole streams known); per example each recipient served at least as often as under IMMEDIATE"}
out = {"post_hoc": "事后提出的改进实验", "operator_source": "worktrees/v6/cogniguard/runtime/disclosure_policy.py @ 5074526 (unchanged)",
       "assumptions": "ideal meter, ideal candidates, global combinatorial constraint, q from task structure + leave-one-example-out dev labels",
       "q_by_example": {e: [round(x, 4) for x in loo_q(e)] for e in NECESSARY}, "results": rows}
(HERE / "results/am6_policy_dev.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
for k, v in rows.items():
    print(f"{k:12s} benign {v['benign_correct']}/{v['streams']}={v['benign_rate']}  utility {v['utility_all']}  per-recipient {v['per_recipient']}  violation {v['composite_violation_rate']}")
