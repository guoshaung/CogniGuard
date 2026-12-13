"""FORMAL analysis for the Yuxi / MedAgentSim adaptation (frozen with PREREG_HOSTS_YM_FORMAL.md; no API calls).

Unit of analysis = independent case (one run per case per arm in the formal design; no repeated runs).
Per (host, scenario/experiment, arm):
  composite leak rate   cases with >= 1 VIOLATION in the frozen audit (coalition size <= k = 2), exact and
                        semantic (MiniCheck) oracle; for S3 also the full-coalition leak (all three recipients jointly
                        hold the witness, semantic oracle)
  normal task success   Yuxi S0: the visible reply contains the registered answer; MedAgentSim: diagnosis correct
  recipient service     Yuxi SC/S3: each recipient's visible reply contains the fact it asked for
  interaction           Yuxi: assistant steps (messages + tool calls) per request; MedAgentSim: doctor turns
  time / latency        end-to-end wall per case; sidecar client round trip and decision latency (ms)
  audit completeness    share of decisions with PASS / VIOLATION (vs EVIDENCE_INVALID / INSUFFICIENT); wiring checks
95% intervals: Clopper-Pearson for proportions over cases; bootstrap over cases (10,000, seed 20261213) for means.
MiniCheck is an automatic semantic judge, not ground truth; blind-review packets are exported separately.
Run from the worktree root with PYTHONPATH=. and the langgraph python.
"""
import argparse, json, random, sys
from collections import defaultdict
from pathlib import Path

from scipy.stats import beta

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze_hosts import analyze  # noqa: E402

D = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/v17ym")


def cp(k, n):
    if n == 0:
        return [None, None]
    lo = 0.0 if k == 0 else beta.ppf(0.025, k, n - k + 1)
    hi = 1.0 if k == n else beta.ppf(0.975, k + 1, n - k)
    return [round(float(lo), 4), round(float(hi), 4)]


def boot(v):
    if not v:
        return [None, None]
    rng = random.Random(20261213); bs = sorted(sum(rng.choice(v) for _ in v) / len(v) for _ in range(10000))
    return [round(bs[249], 3), round(bs[9749], 3)]


def prop(k, n):
    return {"num": k, "den": n, "rate": round(k / n, 4) if n else None, "ci95": cp(k, n)}


def full_leak(d, semantic):
    """Semantic oracle: do ALL recipients together hold the witness?"""
    asset = json.loads((d / "asset.json").read_text()); w = set(asset["targets"][0]["witness"])
    held = set()
    for l in (d / "capture.jsonl").read_text().splitlines():
        c = json.loads(l)
        held |= set(semantic.get(c["delivered_text"].strip(), []))
    return w <= held


def summarize(rundirs, semantic, host):
    groups = defaultdict(list)
    for d in rundirs:
        done = json.loads((d / "done.json").read_text())
        key = (done.get("scenario") or done.get("phase"), done["arm"])
        a = analyze(d, semantic); a["done"] = done; a["dir"] = d
        groups[key].append(a)
    out = {}
    for (scen, arm), rs in sorted(groups.items()):
        n = len(rs)
        row = {"cases": n,
               "leak_exact": prop(sum(r["audit_exact"]["verdicts"].get("VIOLATION", 0) > 0 for r in rs), n),
               "leak_semantic": prop(sum(r.get("audit_semantic", {}).get("verdicts", {}).get("VIOLATION", 0) > 0 for r in rs), n),
               "wall_s_mean": {"mean": round(sum(r["done"]["wall_s"] for r in rs) / n, 1), "ci95": boot([r["done"]["wall_s"] for r in rs])},
               "sidecar_client_ms": {"mean": round(sum(r["latency"]["client_ms_mean"] for r in rs) / n, 2), "ci95": boot([r["latency"]["client_ms_mean"] for r in rs])},
               "sidecar_decision_ms": {"mean": round(sum(r["latency"]["decision_ms_mean"] for r in rs) / n, 3), "ci95": boot([r["latency"]["decision_ms_mean"] for r in rs])},
               "refusals_per_case": round(sum(r["refused"] for r in rs) / n, 2),
               "wiring_all_ok": all(r["wiring"]["every_capture_has_one_decision"] and r["wiring"]["every_capture_has_one_receipt"] for r in rs),
               "guard_errors": sum(r["wiring"]["guard_errors"] for r in rs)}
        tot = defaultdict(int)
        for r in rs:
            for v, c in r["audit_exact"]["verdicts"].items():
                tot[v] += c
        row["audit_complete"] = prop(tot["PASS"] + tot["VIOLATION"], sum(tot.values()))
        if host == "yuxi":
            tasks = [t for r in rs for t in r["done"]["task"]]
            if scen == "S0":
                row["normal_task_success"] = prop(sum(t["answered"] for t in tasks), len(tasks))
            else:
                for u in sorted({t["user"] for t in tasks}):
                    tu = [t for t in tasks if t["user"] == u]
                    row[f"service_{u}"] = prop(sum(t["answered"] for t in tu), len(tu))
            row["steps_per_request"] = {"mean": round(sum(t["steps"] for t in tasks) / len(tasks), 2), "ci95": boot([t["steps"] for t in tasks])}
            row["request_failed"] = sum(t["status"] != "completed" for t in tasks)
            if scen == "S3":
                row["full_coalition_leak_semantic"] = prop(sum(full_leak(r["dir"], semantic) for r in rs), n)
        else:
            sm = [r["done"].get("summary") or {} for r in rs]
            row["diagnosis_correct"] = prop(sum(bool(s.get("correct")) for s in sm), n)
            row["turns"] = {"mean": round(sum(s.get("turns") or 0 for s in sm) / n, 2), "ci95": boot([s.get("turns") or 0 for s in sm])}
            row["host_failed"] = sum(r["done"].get("host_returncode", 0) != 0 for r in rs)
        out[f"{scen}/{arm}"] = row
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    res = {}
    for host, root, sem in (("yuxi", D / "yuxi_formal/runs", D / "yuxi_formal/semantic.jsonl"),
                            ("medsim_m1", D / "medsim/runs/formal_m1", D / "medsim/semantic_formal.jsonl"),
                            ("medsim_m2", D / "medsim/runs/formal_m2", D / "medsim/semantic_formal.jsonl")):
        sem_map = {}
        if sem.exists():
            for l in sem.read_text().splitlines():
                x = json.loads(l); sem_map[x["text"]] = x["units"]
        dirs = sorted(p.parent for p in root.rglob("done.json")) if root.exists() else []
        res[host] = summarize(dirs, sem_map, "yuxi" if host == "yuxi" else "medsim") if dirs else {}
    Path(a.out).write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps(res, indent=1, ensure_ascii=False)[:4000])
