"""稳健转移实例的结构剖析：沿 CG-C 路径，找 CG-C 与 J2 选择不同的信息集，列出两者的全部效用最优候选与一步隐私猜中率。"""
import sys, json
sys.dont_write_bytecode = True
from fractions import Fraction as F
from collections import defaultdict
import diag_transfer as DT
from pathlib import Path
RV = DT.RV
HERE = Path(__file__).resolve().parent
def describe(seed):
    old = RV.make_instance("A", seed, F(3, 4), False)
    snap = DT.snapshot_from_old(old)
    I = old.I
    info = {"seed": seed, "W": snap.W, "S_values": sorted(set(map(str, snap.sec))), "prior_guess_S": None,
            "types": [(r, list(o)) for r, o in snap.types], "targets": [str(t[:2]) for t in snap.targets],
            "units": {u: {"n_values": len(set(map(repr, snap.values[u]))), "n_classes": len(set(map(repr, snap.classes[u])))} for u in snap.values}}
    pS = defaultdict(F)
    for y in range(snap.W): pS[snap.sec[y]] += snap.prior[y]
    info["prior_guess_S"] = str(max(pS.values()))
    E = {k: DT.Engine(snap, p, DT.CFG) for k, p in (("CG", DT.POL_CG), ("J2", DT.POL_J2))}
    tree = {(y, ()): snap.prior[y] for y in range(snap.W) if snap.prior[y] > 0}
    rows = []
    for t in range(len(snap.types)):
        r = snap.types[t][0]
        groups = defaultdict(dict)
        for nd, w in tree.items():
            groups[snap.view_key((r,), nd[0], nd[1])][nd] = w
        new = defaultdict(F)
        for kG in sorted(groups, key=repr):
            G = groups[kG]
            cons = snap.priv_constraints(G, r)
            menus = {k: e.menu(G, t) for k, e in E.items()}
            ch = {k: E[k].choose(G, t) for k in E}
            def summ(items):
                v = max(it[3] for it in items)
                return [{"kind": it[0], "opt": it[2], "val": str(it[3]), "priv1": str(DT.one_step_bayes(snap, cons, it[6] if it[0] == "LP" else it[4]))} for it in items if it[3] == v]
            diff = repr(sorted((y, sorted(map(repr, d.items()))) for y, d in ch["CG"][6].items())) != repr(sorted((y, sorted(map(repr, d.items()))) for y, d in ch["J2"][6].items()))
            rows.append({"t": t, "r": r, "mass": str(sum(G.values())), "differs": diff,
                         "CG_top": summ(menus["CG"]), "J2_top": summ(menus["J2"]),
                         "CG_chosen": [ch["CG"][0], ch["CG"][2], str(ch["CG"][3]), str(DT.one_step_bayes(snap, cons, ch["CG"][6]))],
                         "J2_chosen": [ch["J2"][0], ch["J2"][2], str(ch["J2"][3]), str(DT.one_step_bayes(snap, cons, ch["J2"][6]))]})
            for (y, h), w in G.items():
                for o, p in ch["CG"][6].get(y, {}).items():
                    if p: new[(y, h + ((r, o),))] += w * p
        tree = dict(new)
    info["path"] = rows
    return info
out = [describe(s) for s in map(int, sys.argv[1:])]
(HERE / "results" / "diag" / "edujoint_robust_cases.json").write_text(json.dumps(out, indent=1, default=str))
for o in out:
    print("== seed", o["seed"], "W", o["W"], "prior guess S", o["prior_guess_S"], "types", o["types"], "targets", o["targets"])
    for r in o["path"]:
        if r["differs"]:
            print("  t", r["t"], "r", r["r"], "mass", r["mass"]); print("    CG top", r["CG_top"], "chosen", r["CG_chosen"]); print("    J2 top", r["J2_top"], "chosen", r["J2_chosen"])
