"""Aggregate slot-level inference metrics into per-source tables (each source separately; never pooled across
sources). Slot = (unit, sequence, view); every slot has probability mass 1, so group means are equal-weight
means over slots. Output: ../tables_mi.csv, ../tables_multi.csv, ../validation.json
"""
from __future__ import annotations

import csv
import glob
import gzip
import json
import math
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import infer_core as IC  # noqa: E402

RAW = os.path.join(HERE, "..", "raw")
OUTD = os.path.join(HERE, "..")
EDU_UNITS = "/Users/MBP/Exp/CogniGuard/worktrees/v21-p0p1/experiments/v21_edu_p1/results/edu_main_units.csv"
PARTIAL = []
MEAN = ["I_YD", "I_D", "I_Y", "I_DgY", "I_YgD", "step_O", "step_D", "step_Y", "step_DgY", "V1_prior", "V1_post",
        "V1_gain_add", "V1_gain_mult", "pos_true", "cond_inc_true", "pos_worst", "cond_inc_worst", "hist_max_V1",
        "hist_max_p_true", "cum_viol_rel", "cum_viol_fixed_tau", "lit_V1_claimed", "lit_guess_actual",
        "lit_eff_info", "dil", "I_C0"]
MAX = ["I_D", "I_DgY", "max_inc_true", "max_inc_worst", "amp_true_max", "V1_gain_mult", "signed_abs_max",
       "cum_viol_rel"]


