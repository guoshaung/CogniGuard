"""EDU-P1 analysis: tables by scenario x arm, equivalence check, de-identified CSV export.

Usage: PYTHONPATH=. <venv>/python -m experiments.v21_edu_p1.analyze_edu dev|main
Outputs: results/analysis_<stage>.json, results/edu_<stage>_units.csv, results/edu_<stage>_summary.csv
CSV contain only synthetic ids (scenario code + running index) and numbers.
"""

from __future__ import annotations

import csv
import gzip
import json
import random
import statistics
import sys
from pathlib import Path

from experiments.v21_edu_p1 import edu_core as EC

HERE = Path(__file__).parent
METRICS = ("p_comb_leak", "p_inf_viol", "post_guess", "dV", "dil", "normal_success", "safe_success", "refusal",
           "utility", "p_x2_exceed", "x2_max_post", "viol_branches", "max_excess")
CI_METRICS = ("p_comb_leak", "p_inf_viol", "safe_success", "utility", "dil")
SCN_ORDER = ("E0", "E1", "E2", "E3", "E4", "SENS_SKEW", "SENS_UNIF")


def boot_ci(xs, reps=2000, seed=20261216):
    if len(xs) < 2:
        return (xs[0], xs[0]) if xs else (None, None)
    rng = random.Random(seed)
    n = len(xs)
    ms = sorted(sum(xs[rng.randrange(n)] for _ in range(n)) / n for _ in range(reps))
    return ms[int(0.025 * reps)], ms[int(0.975 * reps) - 1]


def status(a):
    if not a.get("float_exact_support_ok", False) or a["cert"]["x_fail"] > 0:
        return "EVIDENCE_INVALID"
    return "VIOLATION" if (a["p_comb_leak"] > 0 or a["p_inf_viol"] > 0) else "PASS"


def load(stage):
    with gzip.open(HERE / "results" / f"edu_{stage}_raw.json.gz", "rt") as h:
        return json.load(h)


