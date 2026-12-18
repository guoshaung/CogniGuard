"""v29 开发验证：九组正式比较臂在开发实例上的统一外部评价、任务判定器与计时（不用正式种子）。
实例：v28 第一轮 22 个既有开发实例 + 未使用开发种子 680200–680219（v28 r2 已用于探索，属开发段）。
单进程 nice 19。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import csv  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "cgc"))
import cgc_algo as CG  # noqa: E402
import eval_v29 as EV  # noqa: E402
sys.path.insert(0, str(CG.EXP / "v28_review" / "near_certainty"))
import near_certainty as NC  # noqa: E402
import dev_run as DR  # noqa: E402

RP, A = CG.RP, CG.A
OLD = ([("NEW", s) for s in (680069, 680076, 680082)]
       + [("V25", ("L2", (tpl, 650102))) for tpl in ("w_horn", "f5_multi_recipient", "f1_substitution",
                                                      "f2_conditional_degrade", "s0_normal")]
       + [("NEW", s) for s in range(680000, 680012)]
       + [("V25", ("CTRL", s)) for s in (650200, 650201)])
ARMS = ["NONE", "K2|IMM", "P|IMM", "MOD", "J1|IMM", "J2|IMM", "CG-A", "CG-B", "CG-C"]


def new_seed(seed):
    import gen
    lo, hi = gen.SEED_LO, gen.SEED_HI
    gen.SEED_LO, gen.SEED_HI = 680200, 680239
    try:
        return gen.layer1(seed)
    finally:
        gen.SEED_LO, gen.SEED_HI = lo, hi


def main():
    specs = [("OLD", s) for s in OLD] + [("NEWSEED", s) for s in range(680200, 680220)]
    rows, errs = [], []
    c0 = time.process_time()
    for src, spec in specs:
        inst = DR.make(spec) if src == "OLD" else new_seed(spec)
        if not NC.target_partition(inst):
            errs.append({"inst": repr(spec), "err": "no target atoms"})
            continue
        for arm in ARMS:
            c1 = time.process_time()
            try:
                if arm.startswith("CG-"):
                    rec, raw, st = CG.run(inst, CG.ARMS_CG[arm])
                else:
                    rec, raw = RP.run_method(arm, inst, "fast")
                    st = {}
            except Exception as e:  # noqa: BLE001
                errs.append({"inst": repr(spec), "arm": arm, "err": repr(e)[:300]})
                continue
            cpu = time.process_time() - c1
            Ut, cov = EV.task_judge(inst, raw["trees"])
            ev = EV.evaluate(inst, raw["trees"], A, RP, Ut)
            nm = NC.unit_metrics(inst, raw["trees"], A)
            rows.append({"inst": f"{src}:{spec}", "src": src, "class": inst.meta.get("class"),
                         "n_worlds": len(inst.I.Y), "arm": arm, "cpu_s": round(cpu, 3),
                         "task_coverage": float(cov), "bg_post": nm["bgT_post"], "bg_prior": nm["bgT_prior"],
                         "bg_gain": nm["bgT_gain"], "cert_cap_reject": st.get("cert_cap_reject", 0),
                         "cur_above_cap": st.get("cur_above_cap", 0), **ev})
        print(src, spec, f"cpu={time.process_time() - c0:.0f}s", flush=True)
    (HERE / "results").mkdir(exist_ok=True)
    keys = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    with open(HERE / "results" / "dev_v29.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys, restval="")
        w.writeheader()
        w.writerows(rows)
    # summary: instance-equal means per arm
    summ = []
    for arm in ARMS:
        rs = [r for r in rows if r["arm"] == arm]
        d = {"arm": arm, "n": len(rs)}
        for k in ("SU_proxy", "SU_task", "task_coverage", "refuse", "PVR", "ARR_exact", "ARR_C0.75x3:gt",
                  "ARR_C0.75x3:eq", "ARR_C0.75x3:ge", "ex_C0.75x3:ge", "ARR_C0.5x2:ge", "ARR_C0.9x5:ge",
                  "ARR_abs0.75:ge", "ARR_abs0.9:ge", "ARR_abs0.99:ge", "SSU_exact_proxy", "SSU_risk_proxy",
                  "SSU_riskstrict_proxy", "SSU_exact_task", "SSU_risk_task", "bg_post", "bg_prior", "bg_gain", "cpu_s"):
            vals = [float(r[k]) for r in rs if r.get(k) not in ("", None)]
            d[k] = round(sum(vals) / len(vals), 4) if vals else ""
        summ.append(d)
    with open(HERE / "results" / "dev_v29_summary.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(summ[0]))
        w.writeheader()
        w.writerows(summ)
    (HERE / "results" / "dev_v29_meta.json").write_text(json.dumps({"rows": len(rows), "errors": errs,
                                                                     "cpu_s": time.process_time() - c0}, indent=1))
    for d in summ:
        print(d)


if __name__ == "__main__":
    main()
