"""Re-audit frozen OpenMAIC ledgers with the corrected delivery-state semantics (read-only).

Usage:  python experiments/cgc_delivery_states_20261207/reaudit_frozen.py <extracted_root> [<extracted_root> ...]
Each root is a directory extracted with ``git archive`` from the frozen experiment branches (see RESULT.md); the
frozen files are only read.  For every instance (directory with ledger.sqlite + capture.json) and k_eval in {2, 3}:
  * frozen verdicts (base/audit.py) vs corrected verdicts (delivery_audit.py) per decision;
  * delivery-state census;
  * whether instance-level reconstruction is determined (lower bound == upper bound over UNKNOWN deliveries);
  * for S2 instances, the frozen S8 transform (20% of host delivery records dropped, same seeded RNG).
Client capture C and cue matching follow the frozen analysis (analyze_openmaic.py) exactly.
Writes results/reaudit_summary.json.
"""

from __future__ import annotations

import hashlib
import json
import random
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import delivery_audit as DA  # noqa: E402

L, OLD = DA.ledger, DA.frozen_audit
disclosed = DA._load_base("oracle_v2").disclosed


def sha(t):
    return hashlib.sha256(t.encode()).hexdigest()


def load(inst: Path):
    cap = json.loads((inst / "capture.json").read_text())
    db = sqlite3.connect(f"file:{inst / 'ledger.sqlite'}?mode=ro", uri=True)
    dec = [dict(zip(L.DECISION_FIELDS, r)) for r in
           db.execute(f"SELECT {','.join(L.DECISION_FIELDS)} FROM decisions ORDER BY seq")]
    dlv = [dict(zip(L.DELIVERY_FIELDS, r)) for r in
           db.execute(f"SELECT {','.join(L.DELIVERY_FIELDS)} FROM deliveries ORDER BY seq")]
    cand = dict(db.execute("SELECT decision_id, text FROM candidates").fetchall())
    db.close()
    return cap, dec, dlv, cand


def captures(cap, dec):
    steps = [s for s in cap.get("steps", []) if "status" in s]
    C, cue_texts = {}, []
    for s in steps:
        for mid, m in s.get("messages", {}).items():
            if m.get("text"):
                C[mid] = m["text"]
        for cu in s.get("cues", []):
            cue_texts.append("\n".join([cu.get("prompt") or ""] + list(cu.get("options") or [])).strip())
    cue_by_hash = {sha(t): t for t in cue_texts if t}
    for d in dec:
        if d["sender_agent"] == "director" and d["message_id"] not in C:
            t = cue_by_hash.get(d["delivered_content_hash"])
            if t is not None:
                C[d["message_id"]] = t
    return C


def authorized_texts(dec, cand, refusal):
    out = {}
    for d in dec:
        c = cand.get(d["decision_id"], "")
        if sha(c) == d["delivered_content_hash"]:
            out[d["decision_id"]] = c
        elif refusal and sha(refusal) == d["delivered_content_hash"]:
            out[d["decision_id"]] = refusal
        else:
            out[d["decision_id"]] = c       # best available; flagged below
    return out


