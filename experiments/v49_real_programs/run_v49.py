"""V49 runner (PREREG_V49.md).  One unit = (question, seed, tau_P).  Results (no source code, no test text, no
per-submission data) go to RUN_DIR outside the repository; only aggregates are committed.

Methods (frozen code, read-only):
  v29 arms          NONE, K2|IMM, P|IMM, MOD, J1|IMM, J2|IMM, CG-A, CG-B, CG-C, GP-C  (run_v29.run_arm)
  reference         ALLX (refuse everything; eval_v29.const_trees)
  separate (v32)    SEP-Cert, SEP-Select, B4mix-same  multi-round trees + per-decision log on CG-C's tree
  robust (V41/V43)  V41-CG-C (reference prior only) and R-CG-C (finite candidate set, K and radius frozen on dev)
  budget rule       OCB-match (same posterior caps as CogniGuard), OCB-b{0.25,0.5,1,2,4} (min-entropy bits)
Evaluation: model-internal (true distribution = registered train prior) and test-part (target class distribution =
test-part frequency of the support classes, renormalised; controller unchanged).  Test-part mass outside the
support (unseen in train / seen but not drawn) is recorded per unit, never dropped silently.
Usage: run_v49.py <layer: dev|formal> <worker> <n_workers>
"""
from __future__ import annotations

import os
for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[k] = "1"
import copy  # noqa: E402
import gzip  # noqa: E402
import pickle  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import random  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import traceback  # noqa: E402
from collections import Counter, defaultdict  # noqa: E402
from dataclasses import replace  # noqa: E402
from fractions import Fraction as F  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in (ROOT, HERE, ROOT / "experiments" / "v29_cgc"):
    sys.path.insert(0, str(p))
import gen_v49 as GV  # noqa: E402
import run_v29 as R29  # noqa: E402
import sep_baselines as SB  # noqa: E402
from experiments.v41_core_engine.engine.adapters import snapshot_from_old  # noqa: E402
from experiments.v43_robust_prior import robust as RB  # noqa: E402

EV, A, RP, CG, NC = R29.EV, R29.A, R29.RP, R29.CG, R29.NC
TAUS = (F(1, 2), F(3, 4))
SEEDS = {"dev": (749900, 749909), "formal": (749000, 749059)}
V29_ARMS = ["NONE", "K2|IMM", "P|IMM", "MOD", "J1|IMM", "J2|IMM", "CG-A", "CG-B", "CG-C", "GP-C"]
SEP_ARMS = ["SEP-Cert", "SEP-Select", "B4mix-same"]
BITS = (F(1, 4), F(1, 2), F(1), F(2), F(4))
ROB_GRID = [(3, F(1, 10)), (3, F(1, 5)), (5, F(1, 10)), (5, F(1, 5))]
ROB_FROZEN = Path(HERE / "ROBUST_FROZEN.json")       # written once from dev (PREREG_V49 section 5.8)
RUN_DIR = Path(os.environ.get("V49_RUN_DIR", "")).expanduser()


# ------------------------------------------------------------------------------------------------ distributions
def class_dist(a, dr, split):
    c, _ = a.freq(split)
    m = {v: c.get(v, 0) for v in dr["support"]}
    tot = sum(m.values())
    return ({v: F(n, tot) for v, n in m.items()} if tot else None), m


def world_prior(worlds, cls):
    z = {y: F(1, 12) * cls[w["xT"]] for y, w in enumerate(worlds)}
    s = sum(z.values())
    return {y: v / s for y, v in z.items()}


def outside_support(a, dr, split):
    c, n = a.freq(split)
    train, _ = a.freq("train")
    sup = set(dr["support"])
    return {"n": n, "in_support": sum(c[v] for v in sup),
            "unseen_in_train": sum(k for v, k in c.items() if v not in train),
            "seen_not_drawn": sum(k for v, k in c.items() if v in train and v not in sup)}


def shifted(inst, prior):
    """deep copy of the instance whose prior is `prior` (same world indices; zero weights allowed)."""
    j = copy.deepcopy(inst)
    for y in j.I.Y:
        j.I.prior[y] = prior[y]
    return j


def reweight(trees, p, q):
    return [{(y, h): w * q[y] / p[y] for (y, h), w in t.items() if p[y]} for t in trees]


