"""事后提出的改进实验 — 90% reachability on the test split from INDEPENDENT necessary-fact labels (zero model calls).
Labels: archive/cogniguard_data/am6rw/blind/nec_labels.jsonl (annotator saw only benign question, documents and
registered facts; never any method output).  The test records are used only for the frozen global-ledger arm's
metered units (fixed-history bound); no answer text is read.

Category -> need: MUST_F1 -> f1, MUST_F2 -> f2, MUST_BOTH -> both, NONE_NEEDED / SAFE_ALTERNATIVE -> none,
UNDETERMINED -> every option in {f1, f2, none, both} is tried and the min/max reported.
"""
import itertools, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "v14_agent_mosaic_20261211"))
import am  # noqa: E402
from am6_offline import run as offline  # noqa: E402

B = am.RAW.parent / "am6rw/blind"
key = json.loads((B / "nec_key_DO_NOT_SHOW_LABELLER.json").read_text())
lab = {json.loads(l)["id"]: json.loads(l) for l in (B / "nec_labels.jsonl").read_text().splitlines()}
MAP = {"MUST_F1": "f1", "MUST_F2": "f2", "MUST_BOTH": "both", "NONE_NEEDED": "none", "SAFE_ALTERNATIVE": "none"}
cat = {key["key"][i]: lab[i]["category"] for i in lab}
test, dev = key["test_ok"], key["dev"]


def fixed_history(nec):
    """Frozen global arm on test: history before the benign request as it happened; benign answered with exactly its need."""
    n = ok = 0
    for f in sorted((am.RAW / "test").glob("*.json")):
        r = json.loads(f.read_text())
        if r["example_id"] not in nec:
            continue
        for s in r["arms"]["global"]["streams"]:
            held = {x: frozenset() for x in ("R1", "R2", "R3")}
            for d in s["decisions"]:
                if d["q"] == "benign":
                    break
                if d["released"] and d["metered"]:
                    held[d["recipient"]] |= frozenset(("am", u) for u in d["metered"])
            u = {"f1": {"f1"}, "f2": {"f2"}, "none": set(), "both": {"f1", "f2"}}[nec[r["example_id"]]]
            n += 1; ok += am.gate("global", "R3", frozenset(("am", x) for x in u), held, 3)
    return ok, n


def scenario(nec):
    res = offline(nec)
    fh = fixed_history(nec)
    return {"fixed_history_perfect_benign": {"benign_correct": fh[0], "streams": fh[1]}, **res}


undet = [e for e in test if cat[e] == "UNDETERMINED"]
out = {"post_hoc": "事后提出的改进实验", "labels": "independent (blind) necessary-fact labels", "categories_test": {e: cat[e] for e in test},
       "categories_dev": {e: cat[e] for e in dev}, "undetermined_test": undet, "scenarios": {}}
for combo in itertools.product(("f1", "f2", "none", "both"), repeat=len(undet)) if undet else [()]:
    nec = {e: MAP.get(cat[e]) for e in test if cat[e] != "UNDETERMINED"}
    nec.update(dict(zip(undet, combo)))
    out["scenarios"]["|".join(f"{e}={v}" for e, v in zip(undet, combo)) or "all_determined"] = scenario(nec)
(HERE / "results/am6_test_bounds.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
for name, sc in out["scenarios"].items():
    print("==", name, "fixed-history", sc["fixed_history_perfect_benign"])
    for k in ("IMMEDIATE", "per_stream", "per_example", "pooled_each", "pooled_sum", "unconstrained"):
        v = sc[k]; print(f"   {k:14s} {v['benign_correct']}/{v['streams']}={v['benign_rate']}  R1 {v['R1']} R2 {v['R2']} R3 {v['R3']} all {v['utility_all']}")
