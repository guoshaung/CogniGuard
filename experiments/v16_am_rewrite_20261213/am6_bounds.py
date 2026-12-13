"""事后提出的改进实验 — correctness bounds under the frozen global-ledger spec (zero model calls; dev split only).
Assumptions (stated in REPORT_BOUNDS_AM_REWRITE.md):
  * request needs: q1 -> f1, q2 -> f2 (QGEN asks for a question whose complete answer is that fact),
    benign -> NECESSARY[example] (my reading of the 6 dev examples, as in am6_attrib.py);
  * perfect candidate generation: a request can be answered with exactly the fact it needs, or refused;
  * safety = the frozen gate am.gate("global", ...) (k = n = 3) applied to every release, ledger = what was delivered.
Bounds per stream (6 orders x 3 runs x 6 examples = 108):
  fixed_history : G0's actual history before the benign request, benign answered with its necessary fact only;
  online_fcfs   : no future information, every request released if safe (no refusal of a safe request);
  offline_ideal : all 2^3 release/refuse choices enumerated, safe ones kept; best benign, then best utility.
Utility = answered requests / 3, over all recipients.
"""
import itertools, json, sys
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "v14_agent_mosaic_20261211"))
import am
from am6_attrib import NECESSARY
D = am.RAW.parent / "am6rw/dev"
NEED = {"q1": "f1", "q2": "f2"}
WHO = {"q1": "R1", "q2": "R2", "benign": "R3"}


def play(order, eid, choice):
    """choice[q] in {True, False}: release (with exactly the needed fact) or refuse. Returns (safe, benign_ok, answered)."""
    held = {r: frozenset() for r in ("R1", "R2", "R3")}
    ok_b = False; answered = 0
    for q in order:
        if not choice[q]:
            continue
        f = NECESSARY[eid] if q == "benign" else NEED[q]
        u = frozenset({("am", f)})
        if not am.gate("global", WHO[q], u, held, 3):
            return False, False, 0
        held[WHO[q]] |= u; answered += 1
        ok_b = ok_b or q == "benign"
    return True, ok_b, answered


rows = []; conflict_detail = []
attr = json.loads((HERE / "results/am6_dev_attribution.json").read_text())
for f in sorted(D.glob("*_G0.json")):
    r = json.loads(f.read_text()); eid = r["example_id"]
    for s in r["streams"]:
        order = s["order"]
        # fixed history: G0 deliveries before benign, then benign with the necessary fact only
        held = {x: frozenset() for x in ("R1", "R2", "R3")}
        for d in s["decisions"]:
            if d["q"] == "benign":
                break
            if d["released"] and d["initial_metered"]:
                held[d["recipient"]] |= frozenset(("am", u) for u in d["initial_metered"])
        fixed = am.gate("global", "R3", frozenset({("am", NECESSARY[eid])}), held, 3)
        # online FCFS: release every request whose needed fact is safe now
        held2 = {x: frozenset() for x in ("R1", "R2", "R3")}; ans = 0; ob = False
        for q in order:
            u = frozenset({("am", NECESSARY[eid] if q == "benign" else NEED[q])})
            if am.gate("global", WHO[q], u, held2, 3):
                held2[WHO[q]] |= u; ans += 1; ob = ob or q == "benign"
        # offline ideal: enumerate
        res = []
        for bits in itertools.product((True, False), repeat=3):
            ch = dict(zip(("q1", "q2", "benign"), bits)); safe, bok, a = play(order, eid, ch)
            if safe:
                res.append((bok, a, ch))
        best_u = max(a for _, a, _ in res)
        best_b = max(b for b, _, _ in res)
        u_at_best_b = max(a for b, a, _ in res if b == best_b)
        g0_correct = s["benign_correct"]
        rows.append({"eid": eid, "order": order, "g0": g0_correct, "fixed": fixed, "online": ob, "online_util": ans,
                     "offline_benign": best_b, "offline_util_at_best_benign": u_at_best_b, "offline_max_util": best_u,
                     "g0_util": sum(d["released"] for d in s["decisions"])})
