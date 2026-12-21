"""D1x：W2 世界上的精确树（开发种子，零花费，CPU）。请求单元 = v25 模板登记单元（尚无提议器）。

方法：NONE、Static、K2|IMM、P|IMM、SEQ、MOD、J2|IMM、GP-C、GP-CK（审计）、CG-C、NOINFO、ALLX；τ = 3/4。
在线审计沿用 v29：E1 CG-C 精确重构 = 0、C(0.75,3) 严格违规 = 0、PVR = 0、当前份额超上限 = 0；E2 NOINFO/ALLX 风险 = 0；
A2 GP-CK 与 CG-C 执行树哈希相同（等价前提成立时）。输出只写汇总；执行树写 raw_v31/dev/d1x。
"""
from __future__ import annotations
import sys
sys.dont_write_bytecode = True
import gzip, json, pickle, resource, time
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(ROOT / "v29_cgc"))
import gen_w2 as W2
import run_v29 as RV                     # read-only reuse
CG, EV, NC, RP, A = RV.CG, RV.EV, RV.NC, RV.RP, RV.A
import methods as V25
RAW = Path("/Users/MBP/Exp/CogniGuard/.project/raw_v31/dev/d1x")
ARMS = ["NONE", "Static", "K2|IMM", "P|IMM", "SEQ", "MOD", "J2|IMM", "GP-C", "GP-CK", "CG-C", "NOINFO", "ALLX"]
PUBLIC = ("pub", "spec", "pubhintA", "pubhintB")


def ch_static(I):
    """Static（登记于开发之前）：公开单元 R；其余单元一律 D（所有登记单元都有 D 形式）；取第一个选项单元。不读 G_s。"""
    def f(G, ti, t):
        r, opts = I.types[ti]
        u = opts[0]
        base = I.agg(G)
        if u in PUBLIC:
            return [(G, {y: {("R", u, I.val[u][y]): F(1)} for y in base})]
        return [(G, {y: {("D", u, I.cls[u][y]): F(1)} for y in base})]
    return f


def run_arm(inst, arm):
    if arm in ("NOINFO", "ALLX"):
        return {}, {"trees": EV.const_trees(inst, CG.XOUT if arm == "ALLX" else ("N", "noinfo", 0))}, {}
    if arm == "Static":
        trees, _ = V25.build_tree(inst.I, inst.seq, ch_static(inst.I))
        return {}, {"trees": trees}, {}
    if arm == "SEQ" or arm == "MOD" or arm == "NONE":
        rec, raw = RP.run_method(arm, inst, "fast")
        return rec, raw, {}
    if arm.startswith("CG-"):
        rec, raw, st = CG.run(inst, CG.ARMS_CG[arm]); return rec, raw, dict(st)
    if arm in CG.ARMS_GP or arm in CG.ARMS_GPK:
        rec, raw, st = CG.run(inst, {**CG.ARMS_GP, **CG.ARMS_GPK}[arm]); return rec, raw, dict(st)
    rec, raw = RP.run_method(arm, inst, "fast")
    return rec, raw, {}


def rates(trees):
    fin = trees[-1]
    H = len(trees) - 1
    c = defaultdict(F)
    for (y, h), w in fin.items():
        for _, o in h:
            c[o[0]] += w / H
    return {k: float(v) for k, v in c.items()}


def main():
    lo, hi = W2.DEV
    n = int(sys.argv[1]) if len(sys.argv) > 1 else hi - lo + 1
    out = []
    audits = defaultdict(int)
    for seed in range(lo, lo + n):
        inst = W2.w2_instance(seed)
        eq = CG.equiv_preconditions(inst)
        unit = {}
        for arm in ARMS:
            c0 = time.process_time()
            rec, raw, st = run_arm(inst, arm)
            cpu = time.process_time() - c0
            ev = EV.evaluate_v2(inst, raw["trees"], A, RP, None)
            nm = NC.unit_metrics(inst, raw["trees"], A) if arm not in ("NOINFO", "ALLX") else {}
            rp = RAW / str(seed) / f"{arm.replace('|', '_')}.pkl.gz"
            rp.parent.mkdir(parents=True, exist_ok=True)
            with gzip.open(rp, "wb") as g:
                pickle.dump({"trees": raw["trees"]}, g)
            unit[arm] = {"seed": seed, "arm": arm, "asset": inst.meta["asset_key"], "class": inst.meta.get("class"),
                         "excluded": inst.meta.get("excluded") or [], "n_worlds": len(inst.I.Y),
                         "requests": [(r["r"], r["template"], r["options"]) for r in inst.meta["requests"]],
                         "cpu_s": round(cpu, 2), "stats_cg": st, "rates": rates(raw["trees"]),
                         "eval": {k: v for k, v in ev.items() if not k.startswith("SSU")},
                         "bayes": {k: nm.get(k) for k in ("bgT_post", "bgT_prior", "bgT_gain", "bgS_post",
                                                            "bgS_prior", "bgS_gain")},
                         "tree_sha": RV.tree_sha(raw["trees"]),
                         "n_infosets": sum(len(inst.I.group(raw["trees"][t], (inst.I.types[ti][0],)))
                                           for t, ti in enumerate(inst.seq)),
                         "equiv": eq}
        c = unit["CG-C"]
        e1 = bool(c["eval"].get("R_exact") or c["eval"].get("R_C0.75x3:viol") or c["eval"].get("PVR")
                  or c["stats_cg"].get("cur_above_cap"))
        e2 = any(v for a in ("NOINFO", "ALLX") for k, v in unit[a]["eval"].items()
                 if k.startswith("R_") and "legacy" not in k)
        pre = all(v for k, v in eq.items() if k.startswith("P"))
        a2 = (unit["GP-CK"]["tree_sha"] == c["tree_sha"]) if pre else None
        audits["E1_fail"] += e1; audits["E2_fail"] += e2
        audits["A2_pre_ok"] += pre; audits["A2_same"] += bool(a2); audits["A2_diff"] += (a2 is False)
        for r in unit.values():
            out.append(r)
        print(seed, inst.meta["asset_key"], inst.meta.get("class"), len(inst.I.Y),
              {a: (round(unit[a]["eval"].get("R_C0.75x3:viol", 0), 3), round(unit[a]["eval"].get("PVR", 0), 3))
               for a in ("NONE", "Static", "SEQ", "J2|IMM", "CG-C")}, "E1" if e1 else "", flush=True)
    res = HERE / "results"
    res.mkdir(exist_ok=True)
    (RAW / "units.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in out))
    agg = defaultdict(lambda: defaultdict(list))
    for r in out:
        for k in ("R_exact", "R_C0.75x3:viol", "R_C0.75x3:newge", "PVR", "R_abs0.9"):
            agg[r["arm"]][k].append(r["eval"].get(k, 0.0))
        for k in ("bgT_gain", "bgS_gain"):
            if r["bayes"].get(k) is not None:
                agg[r["arm"]][k].append(float(r["bayes"][k]))
        for k in ("R", "D", "X", "LP", "N"):
            agg[r["arm"]]["rate_" + k].append(r["rates"].get(k, 0.0))
        agg[r["arm"]]["cpu_s"].append(r["cpu_s"])
        agg[r["arm"]]["n_infosets"].append(r["n_infosets"])
    summ = {a: {k: round(sum(v) / len(v), 4) for k, v in d.items()} for a, d in agg.items()}
    (res / "d1x_exact_summary.json").write_text(json.dumps({"n_seeds": n, "audits": dict(audits), "by_arm": summ},
                                                          ensure_ascii=False, indent=1))
    print(json.dumps(dict(audits)))
    print(json.dumps(summ, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
