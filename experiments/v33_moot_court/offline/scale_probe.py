"""规模探测：接收者 3 人（k=2 联盟）、H=5 时 CG-C 的精确树耗时（只测时间与审计，不作结论）。"""
import sys, time, json
sys.dont_write_bytecode = True
from fractions import Fraction as F
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import moot_case as MC
import offline_test as OT
gen = MC.gen
out = {}
for case in ("C1", "C2"):
    MC.CASES[case]["X"]["C"] = ("custom", MC.CASES[case]["E"][0]) if case == "C1" else ("treaty", "e1")
    worlds, prior = MC.worlds_of(case)
    units, sD = MC.units_of(case)
    units["zC"] = (lambda w, c=case: MC.grade(c, "C", w), lambda w, c=case: MC.passed(c, "C", w), "independent_evaluator", "individual score")
    req = MC.REQ + [(2, "own_score", ["zC"])]
    req[2] = (2, "cohort", ["passcnt"])            # the cohort statistic now goes to the third student
    targets = {"T_E": lambda w: w["E"], "T_P": lambda w: w["P"], "T_EP": lambda w: (w["E"], w["P"])}
    inst = gen.build(f"v33/probe/{case}", worlds, prior, units, sD, targets, req, N=3, k=2, tau=F(3, 4))
    for arm in ("NONE", "P|IMM", "J2|IMM", "CG-C"):
        c0 = time.process_time()
        rec, raw, st = OT.DX.run_arm(inst, arm)
        cpu = time.process_time() - c0
        ev = OT.EV.evaluate_v2(inst, raw["trees"], OT.A, OT.RP, None)
        out[f"{case}/{arm}"] = {"cpu_s": round(cpu, 1), "n_worlds": len(worlds), "N": 3, "H": len(req),
                                "exact": ev.get("R_exact"), "viol": ev.get("R_C0.75x3:viol"), "PVR": ev.get("PVR")}
        print(case, arm, out[f"{case}/{arm}"], flush=True)
(HERE.parent / "results" / "scale_probe_N3.json").write_text(json.dumps(out, indent=1, default=str))
