import json, sys
from fractions import Fraction as F
from pathlib import Path
from collections import Counter, defaultdict
D = Path(__file__).resolve().parent / "results" / "diag"
out = {}
for v in ("main", "noplan", "noplan_practice1"):
    cs = [json.loads(p.read_text()) for p in sorted(D.glob(f"diag_{v}_7*.json"))]
    g = Counter()
    for c in cs:
        for k, b in c["garbling"].items(): g[(k, b)] += 1
    # stepwise: compare methods on S at each view: Bayes, MI, max_post, exp_excess
    cmp = defaultdict(lambda: Counter())
    mean = defaultdict(float)
    for c in cs:
        for st in c["steps"]:
            t = st["t"]
            for a, b in [("K2|IMM", "NONE"), ("K2|IMM", "Static"), ("CG-C", "J2|IMM"), ("CG-C", "P|IMM"), ("P|IMM", "NONE")]:
                for vn in ("L1", "L2", "L1+L2"):
                    for met in ("bayes", "MI_bits", "max_post", "exp_excess"):
                        x, y = float(F(str(st[a][vn]["S"][met]))), float(F(str(st[b][vn]["S"][met])))
                        cmp[(a, b, vn, met)]["+" if x > y + 1e-9 else "-" if x < y - 1e-9 else "="] += 1
            for m in ("NONE", "Static", "K2|IMM", "P|IMM", "J2|IMM", "CG-C"):
                for vn in ("L1", "L2", "L1+L2"):
                    mean[(m, t, vn, "S_bayes")] += float(F(str(st[m][vn]["S"]["bayes"]))) / len(cs)
                    mean[(m, t, vn, "S_MI")] += float(st[m][vn]["S"]["MI_bits"]) / len(cs)
                    mean[(m, t, vn, "Tmap_bayes")] += float(F(str(st[m][vn]["T_map"]["bayes"]))) / len(cs)
    act = Counter()
    for c in cs:
        for r in c["activity"]:
            vn, vp, vk, vj = (F(str(r[k])) for k in ("v_none", "v_P", "v_K", "v_joint"))
            act[("t", r["t"], "P_binds_alone" if vp < vn else "P_free")] += 1
            act[("t", r["t"], "K_binds_alone" if vk < vn else "K_free")] += 1
            act[("t", r["t"], "joint<min(P,K)" if vj < min(vp, vk) else "joint=min")] += 1
            act[("t", r["t"], "n")] += 1
    out[v] = {"n": len(cs), "garbling": {f"{k}={b}": n for (k, b), n in sorted(g.items())},
              "S_compare_signs": {" | ".join(k): dict(c) for k, c in cmp.items()},
              "means": {" | ".join(map(str, k)): round(x, 4) for k, x in mean.items()},
              "activity": {" | ".join(map(str, k)): n for k, n in sorted(act.items(), key=str)}}
(D / "summary_diag.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
for v, d in out.items():
    print("=====", v, d["n"]); print(" garbling:", d["garbling"])
    for k, c in d["S_compare_signs"].items():
        if any(s in c for s in "+-"): print("  ", k, c)
    print(" activity:", d["activity"])