def analyze(stage):
    D = load(stage)
    rows = D["rows"]
    errors = [r for r in rows if "error" in r]
    ok = [r for r in rows if "error" not in r]
    sens_ids = {cfg: f"S{n + 1:02d}" for n, cfg in enumerate(sorted({r["seed"] for r in ok
                                                                       if r["scenario"].startswith("SENS")}))}

    def sid(r):
        return f"{r['scenario']}-{sens_ids[r['seed']]}" if r["scenario"].startswith("SENS") else f"{r['scenario']}-{r['seed']}"

    units, agg, equiv, excluded = [], {}, {}, {}
    for r in ok:
        scn = r["scenario"]
        for tau in ("0.5", "0.75"):
            if tau not in r["res"]:
                excluded[(scn, tau)] = excluded.get((scn, tau), 0) + 1
                continue
            res = r["res"][tau]
            e = equiv.setdefault((scn, tau), {"n": 0, "seq_eq": 0, "opd_eq": 0})
            e["n"] += 1
            e["seq_eq"] += res["_equiv"]["SEQ_CP_eq_IMM"]
            e["opd_eq"] += res["_equiv"]["OPD_eq_IMM"]
            for arm in EC.ARMS:
                a = res[arm]
                u = {"unit": sid(r), "scenario": scn, "tau": tau, "arm": arm, "status": status(a)}
                for m in METRICS:
                    u[m] = a[m]
                lat = a["lat"] or {"n": 0, "sum": 0.0, "p95": None, "max": None}
                u["lat_n"], u["lat_sum_ms"], u["lat_p95_ms"], u["lat_max_ms"] = lat["n"], lat["sum"], lat["p95"], lat["max"]
                u["mem_peak_kib"] = a.get("mem_peak_kib")
                u["build_ms"] = a["build_ms"]
                u["seq_eq_imm"] = res["_equiv"]["SEQ_CP_eq_IMM"] if arm == "SEQ_CP" else None
                units.append(u)
                agg.setdefault((scn, tau, arm), []).append(u)
    summary = []
    for (scn, tau, arm), us in sorted(agg.items(), key=lambda kv: (SCN_ORDER.index(kv[0][0]), kv[0][1],
                                                                   EC.ARMS.index(kv[0][2]))):
        s = {"scenario": scn, "tau": tau, "arm": arm, "n_units": len(us)}
        for m in METRICS:
            xs = [u[m] for u in us if u[m] is not None]
            s[m + "_mean"] = statistics.fmean(xs) if xs else None
        s["dil_max"] = max(u["dil"] for u in us)
        s["x2_max_post_max"] = max(u["x2_max_post"] for u in us)
        s["units_comb_leak"] = sum(u["p_comb_leak"] > 0 for u in us)
        s["units_inf_viol"] = sum(u["p_inf_viol"] > 0 for u in us)
        s["units_x2_exceed"] = sum(u["p_x2_exceed"] > 0 for u in us)
        for st in ("PASS", "VIOLATION", "EVIDENCE_INVALID"):
            s["n_" + st] = sum(u["status"] == st for u in us)
        for m in CI_METRICS:
            lo, hi = boot_ci([u[m] for u in us])
            s[m + "_ci_lo"], s[m + "_ci_hi"] = lo, hi
        n = sum(u["lat_n"] for u in us)
        s["lat_mean_ms"] = sum(u["lat_sum_ms"] for u in us) / n if n else None
        p95 = [u["lat_p95_ms"] for u in us if u["lat_p95_ms"] is not None]
        s["lat_p95_median_ms"] = statistics.median(p95) if p95 else None
        s["lat_max_ms"] = max((u["lat_max_ms"] for u in us if u["lat_max_ms"] is not None), default=None)
        mem = [u["mem_peak_kib"] for u in us if u["mem_peak_kib"] is not None]
        s["mem_units"] = len(mem)
        s["mem_peak_kib_median"] = statistics.median(mem) if mem else None
        s["mem_peak_kib_max"] = max(mem) if mem else None
        summary.append(s)
    out = {"stage": stage, "seconds": D["seconds"], "rows": len(rows), "errors": len(errors),
           "error_samples": [{k: e[k] for k in ("scenario", "seed", "error")} for e in errors[:5]],
           "excluded_by_tau_filter": {f"{k[0]}|{k[1]}": v for k, v in excluded.items()},
           "equivalence": {f"{k[0]}|{k[1]}": v for k, v in sorted(equiv.items())},
           "maxrss_kib_max": max((r.get("maxrss_kib", 0) for r in ok), default=None),
           "summary": summary}
    (HERE / "results" / f"analysis_{stage}.json").write_text(json.dumps(out, indent=1) + "\n")
    with open(HERE / "results" / f"edu_{stage}_units.csv", "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(units[0]))
        w.writeheader()
        w.writerows(units)
    with open(HERE / "results" / f"edu_{stage}_summary.csv", "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)
    print(json.dumps({k: v for k, v in out.items() if k != "summary"}, indent=1))
    return out


def table(out, tau, cols=("p_comb_leak", "p_inf_viol", "post_guess", "dV", "dil", "normal_success",
                          "safe_success", "refusal", "utility", "p_x2_exceed")):
    lines = []
    for s in out["summary"]:
        if s["tau"] != tau:
            continue
        vals = " ".join(f"{s[c + '_mean']:.4f}" if s[c + "_mean"] is not None else "  -   " for c in cols)
        lines.append(f"{s['scenario']:10s} {s['arm']:9s} n={s['n_units']:4d} {vals} lat={s['lat_mean_ms']:.3f} "
                     f"mem={s['mem_peak_kib_median']} cl={s['units_comb_leak']} iv={s['units_inf_viol']}")
    return "\n".join(lines)


if __name__ == "__main__":
    o = analyze(sys.argv[1])
    for t in ("0.75", "0.5"):
        print("tau", t)
        print(table(o, t))
