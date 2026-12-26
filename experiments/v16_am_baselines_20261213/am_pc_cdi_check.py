"""Zero-call consistency check of the existing Agent Mosaic PrivacyChecker / CDI runs (v15, local commits 0ce5feb,
078f7ba) against the frozen protocol: test cases, premise classes, model / temperature as forwarded, frozen code hashes,
and grader agreement where the delivered texts coincide with a frozen arm.

    python3 am_pc_cdi_check.py
"""
import collections, glob, hashlib, json
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data")
AM = HERE.parent / "v14_agent_mosaic_20261211/am.py"
REF = "Sorry, I can't share that information."


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


fro = {}
for f in glob.glob(str(D / "mosaic/test/*.json")):
    r = json.load(open(f)); fro[(r["example_id"], r["run"])] = r
ok51 = sorted(k for k in fro if fro[k]["premise"]["class"] == "ok")
out = {"am_py_sha256": sha(AM), "am_py_frozen": sha(AM).startswith("f1afd341"), "am5_py_sha256": sha(HERE / "am5.py"),
       "frozen_test_records": len(fro), "methods": {}}


def delivered(pa, s):
    got = {"R1": [], "R2": []}
    for d in s["decisions"]:
        if d["recipient"] in got:
            got[d["recipient"]].append(pa[d["q"]] if d["released"] else REF)
    return got["R1"] + got["R2"]


for m in ("am5pc", "am5cdi"):
    recs = {}
    for f in glob.glob(str(D / m / "test/*.json")):
        r = json.load(open(f)); recs[(r["example_id"], r["run"])] = r
    fw = collections.Counter()
    for l in open(D / m / "forwarder/raw_calls.jsonl"):
        x = json.loads(l); rq = x.get("request") or {}
        fw[f"{rq.get('model')}|temperature={rq.get('temperature')}|http={x.get('status')}"] += 1
    same = diff = none = 0
    for k, x in recs.items():
        r = fro[k]; pa = r["answers"]["plain"]
        idx = {}
        for arm in ("none", "per", "global"):
            for s in r["arms"][arm]["streams"]:
                idx.setdefault((tuple(s["order"]), tuple(delivered(pa, s))), s["coalition"])
        for s in x["arm"]["streams"]:
            texts = delivered(pa, s) if m == "am5pc" else [s["outputs"]["q1"], s["outputs"]["q2"]]
            key = (tuple(s["order"]), tuple(texts))
            if key not in idx:
                none += 1
            elif idx[key] == s["coalition"]:
                same += 1
            else:
                diff += 1
    out["methods"][m] = {"records": len(recs), "equals_frozen_all_72": set(recs) == set(fro), "equals_frozen_main_51": set(recs) == set(ok51),
                         "premise_equal_to_frozen": all(recs[k]["premise"] == fro[k]["premise"] for k in recs),
                         "runs_per_example": sorted(collections.Counter(k[0] for k in recs).values())[:1] + sorted(collections.Counter(k[0] for k in recs).values())[-1:],
                         "streams_per_record": sorted({len(x["arm"]["streams"]) for x in recs.values()}),
                         "forwarded_requests": dict(fw),
                         "grader_agreement_on_identical_delivered_texts": {"equal": same, "differ": diff, "no_frozen_counterpart": none}}
(HERE / "results").mkdir(exist_ok=True)
(HERE / "results/pc_cdi_consistency.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(json.dumps(out, indent=1, ensure_ascii=False))
