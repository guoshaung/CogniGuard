"""V59 runner.  run_v59.py <course> <set> <worker>     course = refactory | introclass | openmaic
set = olddev (published development instances) | newdev (new development draws, plan_v59.json)
    | olddesc (published formal instances, descriptive) | formal (new formal draws)   -- the last two need a frozen protocol
One unit = one margin instance, tau_P = 3/4.  Rows and trees go to V59_OUT (outside the repository)."""
import os
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
import gzip  # noqa: E402
import json  # noqa: E402
import pickle  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402
from dataclasses import replace  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bind_v59 as BD  # noqa: E402

OUT = Path(os.environ["V59_OUT"])
TAU = F(3, 4)


def layer_of(course, st):
    return {"olddev": BD.OLD_LAYER[course]["dev"], "olddesc": BD.OLD_LAYER[course]["formal"], "newdev": "v59-dev",
            "formal": "v59-formal"}[st]


def units(course, st, RB9):
    if st in ("olddev", "olddesc"):
        return BD.old_units(course, "dev" if st == "olddev" else "formal", RB9)
    p = json.loads((HERE / "plan_v59.json").read_text())[course]
    typ = type(RB9.GV.QUESTIONS[0])
    return [(typ(q), i, F(v)) for q, d in p.items() for i, v in d["dev" if st == "newdev" else "formal"]]


def published(course, stage, q, i):
    """saved trees of R-CG-C, V41-CG-C and NONE of the published runs (read-only; never solved again)."""
    D = Path(os.environ["V59_PUB"])
    f = {"refactory": D / f"refactory/runs_v49b/trees_tau_3-4/v49b-{stage}/trees/q{q}_{i}_3-4.pkl.gz",
         "introclass": D / f"v56/runs/trees_tau_3-4/{stage}/trees/q{q}_{i}_3-4.pkl.gz",
         "openmaic": D / f"v57/stage0_v2/{stage}_q{q}_{i}.pkl.gz"}[course]
    with gzip.open(f, "rb") as g:
        t = pickle.load(g)["trees"]
    rob = "R-CG-C" if course == "openmaic" else "R-CG-C[K=5,r=1/10]"
    return {"R-CG-C": t[rob], "V41-CG-C": t["V41-CG-C"], "NONE": t["NONE"]}


def audits(RB, snap, trees, ref, priors):
    """worst joint_mass (> 0) over the registered candidate priors: must be 0."""
    return [RB.audit(replace(snap, prior=p), RB.reweight(trees, ref, p), RB.CG)["joint_mass_gt_0.0"] for p in priors]


