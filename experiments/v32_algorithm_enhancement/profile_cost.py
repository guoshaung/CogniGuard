"""P0: where does CG-C spend its time vs GP-CK / GP-C?  cProfile on v32 dev instances (no formal data).
Usage: python profile_cost.py SEED [SEED ...]  -> results/profile_cost.json (appends per seed)"""
import cProfile
import json
import pstats
import sys
import time

from common import CG, make_dev, HERE

FUNCS = {  # bucket -> (file suffix, function name)
    "float_solve": ("algos_fast.py", "float_solve"),
    "recon_active": ("algos_fast.py", "recon_active"),
    "unique_opt_proof": ("algos_fast.py", "unique_opt"),
    "exact_bland_replica": ("algos_fast.py", "exact_lp_v26"),
    "lp_rows_frozen": ("algos_fast.py", "lp_rows"),
    "lp_rows_cg_total": ("cgc_algo.py", "lp_rows_cg"),
    "cap_constraints": ("cgc_algo.py", "cap_constraints"),
    "cert_total": ("cgc_algo.py", "cert_cg"),
    "p_ok": ("algos.py", "p_ok"),
    "k2_ok": ("algos.py", "k2_ok"),
    "cap_ok": ("cgc_algo.py", "cap_ok"),
    "km2_groups": ("algos.py", "km2_groups"),
    "final_channel": ("algos.py", "final_channel"),
    "menu_total": ("algos_fast.py", "menu"),
    "build_rec_total": ("algos_fast.py", "build_rec"),
    "audit": ("algos.py", "audit"),
}


def buckets(prof):
    s = pstats.Stats(prof)
    out = {k: 0.0 for k in FUNCS}
    calls = {k: 0 for k in FUNCS}
    for (fn, _ln, name), (cc, nc, tt, ct, _callers) in s.stats.items():
        for k, (suf, nm) in FUNCS.items():
            if name == nm and fn.endswith(suf):
                out[k] += ct
                calls[k] += nc
    return out, calls, s.total_tt


def main():
    res = []
    for seed in map(int, sys.argv[1:]):
        inst = make_dev(seed, "1/2")
        for arm, pol in (("CG-C", CG.ARMS_CG["CG-C"]), ("GP-CK", CG.ARMS_GPK["GP-CK"]), ("GP-C", CG.ARMS_GP["GP-C"])):
            prof = cProfile.Profile()
            c0 = time.process_time()
            prof.enable()
            rec, raw, st = CG.run(inst, pol)
            prof.disable()
            cpu = time.process_time() - c0
            b, n, tot = buckets(prof)
            row = {"seed": seed, "arm": arm, "n_worlds": len(inst.I.Y), "cpu_s": cpu, "profile_total_s": tot,
                   "buckets_s": {k: round(v, 4) for k, v in b.items()}, "calls": n,
                   "levels": rec.get("levels"), "n_lp": rec.get("n_lp"), "tie": rec.get("tie"),
                   "stats_cg": dict(st)}
            res.append(row)
            print(seed, arm, round(cpu, 2), {k: round(v, 2) for k, v in b.items() if v > 0.01}, flush=True)
    out = HERE / "results" / "profile_cost.json"
    out.parent.mkdir(exist_ok=True)
    prev = json.loads(out.read_text()) if out.exists() else []
    out.write_text(json.dumps(prev + res, indent=1, default=str))


if __name__ == "__main__":
    main()