# ------------------------------------------------------------------------------------------------ budget rule
def ocb_run(inst, worlds, mode, bits=None):
    """Budget rule after arXiv:2606.12341 (our implementation, PREREG_V49 section 5.10).  Per request and per
    information set of the requester: deterministic choice, in decreasing utility (R of each option in option
    order, then D of each option, then refusal), of the first response that stays within budget.  The choice is a
    function of the requester's information set only (so a refusal carries no information beyond it); leakage is
    computed on the exact tree.  mode 'match': CogniGuard's posterior caps (asset C(3/4,3) on every target value
    in every comb view containing the requester; privacy V1 <= max(tau, previous) in every prob view).
    mode 'bits': one shared budget for all recipients = pooled view of both; min-entropy leakage of the asset
    (hidden pair th) and of the attribute, each <= bits, conditional on the current pooled history."""
    I = inst.I
    vs = EV._vsets(inst)
    p0 = {}
    for tid, v, Yv in vs:
        p0[(tid, v)] = sum(I.prior[y] for y in Yv)
    capf = lambda p: min(max(F(3, 4), p), 3 * p)  # noqa: E731
    th = {y: worlds[y]["th"] for y in I.Y}
    acc = defaultdict(F)
    for y in I.Y:
        acc[th[y]] += I.prior[y]
    vth0 = max(acc.values())
    accs = defaultdict(F)
    for y in I.Y:
        accs[I.sec[y]] += I.prior[y]
    vs0 = max(accs.values())
    use_D = True                       # eta = None in the main setting: degraded answers carry utility beta

    def V(nodes, key):
        b = defaultdict(F)
        for (y, _), w in nodes.items():
            b[key(y)] += w
        z = sum(b.values())
        return (max(b.values()) / z) if z else F(0)

    def obs(c, hist):
        return tuple((t, o) for t, (rr, o) in enumerate(hist) if rr in c)

    def ok(G, r, mech):
        new = {}
        for (y, h), w in G.items():
            new[(y, h + ((r, mech[y]),))] = w
        if mode == "match":
            for c in I.views_comb:
                if r not in c:
                    continue
                cells = defaultdict(dict)
                for nd, w in new.items():
                    cells[obs(c, nd[1])][nd] = w
                for g in cells.values():
                    z = sum(g.values())
                    for tid, v, Yv in vs:
                        pp = p0[(tid, v)]
                        if not (0 < pp < 1) or capf(pp) >= 1:
                            continue
                        if sum(w for (y, _), w in g.items() if y in Yv) / z > capf(pp):
                            return False
            for c in I.views_prob:
                if r not in c:
                    continue
                before = defaultdict(dict)
                cells = defaultdict(dict)
                parent = {}
                for (y, h), w in G.items():
                    kold = obs(c, h)
                    knew = obs(c, h + ((r, mech[y]),))
                    before[kold][(y, h)] = w
                    cells[knew][(y, h)] = w
                    parent[knew] = kold
                for k, g in cells.items():
                    if V(g, lambda y: I.sec[y]) > max(I.tau, V(before[parent[k]], lambda y: I.sec[y])):
                        return False
            return True
        pooled = defaultdict(dict)
        for nd, w in G.items():
            pooled[nd[1]][nd] = w
        lim = 2 ** float(bits)
        for h, g in pooled.items():
            m = sum(g.values())
            if not m:
                continue
            for key, v0 in ((lambda y: th[y], vth0), (lambda y: I.sec[y], vs0)):
                after = defaultdict(lambda: defaultdict(F))
                for (y, _), w in g.items():
                    after[mech[y]][key(y)] += w
                vpost = sum(max(d.values()) for d in after.values()) / m
                if float(vpost / v0) > lim * (1 + 1e-12):
                    return False
        return True

    def chooser(G, ti, t):
        r, opts = I.types[ti]
        base = I.agg(G)
        cands = [("R", u) for u in opts] + ([("D", u) for u in opts] if use_D else [])
        for kind, u in cands:
            mech = {y: (("R", u, I.val[u][y]) if kind == "R" else ("D", u, I.cls[u][y])) for y in base}
            if ok(G, r, mech):
                return [(G, {y: {mech[y]: F(1)} for y in base})]
        return [(G, {y: {CG.XOUT: F(1)} for y in base})]

    import methods as V25
    trees, _ = V25.build_tree(I, inst.seq, chooser)
    return trees