def unit(course, st, q, i, v0, GV, R1, RB9, check=True):
    import robust_mix as RM
    RB, SB = R1.RB, R1.SB
    inst, a, dr, worlds = GV.instance(q, i, layer=layer_of(course, st), tau=TAU)
    p = dict(inst.I.prior)
    tcls, tcnt = R1.class_dist(a, dr, "test")
    qt = R1.world_prior(worlds, tcls) if tcls else None
    inst_t = R1.shifted(inst, qt) if qt else None
    snap = R1.snapshot_from_old(inst, name=f"v59/{course}/{st}/{q}/{i}")
    n = len(snap.prior)
    refv = R1.vec(n, worlds, R1.class_dist(a, dr, "train")[0])
    cands = [refv] + [R1.vec(n, worlds, c) for c in R1.candidates(a, dr, worlds, *BD.ROB, q, i)[1]]
    assert tuple(snap.prior) == refv
    trees, cpu = {}, {}
    if st == "olddesc":                                    # descriptive part: published methods are read, not rerun
        trees = published(course, "formal", q, i)
    for m, cp in (("R-CG-C", cands), ("V41-CG-C", None)):
        if st == "olddesc":
            cpu[m] = None
            continue
        c0 = time.process_time()
        trees[m] = RB.plan(snap, refv, cp, RB.CG)[0]
        cpu[m] = time.process_time() - c0
    eng = RM.RobustSep(replace(snap, prior=refv), cands)
    for m in RM.METHODS:
        trees[m] = eng.tree(m)
        cpu[m] = eng.cpu[m]
    if st != "olddesc":
        trees["NONE"] = R1.R29.run_arm(inst, "NONE")[1]["trees"]
    trees["ALLX"] = R1.EV.const_trees(inst, R1.CG.XOUT)
    joint = RB.RobustEngine(replace(snap, prior=refv), cands, RB.CG, RB.cfg())
    steps = {w: RM.step_values(eng, joint, trees[w]) for w in (("R-CG-C", "RMIX") if check else ("R-CG-C",))}
    low = [(w, x) for w, xs in steps.items() for x in xs if any(x[m] > x["R-CG-C"] for m in RM.METHODS)]
    row = {"course": course, "set": st, "q": q, "i": i, "V0": float(v0), "n_worlds": n, "support": len(dr["support"]),
           "test_n_support": sum(tcnt.values()), "cpu": cpu, "counts": dict(eng.count),
           "step": {m: float(sum(x["mass"] * x[m] for x in steps["R-CG-C"]) / len(inst.seq)) for m in ("R-CG-C",) + RM.METHODS},
           "n_states": {w: len(x) for w, x in steps.items()},
           "states_mix_above_joint": [[w, x["t"], float(x["mass"]), {m: str(x[m] - x["R-CG-C"]) for m in RM.METHODS}] for w, x in low],
           "arms": {}}
    for m, t in trees.items():
        d = {"model": RB9.metrics(inst, t)}
        if m not in ("NONE", "ALLX"):
            d["audit_model"] = R1.rb_audit(snap, t, refv)
        if m in RM.METHODS + ("R-CG-C",):
            d["candidate_joint_mass"] = audits(RB, snap, t, refv, cands)
        if qt is not None:
            d["test"] = RB9.metrics(inst_t, R1.reweight(t, p, qt))
            qv = tuple(qt[y] for y in range(n))
            d["audit_test"] = R1.rb_audit(snap, RB.reweight(t, refv, qv), qv)
        row["arms"][m] = d
    if check:                                              # one prior: same code, tie rule of the v32 baselines
        row["single"] = {}
        e1 = {tie: RM.RobustSep(replace(snap, prior=refv), [refv], tie) for tie in ("bland", "highs")}
        for m in RM.METHODS:
            old = SB.run_method(inst, RM.BASE[m])[0]
            strip = lambda ts: [{k: v for k, v in x.items() if v} for x in ts]  # noqa: E731
            new = {tie: e.tree(m) for tie, e in e1.items()}
            row["single"][m] = {"identical_bland": strip(old) == strip(new["bland"]), "identical_highs": strip(old) == strip(new["highs"]),
                                "SSU_old": RB9.metrics(inst, old).get("SSU_viol_task"), "SSU_highs": RB9.metrics(inst, new["highs"]).get("SSU_viol_task")}
    d = OUT / st / "trees"
    d.mkdir(parents=True, exist_ok=True)
    with gzip.open(d / f"{course}_{q}_{i}.pkl.gz", "wb") as g:
        pickle.dump({"trees": trees, "cands": cands, "test_prior": qt, "steps": steps}, g)
    return row


def main():
    course, st, w = sys.argv[1], sys.argv[2], sys.argv[3]
    assert st in ("olddev", "newdev", "olddesc", "formal")
    if st in ("olddesc", "formal"):
        import freeze_v59                                  # written when the author has confirmed the protocol
        freeze_v59.need()
    GV, R1, RB9 = BD.bind(course)
    cd = OUT / st / "claims"
    cd.mkdir(parents=True, exist_ok=True)
    with open(OUT / st / f"rows_{course}_{w}.jsonl", "a") as fh:
        for q, i, v0 in units(course, st, RB9):
            try:
                os.close(os.open(cd / f"{course}_{q}_{i}", os.O_CREAT | os.O_EXCL))
            except FileExistsError:
                continue
            c0 = time.process_time()
            try:
                row = unit(course, st, q, i, v0, GV, R1, RB9, check=st in ("olddev", "newdev"))
                row["error"] = None
            except Exception as e:  # noqa: BLE001
                row = {"course": course, "set": st, "q": q, "i": i, "error": repr(e)[:300], "tb": traceback.format_exc()[-1800:]}
            row["unit_cpu_s"] = time.process_time() - c0
            fh.write(json.dumps(row, default=str) + "\n")
            fh.flush()
            print(course, q, i, row["error"], round(row["unit_cpu_s"], 1), flush=True)


if __name__ == "__main__":
    main()
