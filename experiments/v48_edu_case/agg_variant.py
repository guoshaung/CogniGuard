import json, sys
from fractions import Fraction as F
from pathlib import Path
R = Path(__file__).resolve().parent / "results"
out = {}
for vn in ("noplan", "noplan_practice1"):
    cases = [json.loads(p.read_text()) for p in sorted(R.glob(f"variant_{vn}_7*.json"))]
    K = ["R_exact", "R_C0.75x3:viol", "PVR", "guess_T_map_k2", "guess_S_k2", "U_proxy", "obj_diag_map25", "obj_interv_match", "obj_personal"]
    print(f"== {vn} (n={len(cases)})"); print("run".ljust(18), "viol".rjust(5), " ".join(k[:9].rjust(9) for k in K))
    out[vn] = {}
    for n in cases[0]["runs"]:
        rows = [c["runs"][n] for c in cases if "error" not in c["runs"][n]]
        d = {k: sum(float(F(r[k])) for r in rows)/len(rows) for k in K}
        d["viol"] = sum(1 for r in rows if F(r["R_exact"]) > 0 or F(r["R_C0.75x3:viol"]) > 0 or F(r["PVR"]) > 0)
        out[vn][n] = d
        print(n[5:].ljust(18), str(d["viol"]).rjust(5), " ".join(f"{d[k]:.3f}".rjust(9) for k in K))
    def pair(a, b, k):
        v = [float(F(c["runs"][a][k]) - F(c["runs"][b][k])) for c in cases]
        return (round(sum(v)/len(v), 4), sum(x > 1e-12 for x in v), sum(abs(x) <= 1e-12 for x in v), sum(x < -1e-12 for x in v))
    P = {f"{a}-{b}:{k}": pair(f"main/{a}", f"main/{b}", k) for a, b, k in [
        ("K2|IMM", "NONE", "PVR"), ("K2|IMM", "NONE", "guess_S_k2"), ("K2|IMM", "Static", "guess_S_k2"),
        ("CG-C", "P|IMM", "guess_T_map_k2"), ("P|IMM", "NONE", "guess_T_map_k2"),
        ("CG-C", "SEP-Cert", "U_proxy"), ("CG-C", "SEP-Select", "U_proxy"), ("CG-C", "B4mix-same", "U_proxy"), ("CG-C", "MOD", "U_proxy"),
        ("CG-C", "SEP-Cert", "obj_diag_map25"), ("CG-C", "SEP-Cert", "obj_interv_match"), ("CG-C", "GP-C", "U_proxy"), ("CG-C@k1", "CG-C", "guess_T_map_k2")]}
    for k, v in P.items(): print("  ", k, "(mean, +, 0, -) =", v)
    out[vn]["paired"] = P
(R / "summary_variant.json").write_text(json.dumps(out, indent=1))
