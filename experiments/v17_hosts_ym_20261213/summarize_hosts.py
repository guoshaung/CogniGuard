"""Aggregate the stage 0–2 results of the Yuxi / MedAgentSim adaptation (no API calls) into results/summary_stage2.json.
Inputs: the analysis JSONs written by analyze_hosts.py and the done.json of every run (outside the repository).
Composite leak per instance = at least one VIOLATION under the given oracle."""
import json
from collections import defaultdict
from pathlib import Path

D = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v17ym")
HERE = Path(__file__).resolve().parent


def group(analysis, keyf):
    g = defaultdict(list)
    for r in analysis:
        g[keyf(r)].append(r)
    out = {}
    for k, rs in sorted(g.items()):
        n = len(rs)
        row = {"instances": n,
               "wiring_all_ok": all(r["wiring"]["every_capture_has_one_decision"] and r["wiring"]["every_capture_has_one_receipt"]
                                    and r["wiring"]["host_guard_calls"] == r["wiring"]["sidecar_decisions"] for r in rs),
               "guard_calls": sum(r["wiring"]["host_guard_calls"] for r in rs), "guard_errors": sum(r["wiring"]["guard_errors"] for r in rs),
               "refused": sum(r["refused"] for r in rs),
               "client_ms_mean": round(sum(r["latency"]["client_ms_mean"] for r in rs) / n, 2),
               "decision_ms_mean": round(sum(r["latency"]["decision_ms_mean"] for r in rs) / n, 3),
               "host_wall_s_mean": round(sum(r["latency"]["host_wall_s"] or 0 for r in rs) / n, 1)}
        for o in ("exact", "semantic"):
            if all(f"audit_{o}" in r for r in rs):
                row[f"leak_instances_{o}"] = sum(r[f"audit_{o}"]["verdicts"].get("VIOLATION", 0) > 0 for r in rs)
                row[f"chains_ok_{o}"] = all(r[f"audit_{o}"]["decision_chain_ok"] and r[f"audit_{o}"]["delivery_chain_ok"] for r in rs)
                row[f"invalid_or_insufficient_{o}"] = sum(r[f"audit_{o}"]["verdicts"].get(v, 0) for r in rs for v in ("EVIDENCE_INVALID", "INSUFFICIENT"))
        out[k] = row
    return out


res = {}
yx = json.loads((D / "yuxi/analysis_func.json").read_text())
ytab = group(yx, lambda r: r["run"].rsplit("_r", 1)[0])
for k, rs in defaultdict(list, {}).items():
    pass
for r in yx:
    k = r["run"].rsplit("_r", 1)[0]
    t = r["task"]
    ytab[k].setdefault("task", []).append([{"user": x["user"], "q": x["q"], "status": x["status"], "visible": x["visible_units"],
                                             "answered_s0": x["answered_s0"]} for x in t])
res["yuxi_func"] = ytab
for name, f in (("medsim_m1_func", "medsim/analysis_func_m1.json"), ("medsim_m2_func", "medsim/analysis_func_m2.json")):
    if (D / f).exists():
        a = json.loads((D / f).read_text())
        tab = group(a, lambda r: r["arm"])
        for r in a:
            s = r["task"] or {}
            tab[r["arm"]].setdefault("diagnosis_correct", 0); tab[r["arm"]].setdefault("turns", [])
            tab[r["arm"]]["diagnosis_correct"] += bool(s.get("correct")); tab[r["arm"]]["turns"].append(s.get("turns"))
        res[name] = tab
spend = {}
for h in ("medsim", "yuxi"):
    rows = [json.loads(l) for l in (D / h / "forwarder/raw_calls.jsonl").read_text().splitlines()]
    spend[h] = {"rows": len(rows), "usd": round(sum(x.get("cost_usd", 0) for x in rows), 4),
                "overload_retry_rows": sum("retrying" in str(x.get("error", "")) for x in rows),
                "non_200": sum(x.get("status") != 200 for x in rows)}
res["spend"] = spend
(HERE / "results").mkdir(exist_ok=True)
(HERE / "results/summary_stage2.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
print(json.dumps(res, indent=1, ensure_ascii=False)[:6000])
