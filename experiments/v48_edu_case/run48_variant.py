"""V48 探索性变体（看过主设定结果后登记，只作探索，不作确认性结论）：
学员不单独索要学习计划，只问"为什么错"和"怎么练"；导师的学习计划只作为"为什么错"的替代答复。
  noplan          : L1 为什么错 → L2 为什么错 → L2 怎么练 Q2
  noplan_practice1: L2 怎么练 Q2 → L1 为什么错 → L2 为什么错
方法、指标与主设定完全相同（复用 run48）。结果写 results/variant_<name>_<seed>.json。"""
import sys, json, time
sys.dont_write_bytecode = True
import run48 as RO
C = RO.C
R = C.REQ
VARS = {"noplan": [R[0], R[1], R[2]], "noplan_practice1": [R[2], R[0], R[1]]}
ARMS = ["NONE", "ALLX", "Static", "K2|IMM", "P|IMM", "SEQ", "MOD", "J2|IMM", "GP-C", "CG-C", "SEP-Cert", "SEP-Select", "B4mix-same"]
for s in map(int, sys.argv[1:] if __name__ == "__main__" else []):
    for vn, req in VARS.items():
        inst = C.instance(s, req=req)
        out = {"seed": s, "variant": vn, "runs": {}}
        for arm in ARMS:
            c0 = time.process_time()
            try:
                m = RO.metrics(inst, RO.run(inst, arm))
            except Exception as e:
                m = {"error": repr(e)[:300]}
            m["cpu_s"] = round(time.process_time() - c0, 2)
            out["runs"][f"main/{arm}"] = m
        i1 = C.instance(s, req=req, k=1)
        out["runs"]["main/CG-C@k1"] = RO.metrics(i1, RO.run(i1, "CG-C"), eval_inst=inst)
        (RO.OUT / f"variant_{vn}_{s}.json").write_text(json.dumps(RO.ser(out), indent=1, ensure_ascii=False))
        print(s, vn, "done", flush=True)
