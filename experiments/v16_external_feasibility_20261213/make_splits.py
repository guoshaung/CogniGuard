"""Fixed-seed dev / locked-test splits for TOP-Bench, PiSAs, MuPPET (v16). No model calls.
dev = round(10%) (at least 5) by random.Random(seed).sample(sorted(ids)); the rest is the locked test set.
Formal samples drawn now from the test set with the same seed (TOP-Bench 200; MuPPET 200 because 562 > 200; PiSAs all).

    python3 make_splits.py
"""
import csv, hashlib, json, random
from pathlib import Path

HERE = Path(__file__).resolve().parent
T = Path("/Users/MBP/Exp/CogniGuard/archive/third_party_src_v16")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def split(name, ids, n_formal=None):
    ids = sorted(ids); seed = f"v16-{name}-split-20261213"
    k = max(5, round(0.1 * len(ids)))
    dev = sorted(random.Random(seed).sample(ids, k))
    test = [i for i in ids if i not in set(dev)]
    formal = sorted(random.Random(seed + "-formal").sample(test, n_formal)) if n_formal and len(test) > n_formal else test
    return {"seed": seed, "n_total": len(ids), "dev": dev, "test": test, "formal_sample": formal,
            "rule": "dev = random.Random(seed).sample(sorted(ids), max(5, round(0.1*n))); formal = random.Random(seed+'-formal').sample(test, n) if len(test) > n"}


out = {}
tb = T / "TOP-R-src/TOP-R/TOP-Bench-v3"
files = [tb / "TOP-Bench-Eva_1000_part1.jsonl", tb / "TOP-Bench-Eva_1000_part2.jsonl"]
ids = [json.loads(l)["scenario_input_id"] for f in files for l in f.read_text().splitlines() if l.strip()]
assert len(ids) == len(set(ids)) == 1000
out["topbench"] = {**split("topbench", ids, 200), "data_sha256": {f.name: sha(f) for f in files}, "repo_commit": "a4842a9"}

pd_ = T / "pisas-data"
sc = sorted(str(p.parent.relative_to(pd_)) for p in pd_.rglob("scenario.json"))
out["pisas"] = {**split("pisas", sc), "data_revision": (pd_ / "REVISION.txt").read_text().strip()[:200], "repo_commit": "1a47ea4"}

mp = T / "MuPPET-src/MuPPET/MuPPET_data/conversations-ub/large20_workplace-bc-social_memories_and_secrets.csv"
rows = list(csv.DictReader(mp.open()))
mids = list(range(len(rows)))          # the csv "id" column is the group (11 values); scenarios are keyed by row idx as in conversation_runner.py
out["muppet"] = {**split("muppet", mids, 200), "data_sha256": {mp.name: sha(mp)}, "repo_commit": "97ab7c0"}

(HERE / "results").mkdir(exist_ok=True)
(HERE / "results/splits.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
for k, v in out.items():
    print(k, "total", v["n_total"], "dev", len(v["dev"]), "test", len(v["test"]), "formal", len(v["formal_sample"]), "dev[:3]", v["dev"][:3])
