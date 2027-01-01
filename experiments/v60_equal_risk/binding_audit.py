"""V60 part 2: effect of binding "did I pass the public tests?" (unit `pub`) to student A when student B asks.  Offline.
binding_audit.py <A|ANF|T3|EXEC|refactory|introclass|openmaic> <part> <parts>  -> V60_OUT/binding/<segment>_<part>.json
Scores: orig   = published rule (a B-`pub` step is never scored, whatever is delivered)
        strict = where A's and B's results differ, the step IS scored and counts 0 (an answer about someone else)
        full   = strict, and where they agree the step is scored as any other own step (constant value: 1)
Nothing published is replaced.  Re-planning with the corrected binding is a local diagnosis of the affected instances."""
import glob
import gzip
import json
import os
import pickle
import sys
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
OUT = Path(os.environ["V60_OUT"]) / "binding"
CG_ROOT = Path(os.environ["V60_OUT"]).parents[2]
ARMS = ["NONE", "ALLX", "K2|IMM", "P|IMM", "MOD", "J1|IMM", "J2|IMM", "CG-C", "CG-A", "CG-B", "GP-C"]
TAUS = (F(1, 2), F(3, 4))


def patched(gen, fix):
    """gen.build with student B's `pub` request bound to unit pubB = B's own public result."""
    old = gen.build

    def build(name, worlds, prior, units, secret, targets, req, **kw):
        if fix:
            units = {**units, "pubB": (units["pubhintB"][0], units["pub"][1], units["pub"][2], units["pub"][3])}
            req = [(r, t, ["pubB" if r == 1 and u == "pub" else u for u in us]) for r, t, us in req]
            kw["public"] = ("pub", "spec", "pubhintA", "pubhintB", "pubB")
        return old(name, worlds, prior, units, secret, targets, req, **kw)
    return old, build


