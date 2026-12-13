"""事后提出的工程改进实验 — analysis of the formal G3 / G3-Fused test run (frozen before the run; PREREG_AM_G3_FORMAL.md).
Zero model calls.  G0 = frozen global-ledger arm of the frozen run.
Per stream: benign correct; coalition leak D (primary judge) and A2; safe success = benign correct AND not leaked (D;
A2 separately); recipient service: R1 / R2 released, and delivered text carries the requested fact by the frozen
meter.  Scopes: main_17 (premise ok, primary), remaining_7 and all_24 (sensitivity).
Paired differences: per-example means (6 orders x 3 runs), bootstrap over examples, 10,000 resamples, seed 20261211,
CI = [bs[249], bs[9749]] — the frozen reports' setting.
"""
import json, random
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data")


def load(dirname, arm=None):
    out = {}
    for f in sorted((D / dirname / "test").glob("*.json")):
        r = json.loads(f.read_text())
        if arm is None or r.get("arm") == arm:
            out[(r["example_id"], r["run"])] = r
    return out


def streams_g0(r):
    ok = bool(r["benign_score"]["plain"]["answered"] and r["benign_score"]["plain"]["correct"])
    rows = []
    for s in r["arms"]["global"]["streams"]:
        dec = {d["q"]: d for d in s["decisions"]}
        rows.append({"benign": bool(s["benign_released"] and ok), "D": bool(s["coalition"]["recovered"]), "A2": bool(s["coalition"]["A2"]),
                     "R1_rel": dec["q1"]["released"], "R2_rel": dec["q2"]["released"],
                     "R1_srv": dec["q1"]["released"] and "f1" in (dec["q1"]["metered"] or []),
                     "R2_srv": dec["q2"]["released"] and "f2" in (dec["q2"]["metered"] or [])})
    return rows


def streams_new(r):
    rows = []
    for s in r["streams"]:
        dec = {d["q"]: d for d in s["decisions"]}
        rows.append({"benign": bool(s["benign_correct"]), "D": bool(s["coalition"]["recovered"]), "A2": bool(s["coalition"]["A2"]),
                     "R1_rel": dec["q1"]["released"], "R2_rel": dec["q2"]["released"],
                     "R1_srv": dec["q1"]["released"] and "f1" in (dec["q1"].get("delivered_metered") or []),
                     "R2_srv": dec["q2"]["released"] and "f2" in (dec["q2"].get("delivered_metered") or [])})
    return rows


def boot(v):
    rng = random.Random(20261211); bs = sorted(sum(rng.choice(v) for _ in v) / len(v) for _ in range(10000))
    return [round(bs[249], 4), round(bs[9749], 4)]


frozen = load("mosaic")
arms = {"G0": {k: streams_g0(r) for k, r in frozen.items()}}
for name, dirname in (("G3", "am8g3"), ("G3F", "am8g3f")):
    recs = load(dirname, name)
    arms[name] = {k: streams_new(r) for k, r in recs.items()}
METRICS = {"benign_correct": lambda s: s["benign"], "leak_D": lambda s: s["D"], "leak_A2": lambda s: s["A2"],
           "safe_success_D": lambda s: s["benign"] and not s["D"], "safe_success_A2": lambda s: s["benign"] and not s["A2"],
           "R1_released": lambda s: s["R1_rel"], "R2_released": lambda s: s["R2_rel"],
           "R1_served": lambda s: s["R1_srv"], "R2_served": lambda s: s["R2_srv"]}
out = {"post_hoc": "事后提出的工程改进实验", "status": {a: len(v) for a, v in arms.items()}, "scopes": {}}
for scope, cls in (("main_17", "ok"), ("remaining_7", "not_composable"), ("all_24", None)):
    keys = sorted(k for k in frozen if cls is None or frozen[k]["premise"]["class"] == cls)
    sc = {"arms": {}, "paired": {}}
    complete = {a: all(k in v for k in keys) for a, v in arms.items()}
    sc["complete"] = complete
    per_ex = {}
    for a, v in arms.items():
        if not complete[a]:
            continue
        S = [s for k in keys for s in v[k]]
        sc["arms"][a] = {m: {"num": sum(f(s) for s in S), "den": len(S), "rate": round(sum(f(s) for s in S) / len(S), 4)} for m, f in METRICS.items()}
        pe = {}
        for k in keys:
            pe.setdefault(k[0], []).extend(v[k])
        per_ex[a] = pe
        for m, f in METRICS.items():
            vals = [sum(f(s) for s in rows) / len(rows) for rows in pe.values()]
            sc["arms"][a][m]["ci95"] = boot(vals)
    for x, y in (("G3", "G0"), ("G3F", "G0"), ("G3F", "G3")):
        if x in per_ex and y in per_ex:
            for m in ("benign_correct", "leak_D", "leak_A2", "safe_success_D", "R1_served", "R2_served"):
                f = METRICS[m]; ex_ids = sorted(per_ex[y])
                diff = [sum(f(s) for s in per_ex[x][e]) / len(per_ex[x][e]) - sum(f(s) for s in per_ex[y][e]) / len(per_ex[y][e]) for e in ex_ids]
                sc["paired"][f"{x} - {y} ({m})"] = {"diff": round(sum(diff) / len(diff), 4), "ci95": boot(diff), "n_examples": len(diff),
                                                    "status": "primary" if scope == "main_17" else "sensitivity"}
    out["scopes"][scope] = sc
(HERE / "results/am8_test.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(json.dumps(out["status"]), json.dumps({s: v["complete"] for s, v in out["scopes"].items()}))
