"""同一批 V29 转移实例：旧引擎（冻结 v29 CG/J2 实现，只读）与 V41 引擎（标准 / privmin 并列规则）的效用与属性猜中率对照。"""
import json, sys
sys.dont_write_bytecode = True
from fractions import Fraction as F
from pathlib import Path
import diag_transfer as DT
RV = DT.RV
HERE = Path(__file__).resolve().parent
def U_old(old, trees):
    fin = trees[-1]; H = len(trees) - 1
    return float(sum(w * (1 if o[0] == "R" else F(1, 2) if o[0] == "D" else 0) for (y, h), w in fin.items() for _, o in h) / H)
seeds = json.load(open(sys.argv[1]))[: int(sys.argv[2])]
rows = []
for s in seeds:
    old = RV.make_instance("A", s, F(3, 4), False)
    r = {"seed": s}
    for arm in ("CG-C", "J2|IMM"):
        if arm == "CG-C":
            _, raw, _ = RV.CG.run(old, RV.CG.ARMS_CG["CG-C"])
        else:
            _, raw = RV.RP.run_method("J2|IMM", old, "fast")
        nm = RV.NC.unit_metrics(old, raw["trees"], RV.A)
        r["old/" + arm] = {"bgS_post": float(nm["bgS_post"]), "bgT_post": float(nm["bgT_post"]), "U": U_old(old, raw["trees"])}
    new = DT.run(s)
    for k in ("CG-C", "J2", "CG-C/privmin", "J2/privmin"):
        r["v41/" + k] = {kk: new[k][kk] for kk in ("bgS_post", "bgT_post", "U")}
    rows.append(r)
    print(s, {k: (round(v["bgS_post"], 4), round(v["bgT_post"], 4), round(v["U"], 4)) for k, v in r.items() if k != "seed"}, flush=True)
(HERE / "results" / "diag" / "edujoint_transfer_old_vs_v41.json").write_text(json.dumps(rows, indent=1))
