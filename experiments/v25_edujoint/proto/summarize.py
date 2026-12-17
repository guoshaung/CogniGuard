"""Summarise results/pilot_results.json into the tables of PILOT_REPORT.md (pilot only, not results)."""
from __future__ import annotations

import json
import statistics as st
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = json.loads((HERE / "results" / "pilot_results.json").read_text())
ARMS = ("NONE", "K_ONLY", "K_ONLY_V2", "P_ONLY", "SEQ", "MOD", "JOINT_V1", "JOINT_V2", "OPD",
        "PX_PERRECIP", "PX_LEDGER", "PX_MINIMIZE", "PX_STATELESS")
FUSED = ("SEQ", "MOD", "JOINT_V1", "JOINT_V2", "OPD")


def fr(x):
    return F(x)


def layer(rec):
    return rec["name"].split("/")[0]


insts = [r for r in R["instances"] if "arms" in r]
print("checks", R["n_checks"], "failed", R["n_failed"], "seconds", R["seconds"])
fails = [c for c in R["checks"] if not c["ok"]]
for c in fails:
    print("  FAIL", c["name"], c["info"])
byname = Counter(c["name"].split(".")[0] for c in R["checks"])
print("check groups", dict(byname))
print("generator", json.dumps({k: v for k, v in R["generator"].items() if k != "evaluate_exec"}, ensure_ascii=False)[:1500])
print("exec", {k: (v if not isinstance(v, list) else len(v)) for k, v in R["generator"]["evaluate_exec"].items()})

print("\n== structure per layer")
L = defaultdict(list)
for r in R["instances"]:
    L[layer(r)].append(r)
for ly, rs in L.items():
    cls = Counter(r["meta"].get("class") for r in rs)
    exc = sum(1 for r in rs if r.get("skipped"))
    w = [r["n_worlds"] for r in rs]
    print(ly, "n", len(rs), "classes", dict(cls), "excluded", exc, "worlds", min(w), max(w), "H", sorted({r["H"] for r in rs}),
          "nW", sorted({r["n_W"] for r in rs}), "wsizes", sorted({s for r in rs for s in r["witness_sizes"]}),
          "cmin", dict(Counter(r["min_coalition"] for r in rs)))

print("\n== timing")
tt = [r["t_total_s"] for r in insts]
print("instance total s: mean %.1f median %.1f max %.1f sum %.0f" % (st.mean(tt), st.median(tt), max(tt), sum(tt)))
for a in ARMS:
    tb = [r["arms"][a]["t_build_s"] for r in insts]
    tp = [r["arms"][a].get("t_probe_s", 0) for r in insts]
    dm = [r["arms"][a]["dec_ms_max"] for r in insts]
    nd = [r["arms"][a]["nodes"] for r in insts]
    print(f"{a:13s} build mean {st.mean(tb):6.2f}s max {max(tb):6.2f}s | probe mean {st.mean(tp):5.2f}s | "
          f"dec max {max(dm):8.1f} ms | final nodes max {max(nd)}")
for r in insts:
    if "mem_peak_MB" in r:
        print("mem", r["name"], "%.1f MB" % r["mem_peak_MB"], "worlds", r["n_worlds"], "t %.1f" % r["t_total_s"])
print("SEQ==JOINT_V1", sum(r["SEQ_eq_JOINT_V1"] for r in insts), "/", len(insts))

print("\n== per arm per layer (means over instances; exact values averaged as floats for display)")
for ly in L:
    rs = [r for r in insts if layer(r) == ly]
    if not rs:
        continue
    print("--", ly, len(rs))
    for a in ARMS:
        g = lambda k: [float(fr(r["arms"][a][k])) for r in rs]  # noqa: E731
        pv = sum(1 for r in rs if r["arms"][a]["p_viol"] > 0)
        k1 = sum(1 for r in rs if fr(r["arms"][a]["km1_mass"]) > 0)
        k2 = sum(1 for r in rs if fr(r["arms"][a]["km2_mass"]) > 0)
        X = [float(fr(r["arms"][a]["rates"]["X"])) for r in rs]
        print(f"  {a:13s} U {st.mean(g('U')):5.2f} | km1>0 {k1:2d} mean {st.mean(g('km1_mass')):.3f} | km2>0 {k2:2d} "
              f"mean {st.mean(g('km2_mass')):.3f} | pviol>0 {pv:2d} pmass {st.mean(g('p_mass')):.3f} | X {st.mean(X):.3f}")

print("\n== S4 / S5 per fused arm (sigma = v1 / v2)")
for ly in list(L) + ["ALL"]:
    rs = [r for r in insts if ly == "ALL" or layer(r) == ly]
    if not rs:
        continue
    print("--", ly, len(rs))
    for sig in ("v1", "v2"):
        for m in FUSED:
            k = repr((sig, m))
            recs = [r["s4s5"][k] for r in rs]
            app = [x for x in recs if x["S4"] is not None]
            s4 = [x for x in app if x["S4"]]
            sides = Counter(x["S4_side"] for x in s4)
            s5 = [x for x in recs if x["S5"]]
            s5k = sum(fr(x["S5_K_mass"]) for x in recs)
            s5p = sum(fr(x["S5_P_mass"]) for x in recs)
            noprem = Counter(("K" if not x["premise_K"] else "") + ("P" if not x["premise_P"] else "")
                             for x in recs if x["S4"] is None)
            print(f"  {sig} {m:9s} S4 applicable {len(app):2d} (premise fails {dict(noprem)}) | S4 {len(s4):2d} "
                  f"{dict(sides)} | S5 {len(s5):2d} (K mass {float(s5k):.3f}, P mass {float(s5p):.3f})")

print("\n== side records (count of instances with value > 0)")
for m in FUSED:
    c = Counter()
    for r in insts:
        s = r["side"][m]
        for k, v in s.items():
            if fr(v) > 0:
                c[k] += 1
    print(" ", m, dict(c))
S5L = [(r["name"], m, r["s4s5"][repr(("v2", m))]["S5_K_mass"], r["s4s5"][repr(("v2", m))]["S5_P_mass"])
       for r in insts for m in FUSED if r["s4s5"][repr(("v2", m))]["S5"]]
print("\nS5 (v2) instances:", S5L)
S4L = [(r["name"], m, sig, r["s4s5"][repr((sig, m))]["S4_side"]) for r in insts for m in FUSED for sig in ("v1", "v2")
       if r["s4s5"][repr((sig, m))]["S4"]]
print("S4 instances:", S4L)
