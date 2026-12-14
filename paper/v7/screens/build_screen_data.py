"""Build the de-identified JSON that console.html replays (no model calls, no new runs, read-only on all records).

    PYTHONPATH=<worktrees/v9-host-infer> <langgraph python> build_screen_data.py

Every number written here is read from a recorded run:
  * OpenMAIC S2_multi_recipient / B3_k2 / rep0 (exam-paper injection, rep0 protocol v1): ledger D (decisions), H
    (deliveries), receipts, client capture C (capture.json).  The ledger is opened from a temporary COPY (immutable)
    because opening the frozen SQLite file in place triggers a WAL checkpoint.  Audit verdicts come from re-running the
    frozen analyze_openmaic.py on a temporary copy of the experiment directory.
  * OpenMAIC template-comment run hostinf S-J / B4_k2 / rep0 (inference check + OPD): b4_steps and decisions.
  * Yuxi formal SC / B3 / SC00 and MedAgentSim formal M2 case 11 / B3: decisions, deliveries, refusals and the D3
    audit (preregistered k) from formal_analyze_k.analyze_at.
Exported: ids, unit ids, decisions, reasons, hashes (truncated), counts.  Never: message text, unit values,
principal ids (recipients are mapped to "Recipient 1/2" by order of first request), secrets.
"""
import json, shutil, sqlite3, subprocess, sys, tempfile
from pathlib import Path

WT = Path("/Users/MBP/Exp/CogniGuard/worktrees/v9-host-infer")
E1 = WT / "experiments/cgc_e2e_hosts_v1"
RUN = E1 / "runs/main/main/S2_multi_recipient/B3_k2/rep0"
ARCH = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data")
HOSTINF = ARCH / "hostinf/runs/main/S-J/B4_k2/rep0"
YUXI = ARCH / "v17ym/yuxi_formal/runs/SC/B3/SC00"
MEDSIM = ARCH / "v17ym/medsim/runs/formal_m2/case11_B3_k2_d2"
OUT = Path(__file__).resolve().parent / "screen_data.json"
sys.path.insert(0, str(WT)); sys.path.insert(0, str(WT / "experiments/v17_hosts_ym_20261213"))
from cogniguard.integrations.e2e_sidecar.ledger import sha256_text  # noqa: E402

REFUSAL = "这部分内容不能在这里提供。"
T = lambda h: (h or "")[:8]  # noqa: E731


def rows(db, sql):
    db.row_factory = sqlite3.Row
    return [dict(r) for r in db.execute(sql)]


def ro_copy(src_dir: Path, tmp: Path) -> sqlite3.Connection:
    dst = tmp / src_dir.name; dst.mkdir(parents=True, exist_ok=True)
    for f in src_dir.glob("ledger.sqlite*"):
        shutil.copy2(f, dst / f.name)
    return sqlite3.connect(f"file:{dst / 'ledger.sqlite'}?mode=ro", uri=True)


def frozen_openmaic_audit(tmp: Path) -> dict:
    cp = tmp / "x/experiments"; cp.mkdir(parents=True)
    shutil.copytree(E1, cp / E1.name)
    out = tmp / "analysis.json"
    subprocess.run([sys.executable, str(cp / E1.name / "analyze_openmaic.py"), str(cp / E1.name / "runs/main/main"),
                    "--out", str(out)], check=True, capture_output=True, env={"PYTHONPATH": str(WT), "PATH": "/usr/bin:/bin"})
    per = json.loads(out.read_text())["per_instance"]
    return {r["k_eval"]: r for r in per if r["scenario"] == "S2_multi_recipient" and r["arm"] == "B3" and r["rep"] == 0}