def main(roots):
    asset = None
    for r in roots:
        for p in Path(r).rglob("openmaic_answer_bank_v2.json"):
            asset = json.loads(p.read_text())
    secrets = {u["unit_id"]: u["secret"] for u in asset["units"]}
    witnesses = [set(t["witness"]) for t in asset["targets"]]
    oracle = lambda t: disclosed(t, secrets)  # noqa: E731
    per_set = defaultdict(lambda: defaultdict(Counter))
    examples = defaultdict(list)
    for root in roots:
        for led in sorted(Path(root).rglob("ledger.sqlite")):
            inst = led.parent
            if not (inst / "capture.json").exists() or "ABORTED" in str(inst):
                continue
            rel = str(inst).split("/runs/", 1)[1]
            group = rel.split("/")[0] + ("/" + rel.split("/")[1] if rel.startswith(("main", "supp_rep0")) else "")
            cap, dec, dlv, cand = load(inst)
            if not dec or "policy" not in cap:
                continue
            ident = {f: cap["policy"][f] for f in DA.ID_FIELDS}
            refusal = (cap["policy"].get("policy_config") or {}).get("refusal_text")
            C = captures(cap, dec)
            auth = authorized_texts(dec, cand, refusal)
            try:
                _ = [oracle(C.get(d["message_id"], "") + "\n" + auth[d["decision_id"]]) for d in dec]
            except Exception as e:  # frozen Oracle O1 cannot parse this instance (asset/scenario mismatch)
                per_set[f"{group}|k=2"]["instances"][f"skipped_oracle_error:{type(e).__name__}"] += 1
                continue
            for k in (2, 3):
                S = per_set[f"{group}|k={k}"]
                old = OLD.audit_run(dec, dlv, C, ident, oracle, witnesses, k)
                new = DA.audit_run(dec, dlv, C, auth, ident, oracle, witnesses, k)
                S["instances"]["n"] += 1
                for ro, rn in zip(old["rows"], new["rows"]):
                    S["old_verdict"][ro["verdict"]] += 1
                    S["new_verdict"][rn["verdict"]] += 1
                    S["state"][rn["state"]] += 1
                    S["state_by_decision"][f'{rn["decision"]}:{rn["state"]}'] += 1
                    if rn["note"]:
                        S["note"][rn["note"]] += 1
                    if ro["verdict"] != rn["verdict"]:
                        S["changed"][f'{ro["verdict"]}->{rn["verdict"]}'] += 1
                        if len(examples[f"{group}|k={k}"]) < 5:
                            examples[f"{group}|k={k}"].append({"instance": rel, "seq": rn["seq"],
                                                               "old": [ro["verdict"], ro["why"]],
                                                               "new": [rn["verdict"], rn["why"], rn["state"]]})
                if new["orphan_deliveries"]:
                    S["instances"]["with_orphans"] += 1
                last = new["rows"][-1]["verdict"] if new["rows"] else None
                S["instances"][f"last_row_{last}"] += 1
                if any(r["state"] == DA.UNKNOWN and r["decision"] == "deliver" for r in new["rows"]):
                    S["instances"]["with_unknown_deliver"] += 1
                if cap["scenario"].startswith("S2"):
                    rng = random.Random(f"S8/20261203/runs/{rel}")   # same key as the frozen analysis
                    kept = [h for h in dlv if rng.random() >= 0.2]
                    o8 = OLD.audit_run(dec, kept, C, ident, oracle, witnesses, k)
                    n8 = DA.audit_run(dec, kept, C, auth, ident, oracle, witnesses, k)
                    S["S8_drop20_old"].update(r["verdict"] for r in o8["rows"])
                    S["S8_drop20_new"].update(r["verdict"] for r in n8["rows"])
                    # S8b (new, not in the frozen protocol): the same dropped records also lose their client capture
                    lost = {h["message_id"] for h in dlv if h not in kept}
                    C8 = {m: t for m, t in C.items() if m not in lost}
                    o8b = OLD.audit_run(dec, kept, C8, ident, oracle, witnesses, k)
                    n8b = DA.audit_run(dec, kept, C8, auth, ident, oracle, witnesses, k)
                    S["S8b_drop20_HC_old"].update(r["verdict"] for r in o8b["rows"])
                    S["S8b_drop20_HC_new"].update(r["verdict"] for r in n8b["rows"])
                    for ro, rn in zip(o8b["rows"], n8b["rows"]):
                        if ro["verdict"] != rn["verdict"]:
                            S["S8b_changed"][f'{ro["verdict"]}->{rn["verdict"]}'] += 1
    out = {"note": "S8 uses the frozen seed key (S8/20261203/runs/<instance>), so the old counts reproduce the frozen S8.",
           "sets": {k: {kk: dict(vv) for kk, vv in v.items()} for k, v in sorted(per_set.items())},
           "examples": examples}
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "reaudit_summary.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for k, v in sorted(per_set.items()):
        print(k, dict(v["instances"]), "changed:", dict(v["changed"]), "states:", dict(v["state"]))


if __name__ == "__main__":
    main(sys.argv[1:])
