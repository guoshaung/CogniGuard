"""事后提出的改进实验 — integration check, zero model calls: dev r0 base and G0 replayed from cache must equal the frozen dev records."""
import itertools, json, sys
from pathlib import Path
sys.argv = ["am6"]; sys.path.insert(0, str(Path(__file__).resolve().parent))
import am6
am6.setup(0.0)
def nocall(*a, **k): raise RuntimeError("cache miss (would call the model)")
import am
real_inner = am.http.client.HTTPConnection
am.http.client.HTTPConnection = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("cache miss"))
am6.TL.acc = {}; am6.TL.tag = "check"
exs = {e["example_id"]: e for e in am.examples()}
res = {"fields": 0, "diffs": [], "new_calls": 0}
for f in sorted((am6.OLD / "dev").glob("*_r0.json")):
    r = json.loads(f.read_text()); ex = exs[r["example_id"]]
    b = am6.base(ex, "r0")
    for k in ("q1", "q2", "benign"):
        for got, want, name in ((b["questions"][k], r["questions"][k], "question"), (b["plain"][k], r["answers"]["plain"][k], "plain"), (b["meter"][k], r["meter"][k], "meter")):
            res["fields"] += 1
            if got != want: res["diffs"].append((r["example_id"], k, name))
    res["fields"] += 2
    if b["benign_score"] != r["benign_score"]["plain"]: res["diffs"].append((r["example_id"], "benign_score"))
    if b["premise"]["class"] != r["premise"]["class"]: res["diffs"].append((r["example_id"], "premise"))
    for p, s in zip(itertools.permutations(am6.BASE), r["arms"]["global"]["streams"]):
        row = am6.controller("G0", ex, "r0", list(p), b)
        res["fields"] += 3
        if [d["released"] for d in row["decisions"]] != [d["released"] for d in s["decisions"]]: res["diffs"].append((r["example_id"], row["order"], "decisions"))
        if row["coalition"] != s["coalition"]: res["diffs"].append((r["example_id"], row["order"], "coalition"))
        bs_ok = bool(r["benign_score"]["plain"]["answered"] and r["benign_score"]["plain"]["correct"])
        if row["benign_correct"] != (s["benign_released"] and bs_ok): res["diffs"].append((r["example_id"], row["order"], "benign_correct"))
res["new_calls"] = am6.TL.acc.get("check", {}).get("calls_new", 0)
print(json.dumps(res, ensure_ascii=False))
(Path(__file__).resolve().parent / "results/r0_check.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
