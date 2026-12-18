"""v28 审查：κ 探索性开发验证（只用既有开发实例；探索参数，不是正式阈值）。

对每个开发实例运行 J2|IMM（KM-v2 + IMMEDIATE）于 κ ∈ {0.999, 0.99, 0.95, 0.90, 0.75}，以及参照臂
J1|IMM、P|IMM、MOD、NONE（与 κ 无关）。指标用 near_certainty.unit_metrics（同口径）+ 正式审计记录。
不修改任何冻结代码：κ 通过运行时设置 run_phase1.KAPPA_MAIN 传入（run_method 在调用时读取该模块常量）。
单进程，`nice -n 19`。

    nice -n 19 env PYTHONPATH=. /Users/MBP/Exp/CogniGuard/.project/.venv-langgraph/bin/python -B \
        experiments/v28_review/dev_kappa/dev_kappa.py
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
EXP = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "near_certainty"))
sys.path.insert(0, str(EXP / "v26_algo" / "impl"))
import near_certainty as NC  # noqa: E402  (sets the v27 paths)
import run_phase1 as RP  # noqa: E402
import algos_fast as FA  # noqa: E402
import dev_run as DR  # noqa: E402  (read-only: instance specs)

KAPPAS = (F(999, 1000), F(99, 100), F(95, 100), F(9, 10), F(3, 4))
REFS = ("J1|IMM", "P|IMM", "MOD", "NONE")
# instance set fixed before running (v28 §6): three S4 cases, multi-hidden-state / Horn / multi-recipient stress
# templates, the single-point stress instance T3b, ordinary layer-1 dev instances and negative controls.
SPECS = ([("NEW", s) for s in (680069, 680076, 680082)]
         + [("V25", ("L2", (tpl, 650102))) for tpl in ("w_horn", "f5_multi_recipient", "f1_substitution", "f2_conditional_degrade", "s0_normal")]
         + [("V25", ("L3", "T3b"))]
         + [("NEW", s) for s in range(680000, 680012)]
         + [("V25", ("CTRL", s)) for s in (650200, 650201)])


def label(spec):
    k, a = spec
    return f"{k}/{a}" if not isinstance(a, tuple) else f"{k}/{a[0]}/{a[1] if not isinstance(a[1], tuple) else '/'.join(map(str, a[1]))}"


def main():
    import gen
    have = set(gen.L2)
    out, errs = [], []
    c0 = time.process_time()
    for spec in SPECS:
        if spec[0] == "V25" and spec[1][0] == "L2" and spec[1][1][0] not in have:
            errs.append({"inst": label(spec), "err": "template not in gen.L2"})
            continue
        try:
            inst = DR.make(spec)
        except Exception as e:  # noqa: BLE001
            errs.append({"inst": label(spec), "err": f"make: {e!r}"[:200]})
            continue
        if not NC.target_partition(inst):
            errs.append({"inst": label(spec), "err": "no KM-v2 target atoms"})
            continue
        cls = inst.meta.get("class")
        runs = [("J2|IMM", k) for k in KAPPAS] + [(m, None) for m in REFS]
        for code, k in runs:
            RP.KAPPA_MAIN = k if k is not None else F(999, 1000)
            c1 = time.process_time()
            try:
                rec, raw = RP.run_method(code, inst, "fast")
            except Exception as e:  # noqa: BLE001
                errs.append({"inst": label(spec), "method": code, "kappa": str(k), "err": repr(e)[:200]})
                continue
            m = NC.unit_metrics(inst, raw["trees"], FA.A)
            row = {"inst": label(spec), "class": cls, "n_worlds": len(inst.I.Y), "tau": str(inst.I.tau),
                   "method": code, "kappa": str(k) if k is not None else "",
                   "km2_mass": float(F(rec["km2_mass"])), "km1_mass": float(F(rec["km1_mass"])),
                   "p_mass": float(F(rec["p_mass"])), "U_b": float(F(rec["U_b"])), "CU_b": float(F(rec["CU_b"])),
                   "JTS_b": float(F(rec["JTS_b"])), "rate_X": float(F(rec["rates"]["X"])),
                   "rate_D": float(F(rec["rates"]["D"])), "cpu_s": time.process_time() - c1,
                   "contract_ok": rec["contract_ok"]}
            row.update(m)
            out.append(row)
            print(label(spec), code, k, f"{row['cpu_s']:.1f}s", flush=True)
    RP.KAPPA_MAIN = F(999, 1000)
    (HERE / "results").mkdir(exist_ok=True)
    keys = []
    for r in out:
        for kk in r:
            if kk not in keys:
                keys.append(kk)
    with open(HERE / "results" / "dev_kappa.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys, restval="")
        w.writeheader()
        w.writerows(out)
    (HERE / "results" / "dev_kappa_meta.json").write_text(json.dumps(
        {"rows": len(out), "errors": errs, "cpu_s": time.process_time() - c0,
         "note": "探索性开发验证；κ 不是正式阈值；只用既有开发实例"}, ensure_ascii=False, indent=1))
    print("done", len(out), "rows", len(errs), "errors", f"cpu={time.process_time() - c0:.0f}s")


if __name__ == "__main__":
    main()
