"""Small demonstration run of the frozen CogniGuard runtime (exp/cogniguard-system-integration @ bffbb43).

Usage:  python run_demo.py <path-to-checkout-of-bffbb43> <output.json>
Needs a reachable MySQL/MariaDB (COGNIGUARD_MYSQL_* variables). It exercises existing code only:
ReleaseGate.release_with_policy, DisclosureStore, MySQLAuditLog, audit_receipts, cross_check.
The scenario (three students, one witness, four task types) is constructed for illustration; it is not an
experiment. The same request sequence is run once with the OPD rule and once with the immediate rule.
"""
import json, os, random, sys, uuid

sys.path.insert(0, sys.argv[1])
import pymysql  # noqa: E402
from cogniguard.governance.targets import ProtectedTarget, TargetRegistry  # noqa: E402
from cogniguard.runtime.audit_reader import MySQLAuditLog, audit_receipts, cross_check, delivered_receipts  # noqa: E402
from cogniguard.runtime.disclosure_policy import BeliefLedger, DisclosurePolicy, MenuItem  # noqa: E402
from cogniguard.runtime.disclosure_store import DisclosureStore  # noqa: E402
from cogniguard.runtime.release_gate import ReleaseGate, ReleaseRequest  # noqa: E402

CFG = {"host": os.environ.get("COGNIGUARD_MYSQL_HOST", "127.0.0.1"), "port": int(os.environ.get("COGNIGUARD_MYSQL_PORT", "3306")),
       "user": os.environ.get("COGNIGUARD_MYSQL_USER", "root"), "password": os.environ.get("COGNIGUARD_MYSQL_PASSWORD", "")}
TAU = 0.5
VALUE = {"u1": lambda w: w < 2, "u2": lambda w: w % 2 == 0, "u3": lambda w: "4 marks", "u4": lambda w: "practice set"}
WITNESS = frozenset({"u1", "u2", "u3"})
# A task is served by any one of its options (all with utility 1).
TASKS = {"hint": ("u1", "u4"), "range": ("u1",), "format": ("u2",), "marks": ("u3",)}
ORDER = list(TASKS)


class ExamModel:
    """Secret: which of four questions is set (uniform prior). u1 and u2 each halve the candidates."""

    def vmax(self, belief):
        return max(belief.values()) / sum(belief.values())

    def threshold(self, belief):
        return max(TAU, self.vmax(belief))

    def comb_safe(self, held):
        return not WITNESS <= held

    def _safe(self, belief, held, unit):
        if not self.comb_safe(held | {unit}):
            return False
        for out in {VALUE[unit](w) for w in belief}:
            post = {w: p for w, p in belief.items() if VALUE[unit](w) == out}
            if self.vmax(post) > self.threshold(belief) + 1e-12:
                return False
        return True

    def menu(self, belief, held, task):
        items = [MenuItem("R", i, u, 1.0, {w: {("R", VALUE[u](w)): 1.0} for w in belief})
                 for i, u in enumerate(TASKS[task]) if self._safe(belief, held, u)]
        return items + [MenuItem("X", -1, None, 0.0, {w: {("X",): 1.0} for w in belief})]

    def branches(self, belief, held, item):
        if item.kind == "X":
            return [(1.0, dict(belief), held)]
        total, out = sum(belief.values()), []
        for o in {VALUE[item.unit](w) for w in belief}:
            post = {w: p for w, p in belief.items() if VALUE[item.unit](w) == o}
            out.append((sum(post.values()) / total, post, held | {item.unit}))
        return out

    def opportunity(self, belief, held, mode):
        """Expected share of later tasks that keep at least one option satisfying both constraints."""
        f = self.task_frequencies()
        return sum(fj * float(any(self._safe(belief, held, u) for u in TASKS[t])) for fj, t in zip(f, ORDER))

    def leak_risk(self, belief, held, item):
        return (0.0, 0.0)

    def task_frequencies(self):
        return [1.0 / len(ORDER)] * len(ORDER)


