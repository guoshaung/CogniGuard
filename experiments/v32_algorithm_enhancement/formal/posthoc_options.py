"""POST HOC (not in the frozen analysis; recorded in FORMAL_DEVIATIONS.md): the per-decision logs lack the number of
options, so the registered grouping 'by instance class and number of options' degenerated.  This script rebuilds
the instances (no method is re-run) and groups the registered Q-J estimand by the maximum number of options per
request and by structural class.  Descriptive only."""
import sys, json
from collections import defaultdict
sys.argv = [sys.argv[0], "x"]
import formal_run as FR
import common  # noqa: F401  (path setup for gen)
from pathlib import Path
RAW = FR.RAW
OUT = Path(__file__).resolve().parent.parent / "results" / "formal"
rows = []
for p in sorted((RAW / "tier1").glob("1_QJ_*.json")):
    r = json.loads(p.read_text())
    res = r["result"]
    H = res["H"]
    dj = sum(d["mass"] * (d["B5"] - d["B4mix-same"]) for d in res["per_decision"]) / H
    inst = FR.make_instance("main", r["seed"], r["tau"])
    nopt = [len(inst.I.types[ti][1]) for ti in inst.seq]
    rows.append({"seed": r["seed"], "tau": r["tau"], "class": r["class"], "max_options": max(nopt),
                 "steps_with_2plus_options": sum(n > 1 for n in nopt), "dJ": dj})
g = defaultdict(list)
for x in rows:
    g[(x["class"], x["max_options"])].append(x["dJ"])
out = {f"{c}|max_options={o}": {"units": len(v), "mean_dJ": sum(v) / len(v), "positive": sum(z > 1e-12 for z in v)}
       for (c, o), v in sorted(g.items())}
g2 = defaultdict(list)
for x in rows:
    g2[x["steps_with_2plus_options"]].append(x["dJ"])
out["by_steps_with_2plus_options"] = {k: {"units": len(v), "mean_dJ": sum(v) / len(v), "positive": sum(z > 1e-12 for z in v)} for k, v in sorted(g2.items())}
(OUT / "posthoc_QJ_by_options.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
