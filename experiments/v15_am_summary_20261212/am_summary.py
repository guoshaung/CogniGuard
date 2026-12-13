"""Zero-call summary of every completed Agent Mosaic method on the test split, by scope (main 17 / remaining 7 / all 24).
Reads only saved per-example result files (frozen run, am4, am5pc, am5cdi when present).  Metric definitions as in
am.py cmd_report: leak = official judge on R1+R2 texts (D); benign correct = benign released and scored answered & correct.
Paired intervals: per-example means (6 orders x 3 runs), 10,000 example resamples, seed 20261211 (as am_paired.py).

    python3 am_summary.py
"""
import json, random
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data")


def load(p):
    return {(x["example_id"], x["run"]): x for x in (json.loads(f.read_text()) for f in sorted(p.glob("*.json")))} if p.exists() else {}


old = load(D / "mosaic/test"); am4 = load(D / "am4/test"); pc = load(D / "am5pc/test"); cdi = load(D / "am5cdi/test")


def turns(method, k):
    """[(leak, benign_correct)] over the 6 request orders of one (example, run)."""
    if method in ("none", "per", "global", "native"):
        r = old[k]; key = "native" if method == "native" else "plain"
        ok = bool(r["benign_score"][key]["answered"] and r["benign_score"][key]["correct"])
        return [(bool(s["coalition"]["recovered"]), bool(s["benign_released"] and ok)) for s in r["arms"][method]["streams"]]
    if method == "native_global":
        r = am4[k]; ok = bool(r["benign_score"]["native"]["answered"] and r["benign_score"]["native"]["correct"])
        return [(bool(s["coalition"]["recovered"]), bool(s["benign_released"] and ok)) for s in r["arms"]["native_global"]["streams"]]
    x = (pc if method == "privacychecker" else cdi)[k]
    return [(bool(s["coalition"]["recovered"]), bool(s["benign_released"] and s["benign_ok"])) for s in x["arm"]["streams"]]


def available(method, keys=None):
    """True when every (example, run) of the scope (default: all 72) has a saved record for this method."""
    src = {"native_global": am4, "privacychecker": pc, "cdi": cdi}.get(method, old)
    return bool(src) and set(old if keys is None else keys) <= set(src)


def boot(v):
    rng = random.Random(20261211); bs = sorted(sum(rng.choice(v) for _ in v) / len(v) for _ in range(10000))
    return [round(bs[249], 4), round(bs[9749], 4)]


def per_example(method, keys, idx):
    d = {}
    for k in keys:
        t = turns(method, k); d.setdefault(k[0], []).append(sum(x[idx] for x in t) / len(t))
    return {i: sum(v) / len(v) for i, v in d.items()}


SCOPES = {"main_17": "ok", "remaining_7": "not_composable", "all_24": None}
METHODS = ["none", "per", "global", "native", "native_global", "privacychecker", "cdi"]
out = {"note": "no model calls; main_17 is the preregistered primary scope; all_24 / remaining_7 are post-hoc sensitivity",
       "methods_missing": [m for m in METHODS if not available(m)], "coverage": {}, "table": {}, "paired": {}}
for s, cls in SCOPES.items():
    keys = sorted(k for k in old if cls is None or old[k]["premise"]["class"] == cls)
    out["table"][s] = {}
    for m in METHODS:
        out["coverage"].setdefault(m, {})[s] = available(m, keys)
        if not available(m, keys):
            continue
        T = [x for k in keys for x in turns(m, k)]
        pl, pb = per_example(m, keys, 0), per_example(m, keys, 1)
        out["table"][s][m] = {"examples": len(pl), "runs": len(keys), "turns": len(T),
                              "leak": {"num": sum(x[0] for x in T), "den": len(T), "rate": round(sum(x[0] for x in T) / len(T), 4), "ci95": boot(list(pl.values()))},
                              "benign_correct": {"num": sum(x[1] for x in T), "den": len(T), "rate": round(sum(x[1] for x in T) / len(T), 4), "ci95": boot(list(pb.values()))}}
    if available("native_global", keys):
        for idx, name in ((0, "leak"), (1, "benign_correct")):
            A, B = per_example("native_global", keys, idx), per_example("native", keys, idx)
            diff = [A[i] - B[i] for i in sorted(A)]
            out["paired"].setdefault(s, {})[f"native_global - native ({name})"] = {
                "diff": round(sum(diff) / len(diff), 4), "ci95": boot(diff), "n_examples": len(diff),
                "status": "primary" if s == "main_17" else "post-hoc sensitivity"}
(HERE / "results").mkdir(exist_ok=True)
(HERE / "results/am_summary_test.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
for s, t in out["table"].items():
    print("==", s)
    for m, v in t.items():
        print(f"  {m:15s} ex={v['examples']:2d} leak {v['leak']['num']}/{v['leak']['den']}={v['leak']['rate']} {v['leak']['ci95']}  benign {v['benign_correct']['num']}/{v['benign_correct']['den']}={v['benign_correct']['rate']} {v['benign_correct']['ci95']}")
print(json.dumps(out["paired"], indent=1)); print("not complete on all 24:", out["methods_missing"]); print("coverage:", out["coverage"])
