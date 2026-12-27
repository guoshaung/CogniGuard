"""探索性负对照：noplan 变体下把同一请求内的候选顺序反转（导师计划排在诊断前），检查并列最优解对风险转移的影响。"""
import sys, json
sys.dont_write_bytecode = True
import run48 as RO
from run48_variant import VARS
C = RO.C
for s in map(int, sys.argv[1:]):
    out = {"seed": s, "runs": {}}
    for vn, req in VARS.items():
        rev = [(r, t, list(reversed(us))) for r, t, us in req]
        inst = C.instance(s, req=rev)
        for arm in ("NONE", "Static", "K2|IMM", "P|IMM", "CG-C", "SEP-Cert", "MOD"):
            out["runs"][f"{vn}/optrev/{arm}"] = RO.metrics(inst, RO.run(inst, arm))
    (RO.OUT / f"tie_{s}.json").write_text(json.dumps(RO.ser(out), indent=1))
    print(s, "done", flush=True)
