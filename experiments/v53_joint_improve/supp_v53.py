"""V53 supplementary tables (written after the freeze; the frozen analyze_v53.py is unchanged, see DEVIATIONS_V53.md).
Usage: supp_v53.py <dev|formal>.  EduJoint only.  Same bootstrap as analyze_v53 (instances, B = 10,000, seed 20261228).
  results/joint_improve_ci_<stage>.csv   every method/parameter with 95% intervals
  results/paired_supp_<stage>.csv        enhanced - original at equal lambda; A1J[l=3] - every external point
  results/holm4_<stage>.json             Holm p with the frozen family size 4 (deferred A2 entered as p = 1)
"""
import csv
import json
import sys

import numpy as np

import analyze_v53 as A

KEYS = ("gain", "bgT_post", "bgS_post", "R_C0.75x3:viol", "PVR", "SSU_viol_task", "refuse")


def main():
    stage = sys.argv[1]
    res = A.HERE / "results"
    tab = A.load("edu", stage, "model")
    cl = sorted(tab)
    idx = np.random.default_rng(A.SEED).integers(0, len(cl), size=(A.B, len(cl)))
    names = sorted({m for c in tab for m in tab[c]})
    pt, bs = {}, {}
    for m in names:
        o = A.arrays(tab, cl, m)
        pt[m] = {k: float(A.st(o, k)) for k in KEYS} | {"cpu": float(A.st(o, "_cpu"))}
        bs[m] = {k: A.st(o, k, idx) for k in KEYS}
    q = lambda b: (float(np.nanpercentile(b, 2.5)), float(np.nanpercentile(b, 97.5)))
    with open(res / f"joint_improve_ci_{stage}.csv", "w", newline="") as h:
        w = csv.writer(h)
        w.writerow(["method", "n_instances", "cpu_s_mean"] + [f"{k}{s}" for k in KEYS for s in ("", "_lo", "_hi")])
        for m in names:
            w.writerow([m, len(cl), pt[m]["cpu"]] + [x for k in KEYS for x in (pt[m][k], *q(bs[m][k]))])
    pairs = [(m, m.replace("A1J", "CG-C", 1), "enhanced - original") for m in names if m.startswith("A1J[")]
    pairs += [("A1J[l=3]", m, "A1J[l=3] - external") for m in names if m.startswith(("BT", "PML", "OCB"))]
    with open(res / f"paired_supp_{stage}.csv", "w", newline="") as h:
        w = csv.writer(h)
        w.writerow(["kind", "method", "minus"] + [f"d_{k}{s}" for k in KEYS for s in ("", "_lo", "_hi")])
        for a, b, kind in pairs:
            if b not in pt:
                print("missing comparator", b)
                continue
            w.writerow([kind, a, b] + [x for k in KEYS for x in (pt[a][k] - pt[b][k], *q(bs[a][k] - bs[b][k]))])
    f = res / ("primary.json" if stage == "formal" else "dev_primary.json")
    d = json.loads(f.read_text())
    comp = [c for c in (d["primary"] if stage == "formal" else d) if not c["comparison"].startswith("A2")]
    ps = A.holm([c["p_one_sided"] for c in comp] + [1.0])
    (res / f"holm4_{stage}.json").write_text(json.dumps(
        [{"comparison": c["comparison"], "p_one_sided": c["p_one_sided"], "p_holm_family4": p}
         for c, p in zip(comp, ps)], indent=1) + "\n")
    print(len(names), names)


if __name__ == "__main__":
    main()
