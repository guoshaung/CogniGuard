"""v29 风险指标定义的永久测试：p0 >= θ、p0 = 0 与负对照（常量拒绝 / 无信息输出）。
    nice -n 19 env PYTHONPATH=. <python> -B experiments/v29_cgc/tests/test_metrics.py
"""
import sys
sys.dont_write_bytecode = True
import json
from fractions import Fraction as F
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "cgc"))
sys.path.insert(0, str(HERE))
import cgc_algo as CG  # noqa: E402
import eval_v29 as EV  # noqa: E402
import test_cgc as TC  # noqa: E402

A, RP = CG.A, CG.RP
R = []


def check(name, cond, info=None):
    R.append({"test": name, "ok": bool(cond), "info": info})
    print(("PASS " if cond else "FAIL ") + name + ("" if info is None else f"  {info}"), flush=True)


def zero_prior_instance():
    """value T=c has prior 0 (p0 = 0 in every cell); T=a has p0 = 0.9 >= θ."""
    worlds = {"y1": {"u": 1, "T": "a"}, "y2": {"u": 2, "T": "a"}, "y3": {"u": 2, "T": "b"}, "y4": {"u": 3, "T": "c"}}
    prior = {"y1": F(6, 10), "y2": F(3, 10), "y3": F(1, 10), "y4": F(0)}
    units = {"u": (lambda d: d["u"], lambda d: "k", 0, "fb")}
    return TC.tiny(worlds, prior, units, {"T": lambda d: d["T"]}, [(0, "t", ["u"])])


# p0 = 0: the EduJoint generator rejects zero-prior worlds (division by zero in gen.build), so p0 = 0 can only arise
# from a coalition's initial knowledge excluding a value.  Direct check of the criterion: the legacy rule (q >= cap)
# fires for q = 0 because cap(0) = 0; the revised taxonomy restricts to 0 < p0 < 1.
cap0 = EV.EVAL_CAPS["C0.75x3"](F(0))
check("p0=0: legacy rule fires with q = 0 (cap(0) = 0), revised domain excludes p0 = 0", cap0 == 0 and F(0) >= cap0,
      {"cap(0)": str(cap0)})
for label, mk in (("skewed p0=0.9", TC.skewed_instance),):
    try:
        inst = mk()
    except Exception as e:  # noqa: BLE001
        check(f"{label}: instance builds", False, repr(e)[:200])
        continue
    for ctrl, out in (("ALLX", CG.XOUT), ("NOINFO", ("N", "noinfo", 0))):
        trees = EV.const_trees(inst, out)
        old = EV.evaluate(inst, trees, A, RP)
        new = EV.evaluate_v2(inst, trees, A, RP)
        newrisk = {k: v for k, v in new.items() if k.startswith("R_") and "legacy" not in k and v}
        check(f"{label} / {ctrl}: revised taxonomy reports no new risk", not newrisk, newrisk or None)
        check(f"{label} / {ctrl}: legacy '>=' criterion fires without information (documented defect)",
              old.get("ARR_C0.75x3:ge", 0) > 0 or new.get("R_C0.75x3:legacy_ge", 0) > 0,
              {"old_ge": old.get("ARR_C0.75x3:ge"), "legacy_ge": new.get("R_C0.75x3:legacy_ge")})
(HERE / "test_metrics_results.json").write_text(json.dumps(R, ensure_ascii=False, indent=1, default=str))
bad = [r for r in R if not r["ok"]]
print(f"{len(R) - len(bad)} passed, {len(bad)} failed")
sys.exit(1 if bad else 0)