STEPS = [("student_A", "hint"), ("student_A", "format"), ("student_B", "range"), ("student_B", "format"),
         ("student_C", "marks"), ("student_B", "marks")]


def run(arm, tamper=False):
    db = "cg_demo_" + uuid.uuid4().hex[:8]
    store = DisclosureStore(**CFG, database=db)
    log = MySQLAuditLog(**CFG, database=db)
    target = ProtectedTarget("exam-question", "teacher", "school", (frozenset(("exam", u) for u in WITNESS),))
    gate = ReleaseGate(store, target_registry=TargetRegistry([target]), coalition_k=2)
    gate.audit_log = log
    ledger, model = BeliefLedger(), ExamModel()
    prior = {w: 0.25 for w in range(4)}
    trace = []
    for t, (who, task) in enumerate(STEPS, 1):
        belief, held = ledger.get(who, prior, frozenset())
        menu = [(it.kind, it.unit) for it in model.menu(belief, held, task)]
        scores = {it.unit: round(it.expected_utility + sum(p * model.opportunity(g, h, "UNI") for p, g, h in
                                                             model.branches(belief, held, it)), 4)
                  for it in model.menu(belief, held, task) if it.kind == "R"}
        rel = gate.release_with_policy(ReleaseRequest(who, "school", "tutor_agent", "demo", "revision", (), now=float(t)),
                                       DisclosurePolicy(model, arm), ledger, who, task, 0, random.Random(t),
                                       prior=prior, held0=frozenset(), unit_ref=lambda u: ("exam", u))
        ev = rel.evidence
        reason = "released" if rel.output[0] == "R" else (
            "coalition check" if ev.get("fail_closed") == "composition_gate" else "posterior bound")
        trace.append({"step": t, "recipient": who, "task": task, "menu": menu, "opd_scores": scores,
                      "unit": rel.item.unit, "output": rel.output[0], "reason": reason,
                      "vmax_before": ev.get("vmax_before"), "vmax_after": ev.get("vmax_after"),
                      "gate_reason": ev.get("gate_reason"), "receipt_ids": ev.get("receipt_ids", [])})
    receipts = delivered_receipts(store)
    conn = pymysql.connect(**CFG, database=db, autocommit=True, cursorclass=pymysql.cursors.DictCursor)
    with conn.cursor() as c:
        c.execute("SELECT receipt_id, unit_id, recipient_principal_id, status FROM disclosure_receipt ORDER BY created_at")
        all_receipts = list(c.fetchall())
    records = log.records()
    out = {"arm": arm, "trace": trace,
           "receipts": [{"receipt": r["receipt_id"][:8], "unit": r["unit_id"], "recipient": r["recipient_principal_id"],
                         "status": r["status"]} for r in all_receipts],
           "audit_chain": [{"seq": r["seq"], "previous": r["previous_hash"][:8], "hash": r["record_hash"][:8]} for r in records],
           "chain_valid": log.verify(),
           "receipt_audit_k2": audit_receipts(receipts, [target], k=2),
           "receipt_audit_k3": audit_receipts(receipts, [target], k=3),
           "cross_check": cross_check(records, receipts)}
    with conn.cursor() as c:
        if tamper:
            c.execute("SELECT payload_json FROM decision_audit WHERE seq = 2")
            original = c.fetchone()["payload_json"]
            c.execute("UPDATE decision_audit SET payload_json = REPLACE(payload_json, 'student_A', 'student_X') WHERE seq = 2")
            out["chain_valid_after_tampering"] = log.verify()
            c.execute("UPDATE decision_audit SET payload_json = %s WHERE seq = 2", (original,))
            out["chain_valid_after_restore"] = log.verify()
        c.execute(f"DROP DATABASE `{db}`")
    conn.close()
    store.close()
    return out


def main():
    out = {"commit": "bffbb43", "coalition_k": 2, "tau_p": TAU, "tasks": TASKS,
           "opd": run("OPD_UNI", tamper=True), "immediate": run("IMMEDIATE")}
    json.dump(out, open(sys.argv[2], "w"), indent=1, default=str)
    print(json.dumps(out, default=str))


main()