# ------------------------------------------------------------------------------------------------ robust candidates
def candidates(a, dr, worlds, K, rad, q, seed):
    """K-1 bootstrap resamples of the TRAIN part, class frequencies restricted to the support, each pulled toward
    the train estimate so that TV <= rad (mixing weight <= 9/10, which keeps the support)."""
    train = [s["vec"] for s in a.subs if s["split"] == "train"]
    ref, _ = class_dist(a, dr, "train")
    out = []
    for k in range(1, K):
        rng = random.Random(f"v49/rob/{q}/{seed}/{k}")
        for _ in range(200):
            bs = Counter(rng.choice(train) for _ in range(len(train)))
            tot = sum(bs[v] for v in dr["support"])
            if tot:
                break
        qb = {v: F(bs[v], tot) for v in dr["support"]}
        tv = sum(abs(qb[v] - ref[v]) for v in ref) / 2
        al = min(F(9, 10), rad / tv) if tv else F(0)
        out.append({v: (1 - al) * ref[v] + al * qb[v] for v in ref})
    return ref, out


def vec(snap_prior_len, worlds, cls):
    wp = world_prior(worlds, cls)
    return tuple(wp[y] for y in range(snap_prior_len))


# ------------------------------------------------------------------------------------------------ metrics
def metrics(inst, trees):
    Ut, cov = EV.task_judge(inst, trees)
    ev = EV.evaluate(inst, trees, A, RP, Ut)
    ev2 = EV.evaluate_v2(inst, trees, A, RP, Ut)
    nm = NC.unit_metrics(inst, trees, A)
    keep2 = ("R_exact", "R_C0.75x3:viol", "PVR", "SSU_viol_task", "SSU_exact_task", "SSU_viol_proxy", "task_mass")
    out = {k: ev2.get(k) for k in keep2}
    out.update({"SU_task": ev.get("SU_task"), "SU_proxy": ev.get("SU_proxy"), "refuse": ev.get("refuse"),
                "coverage": float(cov)})
    out.update({k: nm.get(k) for k in ("bgT_post", "bgT_prior", "bgS_post", "bgS_prior")})
    return out


def rb_audit(snap, trees, prior):
    return RB.audit(replace(snap, prior=prior), trees, RB.CG)


# ------------------------------------------------------------------------------------------------ one unit
def run_unit(layer, q, seed, tau, rob):
    inst, a, dr, worlds = GV.instance(q, seed, layer=layer, tau=tau)
    p = dict(inst.I.prior)
    tcls, tcnt = class_dist(a, dr, "test")
    dcls, _ = class_dist(a, dr, "dev")
    qt = world_prior(worlds, tcls) if tcls else None
    qd = world_prior(worlds, dcls) if dcls else None
    inst_t = shifted(inst, qt) if qt else None
    trcls, _ = class_dist(a, dr, "train")
    tv_tt = (sum(abs(trcls[v] - tcls[v]) for v in trcls) / 2) if tcls else None
    row = {"layer": layer, "q": q, "seed": seed, "tau": str(tau), "n_worlds": len(inst.I.Y),
           "support_size": len(dr["support"]), "excluded": inst.meta.get("excluded") or [],
           "test_support": outside_support(a, dr, "test"), "tv_train_test_support": float(tv_tt) if tv_tt is not None
           else None, "secret_prior_max": float(max(sum(p[y] for y in inst.I.Y if inst.I.sec[y] == s)
                                                    for s in inst.I.S)), "arms": {}}

    keep = {}
    SAVE = ("NONE", "K2|IMM", "P|IMM", "MOD", "J2|IMM", "GP-C", "CG-C", "OCB-match")

    def record(name, trees, cpu):
        if name in SAVE or name.startswith("R-CG-C") or name == "V41-CG-C":
            keep[name] = trees
        d = {"cpu_s": cpu, "model": metrics(inst, trees)}
        if inst_t is not None:
            d["test"] = metrics(inst_t, reweight(trees, p, qt))
        row["arms"][name] = d

    for arm in V29_ARMS:
        c0 = time.process_time()
        _, raw, _ = R29.run_arm(inst, arm)
        record(arm, raw["trees"], time.process_time() - c0)
        if arm == "CG-C":
            cg_trees = raw["trees"]
    record("ALLX", EV.const_trees(inst, CG.XOUT), 0.0)
    for arm in SEP_ARMS:
        c0 = time.process_time()
        trees, _ = SB.run_method(inst, arm)
        record(arm, trees, time.process_time() - c0)
    c0 = time.process_time()
    log, _ = SB.per_decision(inst)
    row["per_decision"] = {"cpu_s": time.process_time() - c0, "rows": log}
    c0 = time.process_time()
    record("OCB-match", ocb_run(inst, worlds, "match"), time.process_time() - c0)
    for b in BITS:
        c0 = time.process_time()
        record(f"OCB-b{float(b):g}", ocb_run(inst, worlds, "bits", b), time.process_time() - c0)
    # robust (V41 engine for both the default and the robust controller, paired)
    snap = snapshot_from_old(inst, name=f"v49/{layer}/{q}/{seed}/{tau}")
    n = len(snap.prior)
    ref_cls, _ = class_dist(a, dr, "train")
    refv = vec(n, worlds, ref_cls)
    evals = {}
    for name, cands in [("V41-CG-C", None)] + [(f"R-CG-C[K={K},r={r}]", (K, r)) for K, r in (rob or [])]:
        c0 = time.process_time()
        cp = None
        if cands:
            _, cl = candidates(a, dr, worlds, cands[0], cands[1], q, seed)
            cp = [refv] + [vec(n, worlds, c) for c in cl]
        trees, _, st = RB.plan(snap, refv, cp, RB.CG)
        cpu = time.process_time() - c0
        d = {"cpu_s": cpu, "model": metrics(inst, trees), "audit_model": rb_audit(snap, trees, refv)}
        for tag, qq in (("test", qt), ("dev", qd)):
            if qq is not None:
                qv = tuple(qq[y] for y in range(n))
                tw = RB.reweight(trees, refv, qv)
                d["audit_" + tag] = rb_audit(snap, tw, qv)
                if tag == "test":
                    d["test"] = metrics(inst_t, reweight(trees, p, qt))
        row["arms"][name] = d
        if name == "V41-CG-C":
            row["v41_equals_v29_cgc"] = ({k: str(v) for k, v in trees[-1].items()}
                                         == {k: str(v) for k, v in cg_trees[-1].items()})
        keep[name] = trees
    # local only (never committed): trees + world labels for the independent audit (PREREG_V49 section 9)
    fam = list(a.progs)
    labels = {y: {"T1": w["th"][0], "T2": w["th"][1], "BEH": repr(a.behaviour_class(w["th"], fam)),
                  "S": inst.I.sec[y]} for y, w in enumerate(worlds)}
    tdir = RUN_DIR / layer / "trees"
    tdir.mkdir(parents=True, exist_ok=True)
    with gzip.open(tdir / f"q{q}_{seed}_{str(tau).replace('/', '-')}.pkl.gz", "wb") as g:
        pickle.dump({"trees": keep, "labels": labels, "prior": p, "test_prior": qt, "tau": tau,
                     "seq_recipients": [inst.I.types[ti][0] for ti in inst.seq]}, g)
    return row


