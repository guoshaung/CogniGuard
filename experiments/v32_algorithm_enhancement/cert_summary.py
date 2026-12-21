"""summary of results/dual_audit/*.jsonl -> results/dual_audit_summary.json"""
import json, glob, collections
from pathlib import Path
HERE = Path(__file__).resolve().parent
out = {}
for kind in ("A1J", "A1K"):
    recs = []
    for f in sorted(glob.glob(str(HERE / "results" / "dual_audit" / f"{kind}_*.jsonl"))):
        st = f.split("_")[-1].replace(".jsonl", "")
        for l in open(f):
            r = json.loads(l)
            if "category" in r:
                r["stratum"] = st
                recs.append(r)
    cat = collections.Counter(r["category"] for r in recs)
    sub = collections.Counter((r["category"], "replaced" if r["replaced"] else "astar", r.get("proof"),
                               (r.get("dual_detail") or {}).get("mode")) for r in recs)
    app = [r for r in recs if r["category"] != "NA"]
    wtot = sum(r["mass"] / r["H"] for r in app)
    wA = sum(r["mass"] / r["H"] for r in app if r["category"] == "A")
    wdual = sum(r["mass"] / r["H"] for r in app if r.get("dual_valid"))
    ms = sorted(r.get("cert_cpu_ms", 0) for r in app)
    q = lambda p: ms[min(len(ms) - 1, int(p * len(ms)))]
    s2 = sorted(r["stage2_cpu_ms"] for r in app)
    out[kind] = {"decisions": len(recs), "categories": dict(cat),
                 "subcategories": {" | ".join(map(str, k)): v for k, v in sub.items()},
                 "applicable": len(app), "proven_share": len([r for r in app if r["category"] == "A"]) / len(app),
                 "dual_valid_share": len([r for r in app if r.get("dual_valid")]) / len(app),
                 "visit_weighted_proven_coverage": wA / wtot, "visit_weighted_dual_coverage": wdual / wtot,
                 "cert_cpu_ms": {"p50": q(.5), "p95": q(.95), "p99": q(.99), "max": ms[-1], "mean": sum(ms) / len(ms)},
                 "stage2_cpu_ms": {"p50": s2[len(s2)//2], "max": s2[-1], "mean": sum(s2) / len(s2)},
                 "per_stratum": {st: dict(collections.Counter(r["category"] for r in recs if r["stratum"] == st))
                                 for st in sorted({r["stratum"] for r in recs})},
                 "lp_size_max": [max(r.get("lp_rows", 0) for r in app), max(r.get("lp_cols", 0) for r in app)]}
(HERE / "results" / "dual_audit_summary.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
