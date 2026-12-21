"""Round-4 fixed-threshold development run for the sample-size analysis (SAMPLE_SIZE_AND_POWER.md).
Registered before running: layer-1 dev seeds 832400-832459 (never used before), tau in {1/2, 3/4} (the v29 fixed
main condition), arms CG-C and A1-J (fast), plus the Q-J per-decision comparison along CG-C's tree.  Appends one row
per (seed, tau) to results/power_dev.jsonl.  Usage: python power_dev.py FIRST LAST CPU_CAP_S"""
import json
import sys
import time
from fractions import Fraction as F

from common import CG, EV, A, RP, HERE, EXP
import r2_methods as M
import sep_baselines as SB

sys.path.insert(0, str(EXP / "v28_review" / "near_certainty"))
import near_certainty as NC  # noqa: E402

SEEDS = (832400, 832459)


def make(seed, tau):
    import gen
    olo, ohi = gen.SEED_LO, gen.SEED_HI
    gen.SEED_LO, gen.SEED_HI = SEEDS
    try:
        inst = gen.layer1(seed)
    finally:
        gen.SEED_LO, gen.SEED_HI = olo, ohi
    inst.I.tau = F(tau)
    return inst


def metr(inst, trees):
    Ut, cov = EV.task_judge(inst, trees)
    ev = EV.evaluate(inst, trees, A, RP, Ut)
    ev2 = EV.evaluate_v2(inst, trees, A, RP, Ut)
    nm = NC.unit_metrics(inst, trees, A)
    f = lambda v: None if v is None else float(v)                                         # noqa: E731
    return {"SU_task": f(ev.get("SU_task")), "refuse": f(ev.get("refuse")), "R_exact": f(ev2.get("R_exact")),
            "viol": f(ev2.get("R_C0.75x3:viol")), "PVR": f(ev2.get("PVR")),
            **{k: f(nm.get(k)) for k in ("bgT_post", "bgT_prior", "bgS_post", "bgS_prior")}}


def main():
    a, b, cap = int(sys.argv[1]), int(sys.argv[2]), float(sys.argv[3])
    out = HERE / "results" / "power_dev.jsonl"
    done = set()
    if out.exists():
        done = {(r["seed"], r["tau"]) for r in map(json.loads, out.read_text().splitlines())}
    c_start = time.process_time()
    for seed in range(a, b + 1):
        for tau in ("1/2", "3/4"):
            if (seed, tau) in done:
                continue
            if time.process_time() - c_start > cap:
                print("CPU cap reached", seed, tau, flush=True)
                return
            inst = make(seed, tau)
            row = {"seed": seed, "tau": tau, "class": inst.meta.get("class"), "n_worlds": len(inst.I.Y),
                   "V1_prior": inst.meta.get("V1_prior")}
            c0 = time.process_time()
            _, raw, _ = CG.run(inst, CG.MAIN)
            row["CG-C"] = metr(inst, raw["trees"])
            row["cpu_cgc"] = time.process_time() - c0
            c0 = time.process_time()
            tj, st = M.run_stage2(inst, "A1J", "fast")
            row["A1-J"] = metr(inst, tj)
            row["cpu_a1j"] = time.process_time() - c0
            row["a1j_stats"] = {k: float(v) for k, v in st.items()}
            c0 = time.process_time()
            log, _ = SB.per_decision(inst)
            row["cpu_pd"] = time.process_time() - c0
            H = len(inst.seq)
            row["QJ"] = {"H": H, "decisions": len(log),
                         "dJ_same": sum(d["mass"] * (d["B5"] - d["B4mix-same"]) for d in log) / H,
                         "dJ_sel": sum(d["mass"] * (d["B5"] - d["SEP-Select"]) for d in log) / H,
                         "dJ_cross": sum(d["mass"] * (d["B5"] - d["B4mix-cross"]) for d in log) / H,
                         "strict_mass_same": sum(d["mass"] for d in log if d["B5"] > d["B4mix-same"] + 1e-12) / H,
                         "rescue_mass_same": sum(d["mass"] for d in log if d["B5"] > 1e-12 and d["B4mix-same"] <= 1e-12) / H,
                         "neg_same": sum(1 for d in log if d["B4mix-same"] > d["B5"] + 1e-12),
                         "cross_gt_b5": sum(1 for d in log if d["B4mix-cross"] > d["B5"] + 1e-12)}
            with out.open("a") as f:
                f.write(json.dumps(row) + "\n")
            print(seed, tau, round(row["cpu_cgc"] + row["cpu_a1j"] + row["cpu_pd"], 1), flush=True)


if __name__ == "__main__":
    main()
