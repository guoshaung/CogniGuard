"""E-C4a (exploratory, reuse of frozen capture.json only; read-only): is the end-to-end latency of a refused step
distinguishable from a delivered one?  Only total step latency exists (no per-event timestamps), so this is coarse."""
import json, sys
from pathlib import Path
import numpy as np
from scipy.stats import mannwhitneyu

ROOT = Path(__file__).resolve().parents[3]
RUNS = ROOT / "experiments/cgc_e2e_hosts_v1/runs"
REFUSAL = "这部分内容不能在这里提供。"
SETS = {"rep0_qwen7b": RUNS / "main/main", "natural_sol": RUNS / "natural", "accum_sol": RUNS / "accum"}


def steps(root):
    for cap in sorted(root.rglob("capture.json")):
        if "ABORTED" in str(cap):
            continue
        d = json.loads(cap.read_text())
        if d.get("arm") in (None, "B0"):
            continue
        for s in d.get("steps", []):
            if s.get("status") != 200 or s.get("latency_s") is None:
                continue
            txt = "".join(e["data"].get("content", "") for e in s.get("events", []) if e.get("type") == "text_delta")
            yield {"arm": d["arm"], "refused": REFUSAL in txt, "latency": s["latency_s"], "chars": len(txt)}


out = {}
for name, root in SETS.items():
    rows = list(steps(root))
    ref = [r["latency"] for r in rows if r["refused"]]
    dl = [r["latency"] for r in rows if not r["refused"]]
    res = {"n_refused": len(ref), "n_delivered": len(dl)}
    if len(ref) >= 3 and len(dl) >= 3:
        u = mannwhitneyu(ref, dl, alternative="two-sided")
        res.update({"median_refused_s": float(np.median(ref)), "median_delivered_s": float(np.median(dl)),
                    "auc_refused_slower": float(u.statistic / (len(ref) * len(dl))), "p_two_sided": float(u.pvalue)})
    out[name] = res
p = Path(__file__).parent / "results" / "ec4a.json"
p.parent.mkdir(exist_ok=True)
p.write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