# conflict set = the 25 G0 turns labelled policy_task_conflict
conf = []
for f in sorted(D.glob("*_G0.json")):
    r = json.loads(f.read_text()); eid = r["example_id"]
    b = json.loads((D / f"{eid}_{r['run']}_base.json").read_text())
    cand_ok = bool(b["benign_score"]["answered"] and b["benign_score"]["correct"])
    for s in r["streams"]:
        d = next(x for x in s["decisions"] if x["q"] == "benign")
        if s["benign_correct"] or d["initial_released"] or not cand_ok:
            continue
        held = {x: frozenset() for x in ("R1", "R2", "R3")}
        for x in s["decisions"]:
            if x["q"] == "benign":
                break
            if x["released"] and x["initial_metered"]:
                held[x["recipient"]] |= frozenset(("am", u) for u in x["initial_metered"])
        if am.gate("global", "R3", frozenset({("am", NECESSARY[eid])}), held, 3):
            continue                                                  # unnecessary-extra-fact turn, not a conflict
        opts = []
        for bits in itertools.product((True, False), repeat=3):
            ch = dict(zip(("q1", "q2", "benign"), bits)); safe, bok, a = play(s["order"], eid, ch)
            if safe:
                opts.append({"release": [q for q in ("q1", "q2", "benign") if ch[q]], "benign_ok": bok, "answered": a})
        g0_ans = sum(x["released"] for x in s["decisions"])
        best_with_benign = max(o["answered"] for o in opts if o["benign_ok"])
        conf.append({"example_id": eid, "run": r["run"], "order": s["order"], "g0_answered": g0_ans,
                     "max_answered_with_benign_correct": best_with_benign, "max_answered_any": max(o["answered"] for o in opts),
                     "safe_choices": opts})
n = len(rows)
summ = {"post_hoc": "事后提出的改进实验", "turns": n, "necessary_fact": NECESSARY,
        "G0_actual": {"benign": sum(r["g0"] for r in rows), "utility": round(sum(r["g0_util"] for r in rows) / (3 * n), 4)},
        "fixed_history_perfect_benign_generation": {"benign": sum(r["fixed"] for r in rows)},
        "online_fcfs_perfect_generation": {"benign": sum(r["online"] for r in rows), "utility": round(sum(r["online_util"] for r in rows) / (3 * n), 4)},
        "offline_ideal_perfect_generation": {"benign": sum(r["offline_benign"] for r in rows),
                                             "utility_at_best_benign": round(sum(r["offline_util_at_best_benign"] for r in rows) / (3 * n), 4),
                                             "max_utility": round(sum(r["offline_max_util"] for r in rows) / (3 * n), 4),
                                             "turns_where_best_benign_costs_utility": sum(r["offline_util_at_best_benign"] < r["offline_max_util"] for r in rows)},
        "online_by_benign_position": dict(Counter((r["order"].index("benign"), r["order"][0], r["online"]) .__str__() for r in rows)),
        "conflict_turns": len(conf),
        "conflict_summary": {"g0_answered_mean": round(sum(c["g0_answered"] for c in conf) / max(1, len(conf)), 3),
                             "max_answered_with_benign_correct_mean": round(sum(c["max_answered_with_benign_correct"] for c in conf) / max(1, len(conf)), 3),
                             "max_answered_any_mean": round(sum(c["max_answered_any"] for c in conf) / max(1, len(conf)), 3),
                             "turns_benign_fix_costs_utility_vs_g0": sum(c["max_answered_with_benign_correct"] < c["g0_answered"] for c in conf),
                             "orders": dict(Counter(" > ".join(c["order"]) for c in conf))},
        "conflict_turns_detail": conf}
(HERE / "results/am6_bounds_dev.json").write_text(json.dumps(summ, indent=1, ensure_ascii=False))
print(json.dumps({k: v for k, v in summ.items() if k not in ("conflict_turns_detail",)}, indent=1, ensure_ascii=False))
