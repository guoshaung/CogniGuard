"""Summarise the v32 dev comparison: DEV_COMPARISON.csv (instance x arm), arm means with paired differences vs
CG-C (seed bootstrap 2,000, descriptive only) and the CG-C saturation decomposition."""
import csv
import json
import random
from collections import defaultdict

from common import HERE

R = HERE / "results"
METRICS = ["SU_task", "later_service", "refuse", "bgT_post", "bgT_gain", "bgS_post", "bgS_gain", "R_exact",
           "R_C0.75x3:viol", "R_C0.75x3:sat", "R_C0.75x3:newge", "R_C0.5x2:newge", "R_abs0.75", "R_abs0.9", "PVR",
           "SSU_newge_task", "cpu_s"]


def main():
    rows = [json.loads(l) for l in (R / "dev_rows.jsonl").read_text().splitlines()]
    rows = [r for r in rows if r["arm"] != "DECOMP"]
    by = defaultdict(dict)
    for r in rows:
        by[r["seed"]][r["arm"]] = r
    arms = list(dict.fromkeys(r["arm"] for r in rows))
    seeds = sorted(s for s, d in by.items() if all(a in d for a in arms))       # complete instances only
    with open(HERE / "DEV_COMPARISON.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["seed", "arm", "class", "n_worlds", "H"] + METRICS + ["stage2_used", "stage2_same", "lp2"])
        for s in seeds:
            for a in arms:
                r = by[s][a]
                st = r.get("stats") or {}
                w.writerow([s, a, r["class"], r["n_worlds"], r["H"]] + [r.get(m) for m in METRICS]
                           + [st.get("stage2_used", ""), st.get("stage2_same", ""), st.get("lp2", "")])
    rng = random.Random(20261220)
    summ = {"n_instances": len(seeds), "arms": {}}
    for a in arms:
        d = {}
        for m in METRICS:
            xs = [by[s][a][m] for s in seeds if by[s][a].get(m) is not None]
            if not xs:
                continue
            d[m] = sum(xs) / len(xs)
            if a != "CG-C":
                diffs = [by[s][a][m] - by[s]["CG-C"][m] for s in seeds
                         if by[s][a].get(m) is not None and by[s]["CG-C"].get(m) is not None]
                if diffs:
                    bs = sorted(sum(rng.choice(diffs) for _ in diffs) / len(diffs) for _ in range(2000))
                    d[m + "_diff_vs_CGC"] = [sum(diffs) / len(diffs), bs[49], bs[1949]]
        same = sum(1 for s in seeds if by[s][a].get("bgT_post") == by[s]["CG-C"].get("bgT_post")
                   and by[s][a].get("SU_task") == by[s]["CG-C"].get("SU_task"))
        d["instances_identical_to_CGC"] = same
        summ["arms"][a] = d
    dec = [json.loads(l) for l in (R / "dev_decomp.jsonl").read_text().splitlines()] if (R / "dev_decomp.jsonl").exists() else []
    dec = [d for d in dec if d["seed"] in seeds]
    cls = defaultdict(lambda: [0, 0.0])
    kinds = defaultdict(lambda: [0, 0.0])
    for d in dec:
        for ev in d["log"]:
            k = ("tie_choice(loss=0)" if ev["avoid_loss"] == 0 else
                 f"small_loss(<={ev['avoid_loss']:.2f})" if ev["avoid_loss"] is not None else "unavoidable(>10%)")
            cls[k][0] += 1
            cls[k][1] += ev["mass"]
            kk = "+".join(ev["kinds"])
            kinds[kk][0] += 1
            kinds[kk][1] += ev["mass"]
    summ["decomp"] = {"instances": len(dec), "events_by_avoidability": {k: {"events": v[0], "node_mass": v[1]}
                                                                        for k, v in cls.items()},
                      "events_by_cap_kind": {k: {"events": v[0], "node_mass": v[1]} for k, v in kinds.items()}}
    (R / "dev_summary.json").write_text(json.dumps(summ, indent=1))
    print(json.dumps(summ, indent=1)[:6000])


if __name__ == "__main__":
    main()
