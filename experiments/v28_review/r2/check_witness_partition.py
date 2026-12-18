"""v28 r2 结构核对：逐实例检查 KM-v2 编译见证世界集 Y_A 与资产取值划分 {y: T(y)=v} 的关系（只重建实例，不运行方法）。
正式第一阶段 A 层 1,000 + A-NF 500 个基础实例（τ 不影响结构，取 1/2）。"""
import sys
sys.dont_write_bytecode = True
import json
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
sys.path.insert(0, str(EXP / "v28_review" / "near_certainty"))
import near_certainty as NC  # noqa: E402  (path setup)
import run_phase1 as RP  # noqa: E402
import algos_fast as FA  # noqa: E402

A = FA.A
cnt = Counter()
bad = []
for lay, lo, hi in (("A", 700000, 700999), ("ANF", 701000, 701499)):
    for seed in range(lo, hi + 1):
        inst, _ = RP.make_instance(lay, seed, F(1, 2), False)
        ctx = A.Ctx(inst)
        tp = NC.target_partition(inst)
        val_sets = {(tid, v): frozenset(y for y, vv in part.items() if vv == v) for tid, part in tp.items() for v in set(part.values())}
        cnt["instances"] += 1
        for wi, (key, ws) in enumerate(inst.M.wits):
            ws = list(ws)
            tg = [a for a in ws if isinstance(a, tuple) and a and a[0] == "tgt"]
            if len(ws) != 1 or len(tg) != 1:
                cnt["witness_not_single_tgt_atom"] += 1
                bad.append((lay, seed, "witness", repr(ws)[:80]))
                continue
            _, tid, v = tg[0]
            Yv = val_sets[(tid, v)]
            fam = [YA for _, YA in ctx.comp[wi]]
            cnt["witnesses"] += 1
            cnt["compiled_sets"] += len(fam)
            if Yv not in fam:
                cnt["value_set_missing_from_family"] += 1
                bad.append((lay, seed, "missing", tid, v))
            for YA in fam:
                if not YA <= Yv:
                    cnt["compiled_set_not_subset"] += 1
                    bad.append((lay, seed, "notsubset", tid, v))
                elif YA != Yv:
                    cnt["strict_subset_sets"] += 1
            # possibilistic closure vs. 'T constant on support' on the value set and on random-ish supports
            if A.Ctx.__dict__ and not (wi in ctx.rec(Yv)):
                cnt["closure_misses_value_set"] += 1
                bad.append((lay, seed, "closure", tid, v))
out = {"counts": dict(cnt), "bad_examples": bad[:20]}
(HERE / "results" / "witness_partition_check.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str))
print(json.dumps(out, ensure_ascii=False, default=str))