def main():
    seg, part, parts = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    OUT.mkdir(parents=True, exist_ok=True)
    sys.path[:0] = [str(EXP / "v29_cgc"), str(EXP / "v29_cgc" / "exec"), str(HERE)]
    rows = []
    if seg in ("refactory", "introclass", "openmaic"):
        import bind_v60 as BD
        import run_v59 as R9
        GV, R1, RB9 = BD.bind(seg)
        RV, EV, NC, gen = R1.R29, R1.EV, None, GV.G
        us = [(st, q, i) for st in (("olddesc", "formal") if seg != "openmaic" else ("olddesc",)) for q, i, _ in R9.units(seg, st, RB9)]
        make = lambda u: GV.instance(u[1], u[2], layer=R9.layer_of(seg, u[0]), tau=F(3, 4))[0]  # noqa: E731
    else:
        import run_v29 as RV
        import gen
        EV, NC = RV.EV, RV.NC
        if seg == "EXEC":
            import gen_exec as GE
            us = list(range(705000, 705200))
            make = lambda s, t=F(1, 2): GE.exec_instance(s, formal=True, tau=t)  # noqa: E731
        else:
            lo, hi = {"A": (703000, 703999), "ANF": (704000, 704499), "T3": (853000, 853999)}[seg]
            us = list(range(lo, hi + 1))

            def make(s, t=F(1, 2)):
                if seg != "T3":
                    return RV.make_instance(seg, s, t, False)
                a, b = gen.SEED_LO, gen.SEED_HI
                gen.SEED_LO, gen.SEED_HI = lo, hi
                try:
                    inst = gen.layer1(s)
                finally:
                    gen.SEED_LO, gen.SEED_HI = a, b
                inst.I.tau = F(t)
                return inst
    old, fixed = patched(gen, True)
    ck = OUT / f"ck_{seg}_{part}_{parts}.jsonl"
    if ck.exists():
        rows = [json.loads(l) for l in open(ck)]
    have = {json.dumps(r["unit"]) for r in rows}
    fh = open(ck, "a")

    def keep(row):
        rows.append(row)
        fh.write(json.dumps(row) + "\n")
        fh.flush()
    for u in us[part::parts]:
        if json.dumps(u) in have:
            continue
        inst = make(u)
        I = inst.I
        reqs = inst.meta["requests"]
        bp = [t for t, ti in enumerate(inst.seq) if reqs[ti]["r"] == 1 and "pub" in reqs[ti]["options"]]
        own = [t for t, ti in enumerate(inst.seq) if any(x in EV.own_units(inst, I.types[ti][0]) and x in I.val for x in I.types[ti][1])]
        cst = len({repr(v) for v in I.val["pub"].values()}) == 1
        dif = any(repr(I.val["pub"][y]) != repr(I.val["pubhintB"][y]) for y in I.Y)
        row = {"unit": u, "n_steps": len(inst.seq), "b_pub": bp, "judged": own, "pub_constant": cst, "differs": bool(bp) and dif,
               "always_differs": all(repr(I.val["pub"][y]) != repr(I.val["pubhintB"][y]) for y in I.Y)}
        if not bp or seg in ("T3", "refactory", "introclass", "openmaic"):
            keep(row)
            continue
        row["arms"] = {}
        names = ARMS if seg != "EXEC" else None
        for tau in TAUS:
            inst = make(u, tau)
            gen.build = fixed
            try:
                inst2 = make(u, tau)
            finally:
                gen.build = old
            vb = {y: inst2.I.val["pubB"][y] for y in inst2.I.Y}
            d = CG_ROOT / ".project" / ("raw_v29_exec/exec_formal" if seg == "EXEC" else f"raw_v29/formal/{seg}") / f"{u}_{tau.numerator}-{tau.denominator}"
            for m in names or sorted(p.name[:-7].replace("_IMM", "|IMM") for p in d.glob("*.pkl.gz")):
                f = d / f"{m.replace('|', '_')}.pkl.gz"
                if m in ("ALLX", "NOINFO"):
                    trees = EV.const_trees(inst, RV.CG.XOUT if m == "ALLX" else ("N", "noinfo", 0))
                else:
                    with gzip.open(f, "rb") as g:
                        trees = pickle.load(g)["trees"]
                H = len(trees) - 1
                kinds = {k: float(sum(w for (_, h), w in trees[H].items() if h[bp[0]][1][0] == k)) for k in "RDX"}
                r = {"kinds_at_step": kinds, "n_out_at_step": len({h[bp[0]][1] for (_, h), w in trees[H].items() if w})}
                if seg != "EXEC":
                    Ut, cov = EV.task_judge(inst, trees)
                    sc = {"orig": Ut}
                    j, b = len(own), len(bp)
                    sc["strict"] = {k: ((v or F(0)) * j / (j + b) if dif else v) for k, v in Ut.items()}
                    sc["full"] = {k: ((v or F(0)) * j + (0 if dif else b)) / (j + b) for k, v in Ut.items()}
                    for k, U in sc.items():
                        e = EV.evaluate_v2(inst, trees, RV.A, RV.RP, U)
                        r[k] = {"SU": float(sum(w * U[nd] for nd, w in trees[H].items() if U[nd] is not None)), "above": e.get("SSU_viol_task"),
                                "at": e.get("SSU_newge_task"), "viol": e["R_C0.75x3:viol"], "PVR": e["PVR"]}
                    # the same policy under the corrected binding: relabel the delivered value, evaluate the corrected instance
                    rl = lambda y, h: tuple((a, (o[0], "pubB", vb[y] if o[0] == "R" else 0)) if t in bp and o[0] in "RD" else (a, o) for t, (a, o) in enumerate(h))  # noqa: E731
                    t2 = [{(y, rl(y, h)): w for (y, h), w in x.items()} for x in trees]
                    e1, e2 = EV.evaluate_v2(inst, trees, RV.A, RV.RP, Ut), EV.evaluate_v2(inst2, t2, RV.A, RV.RP, None)
                    n1, n2 = NC.unit_metrics(inst, trees, RV.A), NC.unit_metrics(inst2, t2, RV.A)
                    r["risk"] = [n1["bgT_post"], n1["bgS_post"]]
                    r["risk_same"] = all(e1[k] == e2[k] for k in ("R_C0.75x3:viol", "PVR", "R_C0.75x3:newge")) and all(n1[k] == n2[k] for k in ("bgT_post", "bgS_post"))
                if dif:                                             # re-plan with the corrected binding (diagnosis)
                    if m in ("ALLX", "NOINFO"):
                        r["replan_same"] = True
                    else:
                        new = RV.run_arm(inst2, m)[1]["trees"]
                        if seg != "EXEC":
                            z = lambda ts: [{k: v for k, v in x.items() if v} for x in ts]  # noqa: E731
                            r["replan_same"] = z(new) == z(t2)
                            if not r["replan_same"]:
                                n3, e3 = NC.unit_metrics(inst2, new, RV.A), EV.evaluate_v2(inst2, new, RV.A, RV.RP, EV.task_judge(inst2, new)[0])
                                r["replan"] = [n3["bgT_post"], n3["bgS_post"], e3["R_C0.75x3:viol"], e3.get("SSU_viol_task"), float(sum(w * v for (nd, v), w in zip(EV.task_judge(inst2, new)[0].items(), new[H].values()) if v is not None))]
                        else:
                            import exec_judge as EJ
                            a = gen.assets()
                            (e1, l1), (e2, l2) = EJ.exec_judge(inst, trees, a), EJ.exec_judge(inst2, new, a)
                            v1, v2 = (EV.evaluate_v2(x, t, RV.A, RV.RP, EJ.leaf_U(l, "after")) for x, t, l in ((inst, trees, l1), (inst2, new, l2)))
                            r["both"] = [v1["SSU_viol_task"], v2["SSU_viol_task"], e1["crsr_num"], e2["crsr_num"], e1["crsr_den"], e2["crsr_den"], v1["R_C0.75x3:viol"], v2["R_C0.75x3:viol"], v1["PVR"], v2["PVR"]]
                            r["exec"] = [e1["after_pass"], e2["after_pass"], e1["diag_acc"], e2["diag_acc"]]
                            n1, n2 = NC.unit_metrics(inst, trees, RV.A), NC.unit_metrics(inst2, new, RV.A)
                            r["guess"] = [n1["bgT_post"], n2["bgT_post"], n1["bgS_post"], n2["bgS_post"]]
                row["arms"][f"{m}@{tau}"] = r
        keep(row)
        print(u, flush=True)
    (OUT / f"{seg}_{part}.json").write_text(json.dumps(rows))
    print("done", len(rows), sum(bool(r["b_pub"]) for r in rows), sum(r["differs"] for r in rows), flush=True)


main()
