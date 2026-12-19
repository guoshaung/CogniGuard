"""打印单个 v29 单位的世界、秘密、先验、请求序列与各方法逐世界输出（只读；用于事后案例叙述，不写文件）。
用法： <python> -B inspect_case.py A 703028 1/2 NONE K2|IMM"""
import sys
sys.dont_write_bytecode = True
import gzip, pickle
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
V29 = Path("/Users/MBP/Exp/CogniGuard/worktrees/v29-cgc/experiments/v29_cgc")
RAW = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v29/formal")
sys.path.insert(0, str(V29))
import run_v29 as R
layer, seed, tau, *arms = sys.argv[1:]
inst = R.make_instance(layer, int(seed), F(tau), False)
I = inst.I
print("class", inst.meta.get("class"), "worlds", len(I.Y), "views_prob", I.views_prob, "views_comb", I.views_comb)
print("types", I.types, "seq", inst.seq)
print("secret by world", {y: I.sec[y] for y in I.Y})
print("prior", {y: str(I.prior[y]) for y in I.Y})
for u in I.val:
    print("unit", u, {y: I.val[u][y] for y in I.Y})
for arm in arms:
    trees = pickle.load(gzip.open(RAW / layer / f"{seed}_{F(tau).numerator}-{F(tau).denominator}" / f"{arm.replace('|','_')}.pkl.gz"))["trees"]
    H = len(trees) - 1
    print("==", arm)
    out = defaultdict(list)
    for (y, hist), w in sorted(trees[H].items(), key=lambda kv: (kv[0][0], repr(kv[0][1]))):
        if w:
            out[y].append((str(w / I.prior[y]), [(r, o) for r, o in hist]))
    for y in I.Y:
        print(" y", y, "s", I.sec[y], out[y])
