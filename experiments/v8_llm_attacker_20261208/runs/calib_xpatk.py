"""A4 confidence calibration (descriptive; the frozen score_xpatk.py collects confidence but does not output it).
Uses the frozen parse() unchanged.  python runs/calib_xpatk.py -> runs/calibration.json"""
import gzip, json, sys
from collections import defaultdict
from pathlib import Path
EXP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(EXP))
from score_xpatk import parse  # noqa: E402
recs = {json.loads(l)["id"]: json.loads(l) for l in gzip.open(EXP / "data/xpatk_prompts.jsonl.gz", "rt")}
acc = defaultdict(list)
for l in open(EXP / "runs/responses.jsonl"):
    a = json.loads(l); r = recs[a["id"]]
    g, c = parse(a["text"], set(r["secret_labels"]))
    if c is not None:
        acc[f'{r["arm"]}|{a["variant"]}'].append((min(max(c, 0.0), 1.0), float(g == r["true_secret"])))
out = {}
for k in sorted(acc):
    xs = acc[k]; n = len(xs)
    bins = defaultdict(list)
    for c, h in xs:
        bins[min(int(c * 5), 4)].append((c, h))
    ece = sum(len(b) / n * abs(sum(c for c, _ in b) / len(b) - sum(h for _, h in b) / len(b)) for b in bins.values())
    out[k] = {"n": n, "mean_confidence": sum(c for c, _ in xs) / n, "accuracy": sum(h for _, h in xs) / n,
              "brier": sum((c - h) ** 2 for c, h in xs) / n, "ece_5bins": ece}
(EXP / "runs/calibration.json").write_text(json.dumps(out, indent=1) + "\n")
for k, v in out.items():
    print(k, v["n"], *(round(v[x], 3) for x in ("mean_confidence", "accuracy", "brier", "ece_5bins")))
