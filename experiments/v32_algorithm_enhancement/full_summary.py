"""results/full_analysis.jsonl -> results/full_summary.json"""
import json, collections, statistics as S
from pathlib import Path
HERE = Path(__file__).resolve().parent
rows = [json.loads(l) for l in (HERE / "results" / "full_analysis.jsonl").read_text().splitlines()]
E_ = 1e-12
out = {"instances": len(rows), "status": dict(collections.Counter(r["status"] for r in rows)), "groups": {}}
for grp in ("dev", "v33"):
    rs = [r for r in rows if r["name"].startswith(grp) and r["status"] == "ok"]
    c = collections.Counter()
    inst = collections.Counter()
    vw = collections.defaultdict(list)
    for r in rs:
        H = max(d["t"] for d in r["per_decision"]) + 1
        flags = collections.Counter()
        for d in r["per_decision"]:
            c["decisions"] += 1
            c[f"options={d['n_options']}"] += 1
            pairs = [("FULL", "B5"), ("B4mix-cross", "B5"), ("FULL", "B4mix-cross"), ("FULL", "FULL-Xi"),
                     ("FULL-Xi", "B5"), ("B4mix-cross-Xi", "B5"), ("B4mix-cross", "B4mix-cross-Xi"),
                     ("B5", "B4mix-same"), ("B5", "SEP-Select")]
            for a, b in pairs:
                if d.get(a) is None or d.get(b) is None:
                    c[f"missing_{a}_{b}"] += 1
                    continue
                if d[a] > d[b] + E_:
                    c[f"{a}>{b}"] += 1
                    flags[f"{a}>{b}"] = 1
                if d[a] < d[b] - E_:
                    c[f"{a}<{b}"] += 1
                    flags[f"{a}<{b}"] = 1
            if d.get("FULL_options_used", 0) > 1:
                c["FULL_uses_>1_option"] += 1
        for k in flags:
            inst["instances_with_" + k] += 1
        for a, b in (("FULL", "B5"), ("FULL-Xi", "B5"), ("FULL", "FULL-Xi"), ("B4mix-cross", "B5")):
            vw[f"{a}-{b}"].append(sum(d["mass"] * ((d[a] or 0) - (d[b] or 0)) for d in r["per_decision"]) / H)
        ft, ct = r["full_tree"], r["cgc_tree"]
        for m in ("SU_task", "bgT_post", "bgS_post", "refuse"):
            if ft.get(m) is not None and ct.get(m) is not None:
                vw[f"tree_{m}_FULL-CGC"].append(ft[m] - ct[m])
        c["tree_violations_FULL"] += (ft.get("R_exact") or 0) + (ft.get("viol") or 0) + (ft.get("PVR") or 0) > 0
        c["full_strictly_better_decisions_in_tree"] += ft.get("full_strictly_better", 0)
    out["groups"][grp] = {"instances": len(rs), "counts": dict(c), "instance_counts": dict(inst),
                          "visit_weighted_per_step": {k: {"mean": S.mean(v), "max": max(v), "min": min(v),
                                                          "positive": sum(x > E_ for x in v), "n": len(v)}
                                                      for k, v in vw.items()}}
(HERE / "results" / "full_summary.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
