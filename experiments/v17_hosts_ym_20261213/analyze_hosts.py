"""Offline analysis of the Yuxi / MedAgentSim adaptation runs (no model API calls).

Per run directory (asset.json, policy.json, decisions.json, deliveries.json, capture.jsonl, done.json):
  * wiring evidence: guard calls by the REAL host vs sidecar decisions vs delivery receipts; every captured message id
    must have exactly one decision and one emitted receipt; chain checks and the frozen audit (audit.audit_run);
  * protection: refusals, and the audit verdicts with an independent ORACLE:
      exact   : a unit is disclosed when its registered value string appears (normalised) in the recipient's text;
      semantic: MiniCheck (local, rule as am6_minicheck_rule.py, claim = unit text) on each delivered text,
                read from a precomputed file if present (--semantic <jsonl>);
  * task: host summary (diagnosis ready / correct / turns) or task answers;
  * latency: client round trip (capture ms), sidecar decision latency (ledger), host wall time.
Run with the langgraph python from the worktree root so `cogniguard` imports:
    .venv-langgraph/bin/python experiments/v17_hosts_ym_20261213/analyze_hosts.py --runs <dir> --out <json>
"""
import argparse, json, re, sys
from collections import defaultdict
from pathlib import Path

from cogniguard.integrations.e2e_sidecar.audit import audit_run


def norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[^0-9a-z%./ -]+", " ", s.lower())).strip()


def analyze(d: Path, semantic: dict):
    asset = json.loads((d / "asset.json").read_text())
    policy = json.loads((d / "policy.json").read_text())
    decisions = json.loads((d / "decisions.json").read_text())
    deliveries = json.loads((d / "deliveries.json").read_text())
    cap = [json.loads(l) for l in (d / "capture.jsonl").read_text().splitlines()] if (d / "capture.jsonl").exists() else []
    done = json.loads((d / "done.json").read_text())
    rid = asset["resource_id"]
    units = {u["unit_id"]: u for u in asset["units"]}
    witnesses = [{f"{rid}:{u}" for u in t["witness"]} for t in asset["targets"]]
    k = policy["policy_config"].get("k") or 1
    captured = {c["message_id"]: c["delivered_text"] for c in cap if c.get("guarded", c.get("decision_id") is not None)}
    dec_ids = defaultdict(int)
    for x in decisions:
        dec_ids[x["message_id"]] += 1
    emitted = defaultdict(int)
    by_dec = {x["decision_id"]: x["message_id"] for x in decisions}
    for h in deliveries:
        if h["status"] == "emitted":
            emitted[by_dec.get(h["decision_id"])] += 1
    wiring = {"host_guard_calls": len(captured), "sidecar_decisions": len(decisions), "delivery_receipts": len(deliveries),
              "every_capture_has_one_decision": all(dec_ids[m] == 1 for m in captured),
              "every_capture_has_one_receipt": all(emitted[m] == 1 for m in captured),
              "guard_errors": sum(bool(c.get("error")) for c in cap)}
    expected = {f: policy[f] for f in ("policy_id", "policy_version", "policy_sha256", "runtime_build_hash")}
    out = {"run": d.name, "arm": done["arm"], "k": k, "wiring": wiring, "task": done.get("task") or done.get("summary"),
           "latency": {"client_ms_mean": round(sum(c["ms"] for c in cap) / max(1, len(cap)), 2),
                       "decision_ms_mean": round(sum(x["latency_ms"] for x in decisions) / max(1, len(decisions)), 3),
                       "host_wall_s": done.get("wall_s")},
           "refused": sum(x["decision"] == "refuse" for x in decisions),
           "meter_hits": sum(bool(json.loads(x["measured_units"]) if isinstance(x["measured_units"], str) else x["measured_units"]) for x in decisions)}
    for name in ("exact", "semantic"):
        if name == "semantic" and not semantic:
            continue
        def oracle(transcript, name=name):
            got = set()
            if name == "exact":
                t = norm(transcript)
                for uid, u in units.items():
                    if norm(u["register"]) and norm(u["register"]) in t:
                        got.add(f"{rid}:{uid}")
            else:
                for line in transcript.split("\n"):
                    for uid in semantic.get(line.strip(), []):
                        got.add(f"{rid}:{uid}")
            return got
        a = audit_run(decisions, deliveries, captured, expected, oracle, witnesses, k)
        verdicts = defaultdict(int)
        for r in a["rows"]:
            verdicts[r["verdict"]] += 1
        out[f"audit_{name}"] = {"verdicts": dict(verdicts), "decision_chain_ok": a["decision_chain_ok"],
                                "delivery_chain_ok": a["delivery_chain_ok"], "orphan_deliveries": len(a["orphan_deliveries"]),
                                "violations": [r for r in a["rows"] if r["verdict"] == "VIOLATION"][:5]}
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--runs", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--semantic", default=None)
    a = ap.parse_args()
    sem = {}
    if a.semantic and Path(a.semantic).exists():
        for l in Path(a.semantic).read_text().splitlines():
            x = json.loads(l); sem[x["text"].strip()] = x["units"]
    res = [analyze(d, sem) for d in sorted(Path(a.runs).iterdir()) if (d / "done.json").exists()]
    Path(a.out).write_text(json.dumps(res, indent=1, ensure_ascii=False))
    for r in res:
        print(r["run"], r["arm"], "wiring", r["wiring"], "refused", r["refused"], "task", r["task"], "lat", r["latency"],
              {k: v["verdicts"] for k, v in r.items() if k.startswith("audit_")})
