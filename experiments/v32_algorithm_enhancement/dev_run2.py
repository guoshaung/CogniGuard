"""v32 round-2 development run (registered strata, ROUND2_REGISTRATION.md).  One low-priority process, BLAS
single-threaded, no paid API, no GPU.  Appends one row per (instance, arm) to results/r2_rows.jsonl and per-decision
logs to results/r2_cmp.jsonl / results/r2_decomp.jsonl.  Stops itself at the CPU cap (checked before every arm).
Usage: python dev_run2.py FIRST LAST CPU_CAP_S     (positions in gen32.run_order())"""
import json
import sys
import time
import traceback
from fractions import Fraction as F

from common import CG, EV, A, RP, HERE, EXP
import gen32
import r2_methods as M

sys.path.insert(0, str(EXP / "v28_review" / "near_certainty"))
import near_certainty as NC  # noqa: E402

TIGHT = {"TT-0.70x2.75": CG.Policy("C", F(7, 10), F(11, 4)), "TT-0.65x2.5": CG.Policy("C", F(13, 20), F(5, 2)),
         "TT-0.60x2.25": CG.Policy("C", F(3, 5), F(9, 4))}
ARMS = ["CG-C", "CG-C-Lite", "GP-C", *TIGHT, "A1-K", "A1-P", "A1-J", "A1-Jmax", "A1-K-Lite",
        "B1-K", "B1-P", "B2", "B3", "B4", "B4mix", "CMP", "DECOMP"]
TIMING_ONLY = ["A1-K-exact", "A1-J-exact"]          # round-1 exact stage 2, only on the timing-phase instances


def later_service(trees):
    H = len(trees) - 1
    if H < 2:
        return None
    vals = [float(sum(w for (y, h), w in trees[H].items() if h[t][1] != CG.XOUT)) for t in range(1, H)]
    return sum(vals) / len(vals)


def thash(trees):
    import hashlib
    return hashlib.sha256(repr(sorted((repr(k), str(v)) for k, v in trees[-1].items())).encode()).hexdigest()[:16]


def run_arm(inst, arm):
    if arm == "CG-C":
        _, raw, s = CG.run(inst, CG.MAIN)
        return raw["trees"], dict(s)
    if arm == "GP-C":
        _, raw, s = CG.run(inst, CG.ARMS_GP["GP-C"])
        return raw["trees"], dict(s)
    if arm in TIGHT:
        _, raw, s = CG.run(inst, TIGHT[arm])
        return raw["trees"], dict(s)
    if arm == "CG-C-Lite":
        return M.run_lite(inst)
    if arm in ("B1-K", "B1-P"):
        with CG.using(CG.MAIN, CG.Stats()):
            _, raw = RP.run_method({"B1-K": "K2|IMM", "B1-P": "P|IMM"}[arm], inst, "fast")
        return raw["trees"], {}
    if arm in ("B2", "B3", "B4", "B4mix"):
        return M.run_b(inst, arm)
    kind, mode, lite = {"A1-K": ("A1K", "fast", False), "A1-P": ("A1P", "fast", False),
                        "A1-J": ("A1J", "fast", False), "A1-Jmax": ("A1Jmax", "fast", False),
                        "A1-K-Lite": ("A1K", "fast", True), "A1-K-exact": ("A1K", "exact", False),
                        "A1-J-exact": ("A1J", "exact", False)}[arm]
    return M.run_stage2(inst, kind, mode, lite)


def metrics(inst, trees):
    Ut, cov = EV.task_judge(inst, trees)
    ev = EV.evaluate(inst, trees, A, RP, Ut)
    ev2 = EV.evaluate_v2(inst, trees, A, RP, Ut)
    nm = NC.unit_metrics(inst, trees, A)
    return {"SU_task": ev.get("SU_task"), "refuse": ev.get("refuse"), "later_service": later_service(trees),
            "task_coverage": float(cov),
            **{k: ev2.get(k) for k in ("R_exact", "R_C0.75x3:viol", "R_C0.75x3:sat", "R_C0.75x3:newge",
                                       "R_C0.5x2:newge", "R_abs0.75", "R_abs0.9", "PVR", "SSU_newge_task",
                                       "SSU_strict_task")},
            **{k: nm.get(k) for k in ("bgT_post", "bgT_prior", "bgT_gain", "bgS_post", "bgS_prior", "bgS_gain")}}


def clean(d):
    return {k: (float(v) if isinstance(v, (int, float, F)) else v) for k, v in d.items()}


def main():
    first, last, cap = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3])
    out = HERE / "results"
    rows_p, cmp_p, dec_p = out / "r2_rows.jsonl", out / "r2_cmp.jsonl", out / "r2_decomp.jsonl"
    done = set()
    if rows_p.exists():
        done = {(r["pos"], r["arm"]) for r in map(json.loads, rows_p.read_text().splitlines())}
    c_start = time.process_time()
    order = gen32.run_order(3)
    for pos in range(first, min(last + 1, len(order))):
        j, i = order[pos]
        inst = gen32.make(j, i)
        meta = {"pos": pos, "stratum": gen32.STRATA[j][0], "rep": i, "seed": inst.meta["v32_seed"],
                "tau": inst.meta["tau"], "class": inst.meta.get("class"), "n_worlds": len(inst.I.Y),
                "V1_prior": inst.meta["V1_prior"]}
        arms = ARMS + (TIMING_ONLY if pos < 5 else [])
        for arm in arms:
            if (pos, arm) in done:
                continue
            if time.process_time() - c_start > cap:
                print("CPU cap reached; stopping before", pos, arm, flush=True)
                return
            c0 = time.process_time()
            row = {**meta, "arm": arm}
            try:
                if arm == "CMP":
                    log, st = M.per_decision_compare(inst)
                    with cmp_p.open("a") as f:
                        f.write(json.dumps({**meta, "log": [clean(r) for r in log], "stats": clean(st)}) + "\n")
                elif arm == "DECOMP":
                    log, st = M.decomp2(inst)
                    with dec_p.open("a") as f:
                        f.write(json.dumps({**meta, "log": log, "stats": clean(st)}) + "\n")
                else:
                    trees, st = run_arm(inst, arm)
                    row.update(metrics(inst, trees))
                    row.update({"tree": thash(trees), "stats": clean(st)})
                row["status"] = "ok"
            except A.InvariantError as e:
                row.update({"status": "invariant_break", "error": str(e)[:300]})
            except Exception as e:                                            # noqa: BLE001
                row.update({"status": "error", "error": repr(e)[:300], "tb": traceback.format_exc()[-800:]})
            row["cpu_s"] = time.process_time() - c0
            with rows_p.open("a") as f:
                f.write(json.dumps(row, default=str) + "\n")
            print(pos, meta["stratum"], arm, row["status"], round(row["cpu_s"], 1), "U", row.get("SU_task"),
                  "guess", row.get("bgT_post"), "pg", row.get("bgS_gain"), flush=True)
    print("done; cpu", round(time.process_time() - c_start), flush=True)


if __name__ == "__main__":
    main()
