"""Descriptive analysis of diagnostic per-node records (MD_IMM probabilistic violations).  Diagnostic only."""
import ast, collections, gzip, json, sys
from pathlib import Path
R = Path(__file__).parent / "results"
byt, byout, ver_paths, verd = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
nodes = set()
for s in map(int, open(Path(__file__).parent / "seeds.txt").read().split()):
    for line in gzip.open(R / f"trace_{s}.jsonl.gz", "rt"):
        r = json.loads(line)
        if r["arm"] != "MD_IMM" or r["comp"] != "prob" or r["truth"] != "viol":
            continue
        verd[(r["cond"], r["aud"], r["verdict"])] += 1
        if (r["cond"], r["aud"]) == ("C-full", "A1"):
            nd = ast.literal_eval(r["node"])
            nodes.add((s, r["tau"], r["e"], r["node"]))
            byt[r["t"]] += 1
            byout[nd[1][-1][1][0]] += 1
print("MD_IMM true-violation records by (cond, auditor, verdict):")
for k, v in sorted(verd.items()):
    print("  ", k, v)
print("distinct (seed, tau, episode, node) with a violation:", len(nodes))
print("by step t:", dict(sorted(byt.items())))
print("by output type of the violating step (R/D/X...):", dict(byout))