def fl(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("nan")


def read(pattern):
    rows = []
    for p in sorted(glob.glob(os.path.join(RAW, pattern))):
        op = gzip.open if p.endswith(".gz") else open
        with op(p, "rt") as h:
            try:
                for r in csv.DictReader(h):
                    rows.append(r)
            except EOFError:
                PARTIAL.append(os.path.basename(p))
    return rows


def group(rows, keyf, label):
    g = defaultdict(list)
    for r in rows:
        k = keyf(r)
        if k is not None:
            g[k].append(r)
    out = []
    for k, rs in sorted(g.items(), key=lambda kv: tuple(map(str, kv[0]))):
        d = {"source": label, "group": "|".join(map(str, k)), "n_slots": len(rs)}
        for m in MEAN:
            vals = [fl(r.get(m)) for r in rs]
            vals = [v for v in vals if v == v]
            d[m] = sum(vals) / len(vals) if vals else float("nan")
        for m in MAX:
            vals = [fl(r.get(m)) for r in rs]
            vals = [v for v in vals if v == v and not math.isinf(v)]
            d["max_" + m] = max(vals) if vals else float("nan")
        syd = sum(fl(r["I_YD"]) for r in rs)
        d["D_share"] = sum(fl(r["I_D"]) for r in rs) / syd if syd > 0 else float("nan")
        d["DgY_share"] = sum(fl(r["I_DgY"]) for r in rs) / syd if syd > 0 else float("nan")
        d["frac_slots_I_D_pos"] = sum(fl(r["I_D"]) > 1e-9 for r in rs) / len(rs)
        d["frac_slots_I_DgY_pos"] = sum(fl(r["I_DgY"]) > 1e-9 for r in rs) / len(rs)
        d["check_YD_bijection_maxdiff"] = max(abs(fl(r["I_YD"]) - fl(r["I_YD_check"])) for r in rs)
        d["n_branches"] = sum(int(fl(r["n_branches"])) for r in rs)
        d["w_mean_V1_all_branches"] = sum(fl(r["sum_w_v1_all"]) for r in rs) / sum(fl(r["m"]) for r in rs)
        out.append(d)
    return out


def amp_rows(path, label, keymap=lambda k: k):
    out = []
    if not os.path.exists(path):
        return out
    amp = json.load(open(path))
    acc = {}
    for k, (ho, hs) in amp.items():
        kk = keymap(k)
        a = acc.setdefault(kk, [{}, {}])
        IC.merge_hist(a[0], {float(z): v for z, v in ho.items()})
        IC.merge_hist(a[1], {float(z): v for z, v in hs.items()})
    for kk, (ho, hs) in sorted(acc.items()):
        qo = IC.wquant(ho, [0.5, 0.9, 0.99]) if ho else [float("nan")] * 3
        qs = IC.wquant(hs, [0.5, 0.9, 0.99]) if hs else [float("nan")] * 3
        out.append({"source": label, "group": kk, "amp_o_p50": qo[0], "amp_o_p90": qo[1], "amp_o_p99": qo[2],
                    "amp_s_p50": qs[0], "amp_s_p90": qs[1], "amp_s_p99": qs[2],
                    "amp_max": max(ho) if ho else float("nan")})
    return out


def merge_amp(files):
    acc = {}
    for p in files:
        for k, (ho, hs) in json.load(open(p)).items():
            a = acc.setdefault(k, [{}, {}])
            IC.merge_hist(a[0], ho)
            IC.merge_hist(a[1], hs)
    return acc


def main():
    tables, amps, val = [], [], {}
    # ---------------------------------------------------------------- DS / G5
    ds = read("ds_slots_*.csv.gz")
    if ds:
        tables += group(ds, lambda r: (r["arm"],), "DS")
        tables += group(ds, lambda r: (r["arm"],) if r["g5"] == "True" else None, "G5(DS subset)")
        json.dump(merge_amp(glob.glob(os.path.join(RAW, "ds_amp_*.json"))), open(os.path.join(RAW, "_ds_amp.json"), "w"))
        amps += amp_rows(os.path.join(RAW, "_ds_amp.json"), "DS")
        val["DS_units"] = len({(r["seed"], r["tau"]) for r in ds})
        val["G5_units"] = len({(r["seed"], r["tau"]) for r in ds if r["g5"] == "True"})
    # ---------------------------------------------------------------- D1 / FIFTH
    for lab, pat in (("D1", "d1_slots.csv.gz"), ("D1FIFTH", "fifth_slots.csv.gz")):
        rows = read(pat)
        if not rows:
            continue
        tables += group(rows, lambda r: (r["arm"], "|c|=" + r["coalition_size"]), lab)
        amps += amp_rows(os.path.join(RAW, pat.replace("slots.csv.gz", "amp.json")), lab)
        un = read(pat.replace("slots", "union"))
        per_unit = defaultdict(list)
        for r in un:
            per_unit[(r["arm"], r["seed"], r["tau"])].append(fl(r["union_cum_viol_rel"]))
        ua = defaultdict(list)
        for (arm, _, _), v in per_unit.items():
            ua[arm].append(sum(v) / len(v))
        val[lab + "_union_prior_viol_mass_unit_mean"] = {a: sum(v) / len(v) for a, v in ua.items()}
        val[lab + "_units"] = {a: len(v) for a, v in ua.items()}
    # ---------------------------------------------------------------- EDU
    edu = read("edu*_slots.csv.gz")
    sens_ids = {cfg: f"S{n + 1:02d}" for n, cfg in
                enumerate(sorted({r["seed"] for r in edu if r["scenario"].startswith("SENS")}))}

    def sid(r):
        return f"{r['scenario']}-{sens_ids[r['seed']]}" if r["scenario"].startswith("SENS") else r["unit"]
    for r in edu:
        r["unit"] = sid(r)
    if edu:
        tables += group(edu, lambda r: (r["scenario"], r["tau"], r["arm"]), "EDU")
        acc = merge_amp(glob.glob(os.path.join(RAW, "edu*_amp.json")))
        json.dump(acc, open(os.path.join(RAW, "_edu_amp.json"), "w"))
        amps += amp_rows(os.path.join(RAW, "_edu_amp.json"), "EDU", keymap=lambda k: k.rsplit("|", 1)[0])
        ref = {(r["unit"], r["arm"], r["tau"]): r for r in csv.DictReader(open(EDU_UNITS))}
        pg, dl = defaultdict(float), defaultdict(lambda: -9.0)
        for r in edu:
            k = (r["unit"], r["arm"], r["tau"])
            pg[k] = max(pg[k], fl(r["V1_post"]))
            dl[k] = max(dl[k], fl(r["dil"]))
        un = {}
        for r in read("edu*_union.csv.gz"):
            if r["scenario"].startswith("SENS"):
                r["unit"] = f"{r['scenario']}-{sens_ids[r['unit'].split('-', 1)[1]]}"
            un[(r["unit"], r["arm"], r["tau"])] = fl(r["union_cum_viol_rel"])
        bad = 0
        for k in pg:
            R = ref[k]
            if max(abs(pg[k] - fl(R["post_guess"])), abs(dl[k] - fl(R["dil"])),
                   abs(un[k] - fl(R["p_inf_viol"]))) > 1e-9:
                bad += 1
        val["EDU_check_post_guess_dil_pinfviol"] = {"cells": len(pg), "mismatch": bad}
        val["EDU_units_by_scenario"] = defaultdict(int)
        for u in {(r["scenario"], r["unit"]) for r in edu}:
            val["EDU_units_by_scenario"][u[0]] += 1
    # ---------------------------------------------------------------- OpenMAIC
    om = read("openmaic_slots.csv")
    if om:
        tables += group(om, lambda r: (r["arm"],), "OPENMAIC")
        tables += group(om, lambda r: (r["arm"], "|c|=" + r["coalition_size"]), "OPENMAIC")
        ex = json.load(open(os.path.join(RAW, "openmaic_extra.json")))
        json.dump(ex["amp"], open(os.path.join(RAW, "_om_amp.json"), "w"))
        amps += amp_rows(os.path.join(RAW, "_om_amp.json"), "OPENMAIC")
    cols = list(tables[0].keys())
    with open(os.path.join(OUTD, "tables_all.csv"), "w", newline="") as h:
        w = csv.DictWriter(h, fieldnames=cols)
        w.writeheader()
        w.writerows(tables)
    if amps:
        with open(os.path.join(OUTD, "tables_amplification.csv"), "w", newline="") as h:
            w = csv.DictWriter(h, fieldnames=list(amps[0].keys()))
            w.writeheader()
            w.writerows(amps)
    val["partial_files_at_aggregation"] = PARTIAL
    json.dump(val, open(os.path.join(OUTD, "validation.json"), "w"), indent=1, default=dict)
    print(json.dumps(val, indent=1, default=dict))


if __name__ == "__main__":
    main()
