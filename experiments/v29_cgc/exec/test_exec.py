"""开发测试：可执行任务判定器的基本性质与 5 个方法的小规模运行（开发种子 680240–680249）。"""
import sys
sys.dont_write_bytecode = True
import json
import time
from fractions import Fraction as F
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "cgc"))
import gen_exec as GE  # noqa: E402
import exec_judge as EJ  # noqa: E402
import cgc_algo as CG  # noqa: E402
import eval_v29 as EV  # noqa: E402

RP, A = CG.RP, CG.A
R = []


def check(name, cond, info=None):
    R.append({"test": name, "ok": bool(cond), "info": info})
    print(("PASS " if cond else "FAIL ") + name + ("" if info is None else f"  {info}"), flush=True)


assets = GE.gen.assets()
ARMS = ["NONE", "J2|IMM", "CG-A", "CG-B", "CG-C"]
rows = []
c0 = time.process_time()
for seed in range(680240, 680250):
    inst = GE.exec_instance(seed)
    I = inst.I
    check(f"{seed} worlds include bugA", len(I.Y) == len(inst.exec_worlds) and len(inst.meta["exec"]["bug_support"]) >= 2,
          {"n_worlds": len(I.Y), "bugs": inst.meta["exec"]["bug_support"], "excluded": inst.meta.get("excluded")})
    # negative control: all-refusal -> judge equals prior-optimal repair, identical for every method's denominator
    tx = EV.const_trees(inst, CG.XOUT)
    u0, _ = EJ.exec_judge(inst, tx, assets)
    for arm in ARMS:
        c1 = time.process_time()
        if arm.startswith("CG-"):
            rec, raw, st = CG.run(inst, CG.ARMS_CG[arm])
        else:
            rec, raw = RP.run_method(arm, inst, "fast")
        cpu = time.process_time() - c1
        u, _ = EJ.exec_judge(inst, raw["trees"], assets)
        Ut, cov = EV.task_judge(inst, raw["trees"])
        ev2 = EV.evaluate_v2(inst, raw["trees"], A, RP, Ut)
        rows.append({"seed": seed, "arm": arm, "n_worlds": len(I.Y), "cpu_s": cpu, **u, "U_exec_allX": u0["U_exec"],
                     "SU_task_info": ev2.get("SSU_exact_task"), "coverage": float(cov), "newrisk": ev2.get("R_C0.75x3:newge"),
                     "viol": ev2.get("R_C0.75x3:viol"), "exact": ev2.get("R_exact"), "PVR": ev2.get("PVR")})
        if arm == "NONE":
            check(f"{seed} NONE (full information) repair >= all-refusal repair", u["U_exec"] >= u0["U_exec"] - 1e-12,
                  {"none": u["U_exec"], "allX": u0["U_exec"]})
        if arm == "CG-C":
            check(f"{seed} CG-C audits (exact/viol/PVR = 0)", not ev2.get("R_exact") and not ev2.get("R_C0.75x3:viol")
                  and not ev2.get("PVR"))
    print(seed, f"cpu={time.process_time() - c0:.0f}s", flush=True)
out = HERE / "results"
out.mkdir(exist_ok=True)
(out / "test_exec_rows.json").write_text(json.dumps(rows, indent=1))
summ = {}
for arm in ARMS:
    rs = [r for r in rows if r["arm"] == arm]
    summ[arm] = {k: round(sum(r[k] for r in rs) / len(rs), 4) for k in ("U_exec", "U_indep", "diag_acc", "cpu_s", "n_worlds")}
(out / "test_exec_summary.json").write_text(json.dumps({"summary": summ, "tests": R, "cpu_s": time.process_time() - c0},
                                                       indent=1, default=str))
print(json.dumps(summ, indent=1))
bad = [r for r in R if not r["ok"]]
print(f"{len(R) - len(bad)} passed, {len(bad)} failed, cpu={time.process_time() - c0:.0f}s")