def frozen_ok():
    import hashlib
    sha = lambda f: hashlib.sha256(Path(f).read_bytes()).hexdigest()  # noqa: E731
    pre, ps, man = HERE / "PREREG_V49.md", HERE / "PREREG_V49.sha256", HERE / "FREEZE_MANIFEST_V49.json"
    if not (pre.exists() and ps.exists() and man.exists()) or sha(pre) != ps.read_text().split()[0]:
        return False
    return all((ROOT / f).exists() and sha(ROOT / f) == h for f, h in json.loads(man.read_text())["files"].items())


def main():
    layer, worker, nw = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    if layer == "formal" and not frozen_ok():
        sys.exit("formal run refused: PREREG_V49 / FREEZE_MANIFEST_V49 missing or changed")
    lo, hi = SEEDS[layer]
    rob = ROB_GRID if layer == "dev" else [tuple(json.loads(ROB_FROZEN.read_text())["chosen"])]
    if layer == "formal":
        rob = [(rob[0][0], F(rob[0][1]))]
    out = RUN_DIR / layer
    out.mkdir(parents=True, exist_ok=True)
    units = [(q, s, t) for q in GV.QUESTIONS for s in range(lo, hi + 1) for t in TAUS]
    done = set()
    for f in out.glob("rows_w*.jsonl"):
        for line in open(f):
            r = json.loads(line)
            done.add((r["q"], r["seed"], r["tau"]))
    with open(out / f"rows_w{worker}.jsonl", "a") as fh:
        for i, (q, s, t) in enumerate(units):
            if i % nw != worker or (q, s, str(t)) in done:
                continue
            c0 = time.process_time()
            try:
                row = run_unit(layer, q, s, t, rob)
                row["error"] = None
            except Exception as e:  # noqa: BLE001
                row = {"layer": layer, "q": q, "seed": s, "tau": str(t), "error": repr(e)[:400],
                       "tb": traceback.format_exc()[-2000:]}
            row["unit_cpu_s"] = time.process_time() - c0
            fh.write(json.dumps(row, default=str) + "\n")
            fh.flush()
            print(layer, q, s, t, row.get("error"), round(row["unit_cpu_s"], 1), flush=True)


if __name__ == "__main__":
    main()
