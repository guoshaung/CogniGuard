"""v32 small development comparison (dev seeds 832000–832059 only; no v29 formal data).
One low-priority process, single-threaded BLAS.  Writes results/dev_rows.jsonl (one row per instance x arm) and
results/dev_decomp.jsonl (CG-C saturation decomposition).  Stops itself at CPU_CAP seconds.
Usage: python dev_run.py N_SEEDS"""
import json
import sys
import time
from fractions import Fraction as F

from common import CG, EV, A, RP, FA, HERE, make_dev, EXP
import v32_methods as M

sys.path.insert(0, str(EXP / "v28_review" / "near_certainty"))
import near_certainty as NC  # noqa: E402

CPU_CAP = 45 * 60
TAU = "1/2"
TIGHT = {"TT-0.70x2.75": CG.Policy("C", F(7, 10), F(11, 4)), "TT-0.65x2.5": CG.Policy("C", F(13, 20), F(5, 2)),
         "TT-0.60x2.25": CG.Policy("C", F(3, 5), F(9, 4))}
ARMS = ["CG-C", "GP-C", *TIGHT, "A1", "A4-e0", "A4-e0.05", "CG-C-OPD"]


def later_service(trees):
    """mean over steps t >= 2 of P(output != X) (non-refused service of later requests)."""
    H = len(trees) - 1
    if H < 2:
        return None
    vals = []
    for t in range(1, H):
        vals.append(float(sum(w for (y, h), w in trees[H].items() if h[t][1] != CG.XOUT)))
    return sum(vals) / len(vals)


def run_arm(inst, arm):
    st = {}
    if arm == "CG-C":
        _, raw, s = CG.run(inst, CG.MAIN)
        return raw["trees"], dict(s)
    if arm == "GP-C":
        _, raw, s = CG.run(inst, CG.ARMS_GP["GP-C"])
        return raw["trees"], dict(s)
    if arm in TIGHT:
        _, raw, s = CG.run(inst, TIGHT[arm])
        return raw["trees"], dict(s)
    if arm == "CG-C-OPD":
        with CG.using(CG.MAIN, CG.Stats()):
            _, raw = RP.run_method("J2|OPD", inst, "fast")
        return raw["trees"], st
    kind, eps = {"A1": ("A1", 0), "A4-e0": ("A4", 0), "A4-e0.05": ("A4", 0.05)}[arm]
    trees, _, s = M.run_v32(inst, CG.MAIN, kind, eps)
    return trees, s


def main():
    n = int(sys.argv[1])
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    rows_p, dec_p = out / "dev_rows.jsonl", out / "dev_decomp.jsonl"
    done = set()
    if rows_p.exists():
        done = {(r["seed"], r["arm"]) for r in map(json.loads, rows_p.read_text().splitlines())}
    c_start = time.process_time()
    for seed in range(832000, 832000 + n):
        inst = make_dev(seed, TAU)
        for arm in ARMS + ["DECOMP"]:
            if (seed, arm) in done:
                continue
            if time.process_time() - c_start > CPU_CAP:
                print("CPU cap reached; stopping", flush=True)
                return
            c0 = time.process_time()
            if arm == "DECOMP":
                trees, log, st = M.run_decomp(inst, CG.MAIN)
                with dec_p.open("a") as f:
                    f.write(json.dumps({"seed": seed, "log": log, "stats": st,
                                        "cpu_s": time.process_time() - c0}) + "\n")
                with rows_p.open("a") as f:
                    f.write(json.dumps({"seed": seed, "arm": "DECOMP", "cpu_s": time.process_time() - c0}) + "\n")
                continue
            trees, st = run_arm(inst, arm)
            cpu = time.process_time() - c0
            Ut, cov = EV.task_judge(inst, trees)
            ev = EV.evaluate(inst, trees, A, RP, Ut)
            ev2 = EV.evaluate_v2(inst, trees, A, RP, Ut)
            nm = NC.unit_metrics(inst, trees, A)
            row = {"seed": seed, "tau": TAU, "arm": arm, "class": inst.meta.get("class"), "n_worlds": len(inst.I.Y),
                   "H": len(trees) - 1, "cpu_s": cpu, "stats": {k: (float(v) if isinstance(v, (int, float, F)) else v)
                                                              for k, v in st.items()},
                   "SU_task": ev.get("SU_task"), "SU_proxy": ev.get("SU_proxy"), "refuse": ev.get("refuse"),
                   "later_service": later_service(trees), "task_coverage": float(cov),
                   **{k: ev2.get(k) for k in ("R_exact", "R_C0.75x3:viol", "R_C0.75x3:sat", "R_C0.75x3:newge",
                                              "R_C0.5x2:newge", "R_abs0.75", "R_abs0.9", "PVR", "SSU_newge_task",
                                              "SSU_strict_task", "SSU_viol_task")},
                   **{k: nm.get(k) for k in ("bgT_post", "bgT_prior", "bgT_gain", "bgS_post", "bgS_prior", "bgS_gain")}}
            with rows_p.open("a") as f:
                f.write(json.dumps(row, default=str) + "\n")
            print(seed, arm, round(cpu, 1), "U", row["SU_task"], "sat", row["R_C0.75x3:sat"], "guess", row["bgT_post"],
                  flush=True)
    print("done; total cpu", round(time.process_time() - c_start), flush=True)


if __name__ == "__main__":
    main()
