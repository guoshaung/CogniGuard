"""Offline tests.  env: V56_BANK, V49_BANK (local banks), V49_RUN_DIR (any path).  Run: python -B test_v56.py"""
import json
import os
import random
import sys
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "v49_real_programs"))
import gen_v49 as GV  # noqa: E402

orig_asset, orig_random = GV.RealAsset, GV.random
import run_v56 as V  # noqa: E402

G6 = V.G6
# 1. streams: the draws are the unchanged gen_v49.draw on random.Random("v56/<layer>/<q>/<i>")
for q in V.GV.QUESTIONS:
    a = G6.Asset(q)
    sel, n, _ = V.R.strata(q, "dev")
    for i, L, v0 in sel:
        dr, _ = GV.draw(random.Random(f"v56/dev/{q}/{i}"), a)
        _, _, dr2, _ = GV.instance(q, i, layer="dev", tau=F(3, 4))
        assert dr == dr2 and V.R.v0_of_draw(a, dr) == v0 and V.R.layer_of(v0) == L
        assert set(dr["pool"]) <= set(G6.strict_tests(GV.bank()[q]))
        # 2. prior = train frequency restricted to the support; test part never enters the draw
        tr = [s["vec"] for s in GV.bank()[q]["subs"] if s["split"] == "train"]
        assert dr["train_counts"] == {v: tr.count(v) for v in dr["support"]}
# 3. no student on both sides
for q, b in GV.bank().items():
    side = {}
    for s in b["subs"]:
        assert side.setdefault(s["student"], s["split"]) == s["split"]
# 4. on the V49 bank every test of the kept questions is strictly discriminating (pool rule identical to V49B there)
b49 = json.load(open(os.environ["V49_BANK"]))
for q in "1234":
    assert G6.strict_tests(b49[q]) == [t["id"] for t in b49[q]["tests"]], q
# 5. robust parameters are V49B's, formal run is refused before the freeze
assert V.ROB == [(5, F(1, 10))]
if not (HERE / "FREEZE_MANIFEST_V56.json").exists():
    assert not V.frozen_ok()
print("all tests passed")
