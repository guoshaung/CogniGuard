"""Dual-semantics judgments (PREREG_DUAL.md section 6). Unit = instance (seed, tau): utility averaged over its 12
sequences, so sequences of one instance are never treated as independent. Paired bootstrap over instances, 5000
resamples, seed 20261129."""

from __future__ import annotations

import gzip
import json
import statistics
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
B, SEED = 5000, 20261129


def boot(d, rng):
    d = np.asarray(d, float)
    s = d[rng.integers(0, len(d), size=(B, len(d)))].mean(1)
    return {"mean": float(d.mean()), "lo": float(np.percentile(s, 2.5)), "hi": float(np.percentile(s, 97.5)), "n": len(d)}


def main(name="dual_raw.json.gz"):
    rows = json.load(gzip.open(HERE / "results" / name, "rt"))
    inst = []
    for r in rows:
        for tau, v in r["res"].items():
            inst.append({"seed": r["seed"], "tau": tau, "name": r["name"], "arms": v["arms"], "binding": v["binding"]})
    rng = np.random.default_rng(SEED)
    arms = list(inst[0]["arms"])
    out = {"n_instances": len(inst), "violations": {}, "skipped": {}, "binding": {}, "means": {}, "pairs": {}, "H4": {}}
    for a in arms:
        ok = [i["arms"][a] for i in inst if "utility" in i["arms"][a]]
        out["violations"][a] = {"prob": sum(x["prob_violations"] for x in ok), "comb": sum(x["comb_violations"] for x in ok)}
        out["skipped"][a] = sum("skipped" in i["arms"][a] for i in inst)
        out["means"][a] = float(np.mean([x["utility"] for x in ok]))
    d = sum(i["binding"]["decisions"] for i in inst)
    out["binding"] = {"decisions": d, "comb_share": sum(i["binding"]["comb_binds"] for i in inst) / d,
                      "prob_share": sum(i["binding"]["prob_binds"] for i in inst) / d}

    def pair(a, b):
        common = [i for i in inst if "utility" in i["arms"][a] and "utility" in i["arms"][b]]
        return boot([i["arms"][a]["utility"] - i["arms"][b]["utility"] for i in common], rng)

    for b in ("IMMEDIATE", "MINLEAK", "OPD_COMB", "OPD_PROB", "MPC2", "OPT_MENU"):
        out["pairs"][f"OPD_UNI-{b}"] = pair("OPD_UNI", b)
    out["H0"] = "支持" if all(v["prob"] == 0 and v["comb"] == 0 for v in out["violations"].values()) else "不支持"
    out["H1"] = "支持" if out["pairs"]["OPD_UNI-IMMEDIATE"]["lo"] > 0 else "不支持"
    out["H2"] = "支持" if out["pairs"]["OPD_UNI-MINLEAK"]["lo"] > 0 else "不支持"
    ab = {k: out["pairs"][f"OPD_UNI-{k}"]["lo"] > 0 for k in ("OPD_COMB", "OPD_PROB")}
    rare = {"OPD_COMB": out["binding"]["comb_share"] < 0.01, "OPD_PROB": out["binding"]["prob_share"] < 0.01}
    out["H3"] = "无法判定（约束几乎不起作用）" if any(rare.values()) else ("支持" if all(ab.values()) else "不支持")
    out["H3_detail"] = ab
    by = defaultdict(list)
    for i in inst:
        by[i["name"]].append(i)
    for nm, items in sorted(by.items()):
        rec = {"n": len(items)}
        for b in ("MPC2", "OPT_MENU", "IMMEDIATE"):
            dd = [i["arms"]["OPD_UNI"]["utility"] - i["arms"][b]["utility"] for i in items
                  if "utility" in i["arms"][b] and "utility" in i["arms"]["OPD_UNI"]]
            if dd:
                rec[f"OPD_UNI-{b}"] = {"mean": float(np.mean(dd)), "median": float(statistics.median(dd)), "n": len(dd)}
        out["H4"][nm] = rec
    (HERE / "results" / "judgments.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({k: out[k] for k in ("n_instances", "H0", "H1", "H2", "H3", "H3_detail", "binding", "skipped", "violations", "means")}, indent=1, ensure_ascii=False))
    for k, v in out["pairs"].items():
        print(k, {x: round(y, 4) for x, y in v.items()})


if __name__ == "__main__":
    import sys
    main(*(sys.argv[1:] or []))