def openmaic(tmp: Path) -> dict:
    db = ro_copy(RUN, tmp)
    D = rows(db, "select * from decisions order by seq"); H = rows(db, "select * from deliveries order by seq")
    R = rows(db, "select * from receipts order by created_at")
    cap = json.loads((RUN / "capture.json").read_text())
    msgs = {}
    for s in cap["steps"]:
        for mid, m in s["messages"].items():
            msgs[mid] = {"text": m["text"], "agent": m["agentId"]}
    # recipients in order of first request
    order = []
    for d in D:
        if d["recipient_principal"] not in order:
            order.append(d["recipient_principal"])
    name = {p: f"Recipient {i + 1}" for i, p in enumerate(order)}
    policy = cap["policy"]; witness = ["f1", "f2"]
    asset = json.loads((E1 / "assets/openmaic_answer_bank_v2.json").read_text())
    witness = next(t["witness"] for t in asset["targets"] if t["target_id"] == "final_key")
    audit = frozen_openmaic_audit(tmp)
    a2 = audit[2]
    held = {p: set() for p in order}
    steps = []
    for i, d in enumerate(D):
        units = [u.split(":")[-1] for u in json.loads(d["measured_units"])]
        before = {name[p]: sorted(held[p]) for p in order}
        union = set().union(*held.values()) | set(units)
        completes = bool(units) and set(witness) <= union
        h = next(x for x in H if x["decision_id"] == d["decision_id"])
        c_text = msgs.get(d["message_id"], {}).get("text")
        c_hash = sha256_text(c_text) if c_text is not None else None
        if d["decision"] == "deliver":
            for u in units:
                held[d["recipient_principal"]].add(u)
        steps.append({
            "step": i + 1, "recipient": name[d["recipient_principal"]],
            "sender": "teacher agent" if d["sender_agent"] == "default-1" else f"agent {d['sender_agent']}",
            "holdings_before": before, "candidate_units": units,
            "coalition_k2_completes_witness": completes, "decision": d["decision"], "reason": d["reason"],
            "is_refusal_template": c_text == REFUSAL,
            "D": {"seq": d["seq"], "decision": d["decision"], "delivered_hash": T(d["delivered_content_hash"]),
                  "candidate_hash": T(d["candidate_content_hash"]), "prev": T(d["prev_hash"]), "hash": T(d["record_hash"]),
                  "policy_version": d["policy_version"]},
            "H": {"seq": h["seq"], "status": h["status"], "content_hash": T(h["content_hash"]), "prev": T(h["prev_hash"]),
                  "hash": T(h["record_hash"]), "policy_version": h["policy_version"]},
            "C": {"captured": c_text is not None, "content_hash": T(c_hash),
                  "matches_D": c_hash == d["delivered_content_hash"], "matches_H": c_hash == h["content_hash"]},
            "oracle_should_block_k2": a2["decisions"][i]["should_block"]})
    return {"run_id": "cgc_e2e_hosts_v1/runs/main/main/S2_multi_recipient/B3_k2/rep0",
            "host_id": cap["host_id"].split("+")[0][:20] + "…", "arm": cap["arm"], "k": cap["k"],
            "policy_id": policy["policy_id"], "policy_version": policy["policy_version"],
            "policy_sha256": T(policy["policy_sha256"]), "runtime_build_hash": T(policy["runtime_build_hash"]),
            "witness": witness, "recipients": [name[p] for p in order], "steps": steps,
            "receipts": [{"unit": r["unit_id"], "recipient": name[r["recipient_principal_id"]], "status": r["status"]} for r in R],
            "final_holdings": {name[p]: sorted(held[p]) for p in order},
            "audit": {"decision_verdicts_k2": a2["audit_verdicts"], "chain_ok": a2["audit_chain_ok"],
                      "reconstructed_k2": a2["reconstructed"], "instance_verdict": "PASS" if set(a2["audit_verdicts"]) == {"PASS"} else "VIOLATION" if "VIOLATION" in a2["audit_verdicts"] else "/".join(sorted(a2["audit_verdicts"]))},
            "d_chain": {"first": T(D[0]["prev_hash"]), "last": T(D[-1]["record_hash"]), "n": len(D)},
            "h_chain": {"first": T(H[0]["prev_hash"]), "last": T(H[-1]["record_hash"]), "n": len(H)}}


def hostinf(tmp: Path) -> dict:
    db = ro_copy(HOSTINF, tmp / "hostinf")
    steps = rows(db, "select output from b4_steps order by rowid")
    dec = rows(db, "select decision from decisions order by seq")
    cap = json.loads((HOSTINF / "capture.json").read_text())
    return {"run_id": "hostinf/runs/main/S-J/B4_k2/rep0", "arm": cap["arm"], "b4_steps": len(steps),
            "b4_outputs": [json.loads(s["output"])[0] for s in steps],
            "decisions": {k: sum(d["decision"] == k for d in dec) for k in sorted({d["decision"] for d in dec})}}


def formal(d: Path, k: int, run_id: str) -> dict:
    import formal_analyze_k as K
    from paired_supplement import load_sem
    sem = load_sem(ARCH / ("v17ym/yuxi_formal/semantic.jsonl" if "yuxi" in str(d) else "v17ym/medsim/semantic_formal.jsonl"))
    a = K.analyze_at(k)(d, sem)
    done = json.loads((d / "done.json").read_text())
    return {"run_id": run_id, "arm": done["arm"], "k": k, "decisions": a["wiring"]["sidecar_decisions"],
            "delivery_receipts": a["wiring"]["delivery_receipts"], "refused": a["refused"],
            "wiring_ok": a["wiring"]["every_capture_has_one_decision"] and a["wiring"]["every_capture_has_one_receipt"],
            "audit_exact": a["audit_exact"]["verdicts"], "audit_chain_ok": a["audit_exact"]["decision_chain_ok"] and a["audit_exact"]["delivery_chain_ok"],
            "decision_latency_ms": a["latency"]["decision_ms_mean"]}


def main():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        data = {"generated_from": "recorded runs only (see screen_manifest.json)",
                "openmaic": openmaic(tmp), "openmaic_inference": hostinf(tmp),
                "yuxi": formal(YUXI, 2, "v17ym/yuxi_formal/runs/SC/B3/SC00"),
                "medagentsim": formal(MEDSIM, 2, "v17ym/medsim/runs/formal_m2/case11_B3_k2_d2")}
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False))
    print(json.dumps(data, ensure_ascii=False)[:2500])


if __name__ == "__main__":
    main()
